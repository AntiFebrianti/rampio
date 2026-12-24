# =========================
# DEPENDENCY: USER YANG SEDANG LOGIN & HAK AKSES PROJECT
# Akses selalu dicek ke database pada setiap request, jadi pencabutan berlaku seketika.
# =========================
from fastapi import Depends, Request

from core.database import get_db, sCOL_MEMBERS, sCOL_PROJECTS, sCOL_USERS
from core.errors import AppError
from core.guest import guest_project, guest_user, is_guest_path
from core.security import create_session_token, decode_session_token, nRENEW_AFTER_SECONDS, sCOOKIE_SESSION
from core.timeutil import now_utc


def find_user(pRequest: Request) -> dict | None:
    sToken = pRequest.cookies.get(sCOOKIE_SESSION)
    vPayload = decode_session_token(sToken) if sToken else None
    if not vPayload:
        return None
    vUser = get_db()[sCOL_USERS].find_one({
        "IUSERID": int(vPayload["sub"]), "ISESSVER": vPayload["ver"], "VSTATUS": "ACTIVE", "BACTIVE": "Y",
    })
    if not vUser:
        pRequest.state.bClearCookie = True
        return None
    # Diperpanjang hanya bila usernya benar-benar aktif (header ini dari shared/idle.js), bukan oleh pengambilan data berkala tiap 15 detik.
    # Cookie barunya dipasang oleh middleware di app.py
    if pRequest.headers.get("X-DFM-Active") == "1" and int(now_utc().timestamp()) - int(vPayload["iat"]) > nRENEW_AFTER_SECONDS:
        pRequest.state.sNewToken = create_session_token(vUser)
    return vUser


def get_user(vRequest: Request) -> dict:
    if is_guest_path(vRequest):  # client lewat link; sesi user biasa sengaja tidak dilihat di alamat ini
        return guest_user(vRequest)
    vUser = find_user(vRequest)
    if not vUser:
        raise AppError(401, "NOT_SIGNED_IN")
    return vUser


def get_admin(vUser: dict = Depends(get_user)) -> dict:
    if vUser["VROLE"] != "ADMIN":
        raise AppError(403, "ADMIN_ONLY")
    return vUser


def get_manager(vUser: dict = Depends(get_user)) -> dict:
    """Admin, atau Manage di minimal satu project yang masih dipakai: boleh mengajukan project baru."""
    if vUser["VROLE"] == "ADMIN":
        return vUser
    vDb = get_db()
    aIds = [v["IPROJID"] for v in vDb[sCOL_MEMBERS].find({"IUSERID": vUser["IUSERID"], "BACTIVE": "Y"}) if member_access(v) == "MANAGE"] if vUser["VROLE"] == "MEMBER" else []
    if not aIds or not vDb[sCOL_PROJECTS].find_one({"IPROJID": {"$in": aIds}, "BACTIVE": "Y"}, {"IPROJID": 1}):
        raise AppError(403, "MANAGE_ONLY")
    return vUser


def member_access(pMember: dict) -> str:
    """VIEW = hanya melihat, EDIT = boleh mengisi, MANAGE = EDIT + merapikan Master, menghapus data, link client. Data dari sebelum ada tingkat akses dianggap EDIT."""
    return pMember.get("VACCESS") or "EDIT"


def get_project(iProject: int, vRequest: Request, vUser: dict = Depends(get_user)) -> dict:
    """Project pada alamat /projects/{iProject}/... Tanpa akses dijawab 404, supaya keberadaan project client lain tidak bocor."""
    if vUser["VROLE"] == "GUEST":
        return guest_project(vRequest, iProject, vUser)
    vDb = get_db()
    vProject = vDb[sCOL_PROJECTS].find_one({"IPROJID": iProject, "BACTIVE": "Y"})
    sAccess = "MANAGE"
    if vProject and vUser["VROLE"] != "ADMIN":
        vMember = vDb[sCOL_MEMBERS].find_one({"IPROJID": iProject, "IUSERID": vUser["IUSERID"], "BACTIVE": "Y"})
        vProject = vProject if vMember else None
        sAccess = member_access(vMember) if vMember else ""
    if not vProject:
        raise AppError(404, "PROJECT_MISSING")
    return {**vProject, "sAccess": sAccess}  # sAccess = hak user yang meminta, tidak disimpan di database


def get_project_edit(vProject: dict = Depends(get_project)) -> dict:
    """Wajib dipakai endpoint yang mengubah isi project."""
    if vProject["sAccess"] not in ("EDIT", "MANAGE"):
        raise AppError(403, "VIEW_ONLY")
    return vProject


def get_project_manage(vProject: dict = Depends(get_project)) -> dict:
    """Untuk tindakan yang berdampak ke banyak data: ubah nama / hapus di Master."""
    if vProject["sAccess"] != "MANAGE":
        raise AppError(403, "MANAGE_ONLY")
    return vProject
