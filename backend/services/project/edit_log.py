# =========================
# RIWAYAT EDIT PER PROJECT (MYDFMESH_LOGEDITS)
# Lama penyimpanan diatur per project (MSTPROJECTS.IKEEPMON: 3, 6, 12, 24 bulan).
# Yang lebih lama dihapus permanen: seketika saat durasi dipendekkan, dan paling banyak sekali sehari saat project dibuka.
# =========================
import calendar
import re
from datetime import datetime, timedelta

from core.database import sCOL_EDITS, sCOL_PROJECTS
from core.parallel import together
from core.sequence import next_seq
from core.timeutil import now_utc

aKEEP = (3, 6, 12, 24)
nKEEP_DEFAULT = 6


def months_ago(pNow: datetime, pMonths: int) -> datetime:
    """31 Agustus dikurangi 6 bulan = 28/29 Februari."""
    nTotal = pNow.year * 12 + pNow.month - 1 - pMonths
    nYear, nMonth = nTotal // 12, nTotal % 12 + 1
    return pNow.replace(year=nYear, month=nMonth, day=min(pNow.day, calendar.monthrange(nYear, nMonth)[1]))


def _old(pProjectId: int, pMonths: int) -> dict:
    return {"IPROJID": pProjectId, "DLOGDT": {"$lt": months_ago(now_utc(), pMonths)}}


def count_older(pDb, pProjectId: int, pMonths: int) -> int:
    return pDb[sCOL_EDITS].count_documents(_old(pProjectId, pMonths))


def purge(pDb, pProject: dict, pForce: bool = False) -> int:
    dNow = now_utc()
    vFilter = {"IPROJID": pProject["IPROJID"]}
    if not pForce:
        vFilter["$or"] = [{"DPURGED": None}, {"DPURGED": {"$lt": dNow - timedelta(days=1)}}]
    if not pDb[sCOL_PROJECTS].update_one(vFilter, {"$set": {"DPURGED": dNow}}).matched_count:
        return 0  # hari ini sudah
    return pDb[sCOL_EDITS].delete_many(_old(pProject["IPROJID"], pProject["IKEEPMON"])).deleted_count


def write_edit(pDb, pProjectId: int, pUser: dict, pItem: str, pField: str, pOld, pNew, pVia: str = "WEB") -> None:
    write_edits(pDb, pProjectId, pUser, [(pItem, pField, pOld, pNew)], pVia)


def write_edits(pDb, pProjectId: int, pUser: dict, pEdits: list[tuple], pVia: str = "WEB") -> None:
    """pEdits = [(ID data, field, nilai lama, nilai baru)]. Ditulis sekaligus supaya salin / import tetap cepat."""
    if not pEdits:
        return
    dNow = now_utc()
    iFirst = next_seq(pDb, "SE_LOGEDITS", len(pEdits))
    aDocs = [{
        "IEDITID": iFirst + n,
        "IPROJID": pProjectId,
        "DLOGDT": dNow,
        "IACTORID": pUser["IUSERID"],
        "VACTORNM": pUser["VDISPNAME"],  # nama saat itu, tetap terbaca walaupun akunnya berubah
        "VVIA": pVia,
        "VITEMID": sItem,
        "VFIELD": sField,
        "VOLDVAL": "" if vOld is None else str(vOld),
        "VNEWVAL": "" if vNew is None else str(vNew),
    } for n, (sItem, sField, vOld, vNew) in enumerate(pEdits)]
    together(lambda: pDb[sCOL_EDITS].insert_many(aDocs),
             lambda: pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId}, {"$set": {"DLASTUSED": dNow}}))


def clear_before(pDb, pUser: dict, pProject: dict, pUntil: datetime, pDay: str, pConfirm: bool) -> dict:
    """Dihapus sendiri oleh Admin. Tanpa pConfirm hanya dihitung. Penghapusannya selalu tercatat, jadi tidak ada riwayat yang hilang diam-diam."""
    vOld = {"IPROJID": pProject["IPROJID"], "DLOGDT": {"$lt": pUntil}}
    if not pConfirm:
        return {"Count": pDb[sCOL_EDITS].count_documents(vOld)}
    nGone = pDb[sCOL_EDITS].delete_many(vOld).deleted_count
    write_edit(pDb, pProject["IPROJID"], pUser, "History", "Deleted", f"{nGone} entries before {pDay}", "")
    return {"Count": nGone}


vCOLUMNS = {"Time": "DLOGDT", "Id": "VITEMID", "Field": "VFIELD", "User": "VACTORNM"}  # yang bisa disaring atau diurutkan
nCHOICES = 1000


def _match(pProjectId: int, pFind: dict, pSkip: str = "") -> dict:
    """pFind = {item, q, since, until, picks: {kolom: [nilai]}}. pSkip: kolom yang sedang dibuka filternya tidak ikut disaring."""
    vFilter = {"IPROJID": pProjectId}
    aAnd = [{"VITEMID": pFind["item"]}] if pFind.get("item") else []
    aAnd += [{vCOLUMNS[s]: {"$in": a}} for s, a in pFind.get("picks", {}).items() if a and s != pSkip]
    if pFind.get("since"):
        aAnd.append({"DLOGDT": {"$gte": pFind["since"]}})
    if pFind.get("until"):
        aAnd.append({"DLOGDT": {"$lt": pFind["until"]}})
    if (pFind.get("q") or "").strip():
        vText = {"$regex": re.escape(pFind["q"].strip()), "$options": "i"}
        aAnd.append({"$or": [{s: vText} for s in ("VITEMID", "VFIELD", "VOLDVAL", "VNEWVAL", "VACTORNM")]})
    return {**vFilter, **({"$and": aAnd} if aAnd else {})}


def list_edits(pDb, pProjectId: int, pFind: dict, pSort: str = "Time", pDesc: bool = True, pOffset: int = 0, pLimit: int = 50) -> dict:
    """Terbaru dulu, diambil per halaman supaya riwayat panjang tidak dikirim sekaligus."""
    vFilter = _match(pProjectId, pFind)
    aSort = [("DLOGDT", 1 if pSort == "Time" and not pDesc else -1), ("IEDITID", 1 if pSort == "Time" and not pDesc else -1)]
    if pSort != "Time":
        aSort.insert(0, (vCOLUMNS[pSort], -1 if pDesc else 1))
    aRows = pDb[sCOL_EDITS].find(vFilter).sort(aSort).skip(pOffset).limit(pLimit)
    return {
        "Total": pDb[sCOL_EDITS].count_documents(vFilter),
        "Rows": [{
            "EditId": v["IEDITID"], "Time": v["DLOGDT"], "User": v["VACTORNM"], "Via": v["VVIA"], "Id": v["VITEMID"],
            "Field": v["VFIELD"], "OldValue": v["VOLDVAL"], "NewValue": v["VNEWVAL"],
        } for v in aRows],
    }


def list_choices(pDb, pProjectId: int, pFind: dict, pColumn: str) -> list:
    """Pilihan filter satu kolom beserta jumlahnya: [[nilai, jumlah]]."""
    aRows = pDb[sCOL_EDITS].aggregate([
        {"$match": _match(pProjectId, pFind, pColumn)},
        {"$group": {"_id": f"${vCOLUMNS[pColumn]}", "n": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
        {"$limit": nCHOICES},
    ])
    return [[v["_id"], v["n"]] for v in aRows]
