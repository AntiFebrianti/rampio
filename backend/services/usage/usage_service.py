# =========================
# PEMAKAIAN RUANG (Admin): MongoDB Atlas dan Cloudinary, paket gratis.
# Atlas menghitung ukuran data + index dari SEMUA database di cluster yang sama. Begitu penuh, tidak ada lagi yang bisa disimpan.
# Cloudinary menghitung kredit 30 hari terakhir: 1 kredit = 1 GB simpanan, 1 GB dibuka, atau 1.000 pengolahan gambar.
# =========================
import base64
import json
from collections import Counter

from pymongo.errors import PyMongoError

from core import cloud, images
from core.database import (get_client, sCOL_AUDITS, sCOL_BLOBS, sCOL_DAILY, sCOL_EDITS, sCOL_FILES, sCOL_ISSUES, sCOL_NOTIFS, sCOL_PHASES, sCOL_PROJECTS, sCOL_REPIMGS,
                           sCOL_REPORTS, sCOL_SCENARIOS)
from core.parallel import together
from core.settings import sAPP
from core.timeutil import now_utc
from services.notify import notify_service

nMONGO_MAX = 512 * 1024 * 1024
nYELLOW, nRED = 60, 80  # persen. Kuning = mulai rencanakan, merah = segera kosongkan
vGROUPS = {"RECORDS": (sCOL_SCENARIOS, sCOL_ISSUES), "PICTURES": (sCOL_BLOBS, sCOL_FILES, sCOL_REPIMGS), "REPORTS": (sCOL_PHASES, sCOL_DAILY, sCOL_REPORTS),
           "HISTORY": (sCOL_EDITS, sCOL_AUDITS, sCOL_NOTIFS)}


def level(pPercent: float) -> str:
    return "RED" if pPercent >= nRED else "YELLOW" if pPercent >= nYELLOW else "GREEN"


def _part(pUsed: float, pMax: float) -> dict:
    nPercent = round(100 * pUsed / pMax, 1) if pMax else 0
    return {"Used": pUsed, "Max": pMax, "Percent": nPercent, "Level": level(nPercent)}


def _size(pDb, pName: str) -> int:
    v = pDb.command("collStats", pName)
    return int(v.get("size") or 0) + int(v.get("totalIndexSize") or 0)


def mongo(pDb) -> dict:
    """State OFF = server database tidak menjawab ukurannya (misalnya hak akun database terbatas)."""
    try:
        try:
            aNames = [s for s in get_client().list_database_names() if s not in ("admin", "local", "config")]
        except PyMongoError:  # akun database hanya boleh melihat database-nya sendiri
            aNames = [pDb.name]
        aStats = together(*(lambda s=s: get_client()[s].command("dbStats") for s in aNames))
        vSizes = {s: int(v.get("dataSize") or 0) + int(v.get("indexSize") or 0) for s, v in zip(aNames, aStats)}
        aTables = [s for a in vGROUPS.values() for s in a]
        vTables = dict(zip(aTables, together(*(lambda s=s: _size(pDb, s) for s in aTables))))
    except (PyMongoError, NotImplementedError, TypeError, ValueError):
        return {"State": "OFF"}
    aParts = [{"Key": s, "Size": sum(vTables[x] for x in a)} for s, a in vGROUPS.items()]
    aParts.append({"Key": "OTHER", "Size": max(0, vSizes.get(pDb.name, 0) - sum(v["Size"] for v in aParts))})
    aParts += [{"Key": "DATABASE", "Name": s, "Size": n} for s, n in sorted(vSizes.items()) if s != pDb.name]
    return {"State": "ON", **_part(sum(vSizes.values()), nMONGO_MAX), "Database": pDb.name, "Parts": aParts}


def cloudinary() -> dict:
    """State: NONE = belum disambungkan, S3 = gambar disimpan di layanan S3, OFF = tidak menjawab atau kuncinya ditolak."""
    if images.mode() == "S3":
        return {"State": "S3"}
    vAcc = cloud.account()
    if not vAcc:
        return {"State": "NONE"}
    sKey = base64.b64encode(f"{vAcc.sKey}:{vAcc.sSecret}".encode()).decode()
    nStatus, aBody = cloud.http("GET", f"https://api.cloudinary.com/v1_1/{vAcc.sCloud}/usage", {"Authorization": f"Basic {sKey}"})
    if nStatus != 200:
        return {"State": "OFF"}
    try:
        v = json.loads(aBody)
        fnPart = lambda s, sField: (v.get(s) or {}).get(sField) or 0
        vCredits = v.get("credits") or {}
        return {"State": "ON", **_part(vCredits.get("usage") or 0, vCredits.get("limit") or 25), "Plan": str(v.get("plan") or ""), "Resources": v.get("resources") or 0,
                "Parts": [{"Key": "STORAGE", "Size": fnPart("storage", "usage"), "Credits": fnPart("storage", "credits_usage")},
                          {"Key": "BANDWIDTH", "Size": fnPart("bandwidth", "usage"), "Credits": fnPart("bandwidth", "credits_usage")},
                          {"Key": "TRANSFORM", "Count": fnPart("transformations", "usage"), "Credits": fnPart("transformations", "credits_usage")}]}
    except (ValueError, AttributeError, TypeError):
        return {"State": "OFF"}


def _projects(pDb) -> list[dict]:
    """Per project: jumlah data, gambar bukti, dan riwayat. Ukuran gambar = gambar aslinya, di mana pun tempatnya."""
    fnCount = lambda sCol, vMatch: {v["_id"]: v["N"] for v in pDb[sCol].aggregate([{"$match": vMatch}, {"$group": {"_id": "$IPROJID", "N": {"$sum": 1}}}])}
    vScen, vIss, aFiles, vEdits, aProjects = together(
        lambda: fnCount(sCOL_SCENARIOS, {"BACTIVE": "Y"}), lambda: fnCount(sCOL_ISSUES, {"BACTIVE": "Y"}),
        lambda: list(pDb[sCOL_FILES].aggregate([{"$group": {"_id": "$IPROJID", "N": {"$sum": 1}, "S": {"$sum": "$ISIZE"}}}])),
        lambda: fnCount(sCOL_EDITS, {}), lambda: list(pDb[sCOL_PROJECTS].find({"BACTIVE": {"$in": ["Y", "N", "P"]}}, {"IPROJID": 1, "VPROJCD": 1, "VPROJNM": 1, "BACTIVE": 1})))
    vRows, vFiles = Counter(vScen) + Counter(vIss), {v["_id"]: v for v in aFiles}
    return [{"ProjectId": v["IPROJID"], "Code": v["VPROJCD"], "Name": v["VPROJNM"], "Trash": v["BACTIVE"] != "Y", "Rows": vRows[v["IPROJID"]], "Edits": vEdits.get(v["IPROJID"], 0),
             "Pictures": vFiles.get(v["IPROJID"], {}).get("N", 0), "PictureSize": vFiles.get(v["IPROJID"], {}).get("S", 0)} for v in aProjects]


def read(pDb) -> dict:
    return {"Mongo": mongo(pDb), "Cloudinary": cloudinary(), "Projects": _projects(pDb), "Yellow": nYELLOW, "Red": nRED, "At": now_utc()}


def warn(pDb) -> None:
    """Harian: Admin dikabari saat masuk kuning, dan sekali lagi saat masuk merah."""
    for sName, v in (("MongoDB", mongo(pDb)), ("Cloudinary", cloudinary())):
        if v["State"] == "ON" and v["Level"] != "GREEN":
            notify_service.storage(pDb, sName, int(v["Percent"]), v["Level"])
