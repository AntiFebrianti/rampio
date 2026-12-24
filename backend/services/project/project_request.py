# =========================
# PENGAJUAN PROJECT oleh anggota (Manage di minimal satu project), menunggu persetujuan Admin.
# Disimpan sebagai project yang belum aktif, jadi kodenya sudah terpesan dan tidak ada yang bisa membukanya: get_project hanya mengenal BACTIVE Y.
#   BACTIVE W = menunggu, R = ditolak (bisa diperbaiki dan diajukan lagi, atau terhapus sendiri setelah nDAYS hari)
#   OREQ      = pengaju, log pertama, kategori pilihannya, dan alasan bila ditolak. Nomor kategori baru dibuat saat disetujui
# =========================
from datetime import timedelta

from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.database import sCOL_PROJECTS, sCOL_USERS
from core.errors import AppError
from core.timeutil import now_utc
from services.auth import user_service
from services.notify import notify_service
from services.project import category_service, edit_log, project_service

nMAX, nDAYS = 3, 30
aWAIT = ["W", "R"]


def _res(pDoc: dict, pCats: list[dict], pUser: dict) -> dict:
    vReq = pDoc["OREQ"]
    return {"RequestId": pDoc["IPROJID"], "Code": pDoc["VPROJCD"], "Name": pDoc["VPROJNM"], "State": "WAIT" if pDoc["BACTIVE"] == "W" else "REJECTED", "Logs": vReq["ALOGS"],
            "Category": next(({"Id": v["Id"], "Name": v["Name"]} for v in pCats if v["Id"] == vReq["VCATID"]), None), "By": vReq["VNAME"], "At": vReq["DAT"], "Reason": vReq["VREASON"],
            "Mine": vReq["IUSERID"] == pUser["IUSERID"]}


def list_requests(pDb, pUser: dict) -> list[dict]:
    """Admin: semua yang menunggu. Yang lain: miliknya sendiri, termasuk yang ditolak."""
    vWhere = {"BACTIVE": "W"} if pUser["VROLE"] == "ADMIN" else {"BACTIVE": {"$in": aWAIT}, "OREQ.IUSERID": pUser["IUSERID"]}
    aRows = list(pDb[sCOL_PROJECTS].find(vWhere).sort("IPROJID", 1))
    aCats = category_service.load(pDb) if aRows else []
    return [_res(v, aCats, pUser) for v in aRows]


def _request(pDb, pUser: dict, pCategory: str, pLogs: list[str]) -> dict:
    if pCategory and not any(v["Id"] == pCategory for v in category_service.load(pDb)):
        raise AppError(422, "CAT_GONE")
    return {"BACTIVE": "W", "OREQ": {"IUSERID": pUser["IUSERID"], "VNAME": pUser["VDISPNAME"], "DAT": now_utc(), "ALOGS": pLogs, "VCATID": pCategory, "VREASON": ""}}


def ask(pDb, pUser: dict, pName: str, pCode: str, pCategory: str, pLogs: list[str]) -> list[dict]:
    if pDb[sCOL_PROJECTS].count_documents({"BACTIVE": {"$in": aWAIT}, "OREQ.IUSERID": pUser["IUSERID"]}) >= nMAX:
        raise AppError(409, "REQ_MANY", n=nMAX)
    vDoc = project_service.new_doc(pDb, pName, pCode, edit_log.nKEEP_DEFAULT)
    vProject = project_service.insert_doc(pDb, {**vDoc, **_request(pDb, pUser, pCategory, pLogs)})
    write_audit(pDb, pUser["IUSERID"], "PROJECT_REQUESTED", "PROJECT", vProject["IPROJID"])
    notify_service.project_asked(pDb, pUser, vProject)
    return list_requests(pDb, pUser)


def _mine(pDb, pUser: dict, pId: int) -> dict:
    vDoc = pDb[sCOL_PROJECTS].find_one({"IPROJID": pId, "BACTIVE": {"$in": aWAIT}, "OREQ.IUSERID": pUser["IUSERID"]})
    if not vDoc:
        raise AppError(404, "REQ_GONE")
    return vDoc


def change(pDb, pUser: dict, pId: int, pName: str, pCode: str, pCategory: str, pLogs: list[str]) -> list[dict]:
    """Diperbaiki pengajunya, lalu menunggu lagi."""
    vOld = _mine(pDb, pUser, pId)
    vDoc = project_service.new_doc(pDb, pName, pCode, vOld["IKEEPMON"], pId)
    vNew = {"VPROJCD": vDoc["VPROJCD"], "VPROJNM": vDoc["VPROJNM"], "DUPDATED": vDoc["DUPDATED"], **_request(pDb, pUser, pCategory, pLogs)}
    try:
        bSaved = pDb[sCOL_PROJECTS].update_one({"IPROJID": pId, "BACTIVE": {"$in": aWAIT}}, {"$set": vNew}).matched_count
    except DuplicateKeyError as vError:
        raise AppError(409, "PROJECT_CODE_TAKEN") from vError
    if not bSaved:  # baru saja disetujui
        raise AppError(404, "REQ_GONE")
    notify_service.resolve(pDb, "PROJASK", pId)
    notify_service.project_asked(pDb, pUser, {**vOld, **vNew})
    return list_requests(pDb, pUser)


def cancel(pDb, pUser: dict, pId: int) -> list[dict]:
    _mine(pDb, pUser, pId)
    if not pDb[sCOL_PROJECTS].delete_one({"IPROJID": pId, "BACTIVE": {"$in": aWAIT}}).deleted_count:
        raise AppError(404, "REQ_GONE")
    notify_service.resolve(pDb, "PROJASK", pId)
    return list_requests(pDb, pUser)


def _waiting(pDb, pId: int) -> dict:
    vDoc = pDb[sCOL_PROJECTS].find_one({"IPROJID": pId, "BACTIVE": "W"})
    if not vDoc:
        raise AppError(404, "REQ_GONE")
    return vDoc


def approve(pDb, pAdmin: dict, pId: int, pAccess: str) -> dict:
    """Pengaju langsung mendapat akses pilihan Admin. Anggota lain diatur di halaman Users."""
    vDoc = _waiting(pDb, pId)
    vReq, dNow = vDoc["OREQ"], now_utc()
    sCategory = vReq["VCATID"] if any(v["Id"] == vReq["VCATID"] for v in category_service.load(pDb)) else ""  # bisa sudah dihapus selama menunggu
    vNew = {"BACTIVE": "Y", "DUPDATED": dNow, "DLASTUSED": dNow, **category_service.assign(pDb, vDoc, sCategory)}
    # Isi yang disetujui harus sama dengan yang dibaca Admin: bila pengajunya baru saja mengubahnya, DAT sudah berbeda
    if not pDb[sCOL_PROJECTS].update_one({"IPROJID": pId, "BACTIVE": "W", "OREQ.DAT": vReq["DAT"]}, {"$set": vNew, "$unset": {"OREQ": ""}}).matched_count:
        raise AppError(404, "REQ_GONE")
    vProject = {**{s: v for s, v in vDoc.items() if s != "OREQ"}, **vNew}
    vAsker = {"IUSERID": vReq["IUSERID"], "VDISPNAME": vReq["VNAME"]}
    project_service.fill_new(pDb, vAsker, vProject, vReq["ALOGS"])
    edit_log.write_edit(pDb, pId, pAdmin, vProject["VPROJCD"], "Approved", "", vProject["VPROJNM"])
    write_audit(pDb, pAdmin["IUSERID"], "PROJECT_APPROVED", "PROJECT", pId)
    if pAccess != user_service.sNONE and pDb[sCOL_USERS].find_one({"IUSERID": vReq["IUSERID"], "VROLE": "MEMBER", "VSTATUS": "ACTIVE", "BACTIVE": "Y"}):
        user_service.set_access(pDb, pAdmin, vReq["IUSERID"], {pId: pAccess})
    notify_service.resolve(pDb, "PROJASK", pId)
    notify_service.project_answered(pDb, vReq["IUSERID"], vProject, True)
    return project_service.project_res(pDb, vProject)


def reject(pDb, pAdmin: dict, pId: int, pReason: str) -> list[dict]:
    vDoc = _waiting(pDb, pId)
    if not pReason.strip():
        raise AppError(422, "REQ_REASON")
    if not pDb[sCOL_PROJECTS].update_one({"IPROJID": pId, "BACTIVE": "W"}, {"$set": {"BACTIVE": "R", "OREQ.VREASON": pReason.strip(), "DUPDATED": now_utc()}}).matched_count:
        raise AppError(404, "REQ_GONE")
    write_audit(pDb, pAdmin["IUSERID"], "PROJECT_REJECTED", "PROJECT", pId, {"Reason": pReason.strip()[:200]})
    notify_service.resolve(pDb, "PROJASK", pId)
    notify_service.project_answered(pDb, vDoc["OREQ"]["IUSERID"], vDoc, False)
    return list_requests(pDb, pAdmin)


def purge(pDb) -> None:
    """Yang ditolak dan tidak diperbaiki melepas kodenya lagi."""
    pDb[sCOL_PROJECTS].delete_many({"BACTIVE": "R", "DUPDATED": {"$lt": now_utc() - timedelta(days=nDAYS)}})
