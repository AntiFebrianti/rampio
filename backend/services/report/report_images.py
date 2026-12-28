# =========================
# LOGO DAN LATAR LAPORAN (MYDFMESH_TXNREPIMGS). Kecil karena sudah dikecilkan browser, jadi disimpan di database dan ikut cadangan.
#   TEAM = logo tim    COVER_<template> = foto sampul    END_<template> = foto penutup (Thank You)    PAGE_<template> = latar halaman isi. Satu untuk semua project (IPROJID 0), hanya Admin
#   CLIENT = logo client, milik satu project (Manage)
# Isi satu nomor gambar tidak pernah berubah. Mengganti logo membuat nomor baru, jadi laporan yang sudah terkirim tetap memakai logo lamanya.
# =========================
from bson import Binary

from core.audit import write_audit
from core.database import sCOL_CONFIGS, sCOL_REPIMGS, sCOL_REPORTS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc
from services.file.image_type import image_type
from services.project import edit_log

aTEMPLATES = ("MODERN", "PHOTO", "PLAIN")  # sama dengan themes.js
vLABELS = {"TEAM": "Team Logo", "CLIENT": "Client Logo", **{f"COVER_{s}": f"Cover Photo {s.capitalize()}" for s in aTEMPLATES}, **{f"END_{s}": f"Closing Photo {s.capitalize()}" for s in aTEMPLATES}, **{f"PAGE_{s}": f"Page Background {s.capitalize()}" for s in aTEMPLATES}}
nMAX_BYTES = 900 * 1024
sHIDDEN = "REPORT_HIDDEN"  # template yang disembunyikan Admin, berlaku di semua project
nALL = 0


def shown(pDb) -> list[str]:
    """Template yang bisa dipilih. Kalau pengaturannya kosong atau rusak, semuanya tampil."""
    aHidden = (pDb[sCOL_CONFIGS].find_one({"VCONFCD": sHIDDEN}) or {}).get("AVALUES") or []
    return [s for s in aTEMPLATES if s not in aHidden] or list(aTEMPLATES)


def hide(pDb, pAdmin: dict, pTemplate: str, pHide: bool) -> list[str]:
    if pTemplate not in aTEMPLATES:
        raise AppError(422, "INVALID_REQUEST")
    aShown = shown(pDb)
    if pHide and aShown == [pTemplate]:
        raise AppError(409, "REP_LAST_TEMPLATE")
    if pHide == (pTemplate in aShown):
        pDb[sCOL_CONFIGS].update_one({"VCONFCD": sHIDDEN}, {"$addToSet" if pHide else "$pull": {"AVALUES": pTemplate}, "$set": {"DUPDATED": now_utc()}}, upsert=True)
        write_audit(pDb, pAdmin["IUSERID"], "TEMPLATE_HIDDEN" if pHide else "TEMPLATE_SHOWN", "CONFIG", None, {"Template": pTemplate})
    return shown(pDb)


def _owner(pProject: dict, pUse: str) -> int:
    return pProject["IPROJID"] if pUse == "CLIENT" else nALL


def current(pDb, pProject: dict) -> dict:
    aRows = pDb[sCOL_REPIMGS].find({"IPROJID": {"$in": [nALL, pProject["IPROJID"]]}, "BUSED": True, "VUSE": {"$in": list(vLABELS)}}, {"BDATA": 0}).sort("IIMGID", 1)
    return {v["VUSE"]: {"ImageId": v["IIMGID"], "Width": v["IWIDTH"], "Height": v["IHEIGHT"]} for v in aRows}


def _drop_unused(pDb, pOwner: int, pUse: str) -> None:
    """Yang sudah diganti dan tidak dipakai laporan terkirim mana pun."""
    vWhere = {} if pOwner == nALL else {"IPROJID": pOwner}
    for v in list(pDb[sCOL_REPIMGS].find({"IPROJID": pOwner, "VUSE": pUse, "BUSED": False}, {"IIMGID": 1})):
        if not pDb[sCOL_REPORTS].find_one({**vWhere, "AIMAGES": v["IIMGID"]}, {"_id": 1}):
            pDb[sCOL_REPIMGS].delete_one({"IIMGID": v["IIMGID"]})


def _may(pUser: dict, pUse: str) -> None:
    if pUse not in vLABELS:
        raise AppError(422, "INVALID_REQUEST")
    if pUse != "CLIENT" and pUser["VROLE"] != "ADMIN":
        raise AppError(403, "REP_SHARED")


def save(pDb, pUser: dict, pProject: dict, pUse: str, pWidth: int, pHeight: int, pData: bytes) -> dict:
    _may(pUser, pUse)
    if image_type(pData) not in ("image/png", "image/jpeg") or len(pData) > nMAX_BYTES:  # PDF dan PowerPoint tidak mengenal WebP
        raise AppError(422, "REP_IMAGE")
    iOwner, iNew = _owner(pProject, pUse), next_seq(pDb, "SE_TXNREPIMGS")
    pDb[sCOL_REPIMGS].insert_one({"IIMGID": iNew, "IPROJID": iOwner, "VUSE": pUse, "IWIDTH": pWidth, "IHEIGHT": pHeight, "ISIZE": len(pData), "BDATA": Binary(pData), "BUSED": True, "DCREATED": now_utc()})
    pDb[sCOL_REPIMGS].update_many({"IPROJID": iOwner, "VUSE": pUse, "IIMGID": {"$ne": iNew}}, {"$set": {"BUSED": False}})
    _drop_unused(pDb, iOwner, pUse)
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Report", vLABELS[pUse], "", "Uploaded")
    return current(pDb, pProject)


def remove(pDb, pUser: dict, pProject: dict, pUse: str) -> dict:
    _may(pUser, pUse)
    iOwner = _owner(pProject, pUse)
    if pDb[sCOL_REPIMGS].update_many({"IPROJID": iOwner, "VUSE": pUse, "BUSED": True}, {"$set": {"BUSED": False}}).modified_count:
        edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Report", vLABELS[pUse], "Uploaded", "")
    _drop_unused(pDb, iOwner, pUse)
    return current(pDb, pProject)


def read(pDb, pProject: dict, pImageId: int) -> tuple[bytes, str]:
    v = pDb[sCOL_REPIMGS].find_one({"IIMGID": pImageId, "IPROJID": {"$in": [nALL, pProject["IPROJID"]]}})
    if not v:
        raise AppError(404, "REP_MISSING")
    return bytes(v["BDATA"]), image_type(bytes(v["BDATA"]))


def check(pDb, pProject: dict, pIds: list[int]) -> None:
    """Laporan hanya boleh memuat gambar milik project ini atau logo tim."""
    if pDb[sCOL_REPIMGS].count_documents({"IIMGID": {"$in": pIds}, "IPROJID": {"$in": [nALL, pProject["IPROJID"]]}}) != len(pIds):
        raise AppError(422, "REP_SLIDES")
