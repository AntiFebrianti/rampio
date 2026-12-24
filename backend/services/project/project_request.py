# =========================
# PENGAJUAN PROJECT oleh anggota (Manage di minimal satu project), menunggu persetujuan Admin.
# Disimpan sebagai project yang belum aktif, jadi tidak ada yang bisa membukanya: get_project hanya mengenal BACTIVE Y.
#   BACTIVE W = menunggu, kodenya terpesan. R = ditolak, kodenya dilepas; bisa diperbaiki dan diajukan lagi, atau terhapus sendiri setelah nDAYS hari
#   OREQ      = pengaju, log pertama, usulan akses anggota, dengan Timeline atau tidak, kategori, dan alasan bila ditolak. Nomor kategori baru dibuat saat disetujui
# =========================
import re
from datetime import timedelta

from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.database import sCOL_PROJECTS, sCOL_USERS
from core.errors import AppError
from core.timeutil import now_utc
from services.auth import user_service
from services.notify import notify_service
from services.project import category_service, edit_log, project_service

nMAX, nDAYS, nMAX_PEOPLE = 3, 30, 100
aWAIT = ["W", "R"]


# =========================
# ANGGOTA YANG DIUSULKAN
# =========================
def people(pDb) -> list[dict]:
    """Yang bisa diusulkan: anggota aktif, hanya namanya. Admin tidak ikut, karena selalu bisa membuka semua project."""
    aRows = list(pDb[sCOL_USERS].find({"VROLE": "MEMBER", "VSTATUS": "ACTIVE", "BACTIVE": "Y"}, {"IUSERID": 1, "VDISPNAME": 1, "VUSERNAME": 1}))
    aNames = [v["VDISPNAME"].casefold() for v in aRows]
    return sorted(({"UserId": v["IUSERID"], "Name": f"{v['VDISPNAME']} ({v['VUSERNAME']})" if aNames.count(v["VDISPNAME"].casefold()) > 1 else v["VDISPNAME"]} for v in aRows),
                  key=lambda v: v["Name"].casefold())


def _access(pPeople: list[dict], pAccess: dict[int, str]) -> dict[int, str]:
    """Hanya anggota aktif. Tanpa akses = tidak diusulkan."""
    if set(pAccess) - {v["UserId"] for v in pPeople}:
        raise AppError(404, "USER_MISSING")
    return {i: s for i, s in pAccess.items() if s != user_service.sNONE}


def _asked(pReq: dict) -> dict[int, str]:
    return {v["IUSERID"]: v["VACCESS"] for v in pReq.get("AACCESS") or [{"IUSERID": pReq["IUSERID"], "VACCESS": "MANAGE"}]}


def _res(pDoc: dict, pCats: list[dict], pNames: dict[int, str], pUser: dict) -> dict:
    vReq = pDoc["OREQ"]
    return {"RequestId": pDoc["IPROJID"], "Code": vReq.get("VCODE") or pDoc["VPROJCD"], "Name": pDoc["VPROJNM"], "State": "WAIT" if pDoc["BACTIVE"] == "W" else "REJECTED", "Logs": vReq["ALOGS"],
            "Category": next(({"Id": v["Id"], "Name": v["Name"]} for v in pCats if v["Id"] == vReq["VCATID"]), None), "By": vReq["VNAME"], "ById": vReq["IUSERID"], "At": vReq["DAT"], "Reason": vReq["VREASON"],
            "Plan": vReq.get("BPLAN", False), "Ver": vReq.get("IVER", 1), "Mine": vReq["IUSERID"] == pUser["IUSERID"],
            "People": [{"UserId": i, "Name": pNames[i], "Access": s} for i, s in _asked(vReq).items() if i in pNames]}  # yang sudah tidak aktif tidak ikut


def list_requests(pDb, pUser: dict) -> list[dict]:
    """Admin: semua yang menunggu. Yang lain: miliknya sendiri, termasuk yang ditolak."""
    vWhere = {"BACTIVE": "W"} if pUser["VROLE"] == "ADMIN" else {"BACTIVE": {"$in": aWAIT}, "OREQ.IUSERID": pUser["IUSERID"]}
    aRows = list(pDb[sCOL_PROJECTS].find(vWhere).sort("IPROJID", 1))
    if not aRows:
        return []
    aCats, vNames = category_service.load(pDb), {v["UserId"]: v["Name"] for v in people(pDb)}
    return [_res(v, aCats, vNames, pUser) for v in aRows]


# =========================
# MENGAJUKAN
# =========================
def _request(pDb, pUser: dict, p: dict, pVer: int = 1) -> dict:
    if p["category"] and not any(v["Id"] == p["category"] for v in category_service.load(pDb)):
        raise AppError(422, "CAT_GONE")
    vAccess = {pUser["IUSERID"]: "MANAGE", **{i: s for i, s in _access(people(pDb), p["access"]).items() if i != pUser["IUSERID"]}}
    return {"BACTIVE": "W", "OREQ": {"IUSERID": pUser["IUSERID"], "VNAME": pUser["VDISPNAME"], "DAT": now_utc(), "ALOGS": p["logs"], "VCATID": p["category"], "VREASON": "", "BPLAN": p["plan"],
                                     "AACCESS": [{"IUSERID": i, "VACCESS": s} for i, s in vAccess.items()], "IVER": pVer}}


def _check_name(pDb, pName: str, pOwnId: int, pBefore: bool = False) -> None:
    """Nama yang sama dengan project aktif atau pengajuan lain ditolak. pBefore: hanya yang lebih dulu tersimpan, untuk dua pengajuan di saat bersamaan."""
    vSame = {"VPROJNM": {"$regex": f"^{re.escape(pName)}$", "$options": "i"}, "BACTIVE": {"$in": ["Y", "W"]}, "IPROJID": {"$lt": pOwnId} if pBefore else {"$ne": pOwnId}}
    if vRow := pDb[sCOL_PROJECTS].find_one(vSame, {"BACTIVE": 1}):
        raise AppError(409, "REQ_NAME_WAIT" if vRow["BACTIVE"] == "W" else "REQ_NAME_TAKEN")


def ask(pDb, pUser: dict, p: dict) -> list[dict]:
    if pDb[sCOL_PROJECTS].count_documents({"BACTIVE": {"$in": aWAIT}, "OREQ.IUSERID": pUser["IUSERID"]}) >= nMAX:
        raise AppError(409, "REQ_MANY", n=nMAX)
    vDoc = project_service.new_doc(pDb, p["name"], p["code"], edit_log.nKEEP_DEFAULT)
    _check_name(pDb, vDoc["VPROJNM"], 0)
    vProject = project_service.insert_doc(pDb, {**vDoc, **_request(pDb, pUser, p)})
    try:
        _check_name(pDb, vDoc["VPROJNM"], vProject["IPROJID"], True)
    except AppError:
        pDb[sCOL_PROJECTS].delete_one({"IPROJID": vProject["IPROJID"], "BACTIVE": "W"})
        raise
    write_audit(pDb, pUser["IUSERID"], "PROJECT_REQUESTED", "PROJECT", vProject["IPROJID"])
    notify_service.project_asked(pDb, pUser, vProject)
    return list_requests(pDb, pUser)


def _mine(pDb, pUser: dict, pId: int) -> dict:
    vDoc = pDb[sCOL_PROJECTS].find_one({"IPROJID": pId, "BACTIVE": {"$in": aWAIT}, "OREQ.IUSERID": pUser["IUSERID"]})
    if not vDoc:
        raise AppError(404, "REQ_GONE")
    return vDoc


def change(pDb, pUser: dict, pId: int, p: dict) -> list[dict]:
    """Diperbaiki pengajunya, lalu menunggu lagi."""
    vOld = _mine(pDb, pUser, pId)
    vDoc = project_service.new_doc(pDb, p["name"], p["code"], vOld["IKEEPMON"], pId)
    _check_name(pDb, vDoc["VPROJNM"], pId)
    vNew = {"VPROJCD": vDoc["VPROJCD"], "VPROJNM": vDoc["VPROJNM"], "DUPDATED": vDoc["DUPDATED"], **_request(pDb, pUser, p, vOld["OREQ"].get("IVER", 1) + 1)}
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


# =========================
# JAWABAN ADMIN
# =========================
def _waiting(pDb, pId: int) -> dict:
    vDoc = pDb[sCOL_PROJECTS].find_one({"IPROJID": pId, "BACTIVE": "W"})
    if not vDoc:
        raise AppError(404, "REQ_GONE")
    return vDoc


def approve(pDb, pAdmin: dict, pId: int, pVer: int, pAccess: dict[int, str]) -> dict:
    """pAccess = akses akhir menurut Admin, boleh berbeda dari usulannya. Perbedaannya dikabarkan ke pengaju dan tercatat di History.
    pVer: yang disetujui harus sama dengan yang dibaca Admin. Bila pengajunya baru saja mengubahnya, Admin diminta memeriksa lagi."""
    vDoc = _waiting(pDb, pId)
    vReq, dNow, aPeople = vDoc["OREQ"], now_utc(), people(pDb)
    vAccess, vNames = _access(aPeople, pAccess), {v["UserId"]: v["Name"] for v in aPeople}
    sCategory = vReq["VCATID"] if any(v["Id"] == vReq["VCATID"] for v in category_service.load(pDb)) else ""  # bisa sudah dihapus selama menunggu
    if pVer != vReq.get("IVER", 1):
        raise AppError(409, "REQ_GONE")
    vNew = {"BACTIVE": "Y", "DUPDATED": dNow, "DLASTUSED": dNow, **category_service.assign(pDb, vDoc, sCategory)}
    if not pDb[sCOL_PROJECTS].update_one({"IPROJID": pId, "BACTIVE": "W", "OREQ.DAT": vReq["DAT"]}, {"$set": vNew, "$unset": {"OREQ": ""}}).matched_count:
        raise AppError(409, "REQ_GONE")
    vProject = {**{s: v for s, v in vDoc.items() if s != "OREQ"}, **vNew}
    project_service.fill_new(pDb, {"IUSERID": vReq["IUSERID"], "VDISPNAME": vReq["VNAME"]}, vProject, vReq["ALOGS"])
    for iUser, sAccess in vAccess.items():
        user_service.put_access(pDb, iUser, pId, sAccess)
    vAsked = {i: s for i, s in _asked(vReq).items() if i in vNames}
    aChanges = [{"Name": vNames[i], "From": vAsked.get(i, user_service.sNONE), "To": vAccess.get(i, user_service.sNONE)} for i in {**vAsked, **vAccess} if vAsked.get(i) != vAccess.get(i)]
    edit_log.write_edits(pDb, pId, pAdmin, [(vProject["VPROJCD"], "Approved", "", vProject["VPROJNM"]), *((vProject["VPROJCD"], f"Access: {v['Name']}", v["From"], v["To"]) for v in aChanges)])
    write_audit(pDb, pAdmin["IUSERID"], "PROJECT_APPROVED", "PROJECT", pId, {str(i): s for i, s in vAccess.items()})
    notify_service.resolve(pDb, "PROJASK", pId)
    notify_service.project_answered(pDb, vReq["IUSERID"], vProject, True, {"Changes": aChanges[:10], "Open": vReq["IUSERID"] in vAccess, "Plan": vReq.get("BPLAN", False) and vAccess.get(vReq["IUSERID"]) == "MANAGE"})
    return project_service.project_res(pDb, vProject)


def reject(pDb, pAdmin: dict, pId: int, pReason: str) -> list[dict]:
    vDoc = _waiting(pDb, pId)
    if not pReason.strip():
        raise AppError(422, "REQ_REASON")
    if not pDb[sCOL_PROJECTS].update_one({"IPROJID": pId, "BACTIVE": "W"}, {"$set": {"BACTIVE": "R", "OREQ.VREASON": pReason.strip(), "DUPDATED": now_utc()}}).matched_count:
        raise AppError(404, "REQ_GONE")
    project_service.free_code(pDb, vDoc)
    write_audit(pDb, pAdmin["IUSERID"], "PROJECT_REJECTED", "PROJECT", pId, {"Reason": pReason.strip()[:200]})
    notify_service.resolve(pDb, "PROJASK", pId)
    notify_service.project_answered(pDb, vDoc["OREQ"]["IUSERID"], vDoc, False, {"Reason": pReason.strip()})
    return list_requests(pDb, pAdmin)


def purge(pDb) -> None:
    pDb[sCOL_PROJECTS].delete_many({"BACTIVE": "R", "DUPDATED": {"$lt": now_utc() - timedelta(days=nDAYS)}})
