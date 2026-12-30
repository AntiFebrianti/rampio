# =========================
# TAMU: client yang masuk lewat link, tanpa akun. Kunci di link dan sesi tamu dihitung dari JWT_SECRET_KEY,
# jadi isi database saja tidak cukup untuk membuka link. Mengganti VNONCE mematikan link dan semua sesinya seketika.
# =========================
import base64
import hashlib
import hmac
from datetime import timedelta

import jwt
from fastapi import Request

from core.database import get_db, sCOL_LINKS, sCOL_PROJECTS
from core.errors import AppError
from core.settings import get_settings
from core.timeutil import now_utc

sPREFIX = "/api/guest/"
sCOOKIE_GUEST = "DFM_GUEST"
nSESSION_DAYS = 30


def link_key(pLink: dict) -> str:
    aSign = hmac.new(get_settings().JWT_SECRET_KEY.encode(), f"link:{pLink['ILINKID']}:{pLink['VNONCE']}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(aSign[:18]).decode()


def live_link(pLinkId: int) -> dict:
    """Link yang masih berlaku. Alasan ditolaknya sengaja tidak dirinci."""
    vLink = get_db()[sCOL_LINKS].find_one({"ILINKID": pLinkId, "BACTIVE": "Y", "DEXPIRES": {"$gt": now_utc()}})
    if not vLink or not get_db()[sCOL_PROJECTS].find_one({"IPROJID": vLink["IPROJID"], "BACTIVE": "Y"}):
        raise AppError(401, "LINK_INVALID")
    return vLink


def check_key(pLinkId: int, pKey: str) -> dict:
    vLink = live_link(pLinkId)
    if not hmac.compare_digest(link_key(vLink).encode(), pKey.encode()):
        raise AppError(401, "LINK_INVALID")
    return vLink


# =========================
# SESI TAMU. Kunci tanda tangannya berbeda dari sesi user, jadi keduanya tidak pernah bisa tertukar.
# =========================
def _secret() -> str:
    return get_settings().JWT_SECRET_KEY + "|guest"


def person_of(pLink: dict, pEmail: str) -> dict | None:
    """Orang di daftar link ini. Hanya dipakai untuk link orang tertentu (VMODE PEOPLE)."""
    return next((v for v in pLink.get("APEOPLE") or [] if v["VEMAIL"] == pEmail), None)


def only_people(pLink: dict) -> bool:
    return pLink.get("VMODE") == "PEOPLE"  # link lama tidak punya VMODE: siapa saja yang punya link


def guest_cookie(pLink: dict, pName: str, pEmail: str = "") -> dict:
    """Berlaku hanya untuk alamat link ini, jadi beberapa link bisa dibuka di satu browser."""
    dNow = now_utc()
    sToken = jwt.encode({"lnk": pLink["ILINKID"], "ver": pLink["VNONCE"], "nam": pName, "eml": pEmail, "exp": int((dNow + timedelta(days=nSESSION_DAYS)).timestamp())},
                        _secret(), algorithm="HS256")
    return {"key": sCOOKIE_GUEST, "value": sToken, "httponly": True, "secure": get_settings().APP_ENV == "production", "samesite": "lax",
            "path": f"{sPREFIX}{pLink['ILINKID']}", "max_age": nSESSION_DAYS * 86400}


def session(pRequest: Request, pLink: dict) -> tuple[str, str] | None:
    """Hasil: (nama, email). Orang yang dihapus dari daftar langsung keluar, walaupun sesinya masih berlaku."""
    try:
        v = jwt.decode(pRequest.cookies.get(sCOOKIE_GUEST, ""), _secret(), algorithms=["HS256"], options={"require": ["exp", "lnk", "ver", "nam"]})
    except jwt.InvalidTokenError:
        return None
    if v["lnk"] != pLink["ILINKID"] or v["ver"] != pLink["VNONCE"] or (only_people(pLink) and not person_of(pLink, v.get("eml", ""))):
        return None
    return v["nam"], v.get("eml", "")


def is_guest_path(pRequest: Request) -> bool:
    return pRequest.url.path.startswith(sPREFIX)


def guest_user(pRequest: Request) -> dict:
    """Bentuknya sama dengan user biasa. ID-nya minus nomor link, jadi tidak pernah sama dengan akun mana pun."""
    vLink = live_link(int(pRequest.path_params["iLink"]))
    vSession = session(pRequest, vLink)
    if not vSession:
        raise AppError(401, "GUEST_NAME")
    sName = vSession[0]
    return {"IUSERID": -vLink["ILINKID"], "VROLE": "GUEST", "VDISPNAME": f"{sName} ({vLink['VLABEL']})", "sGuest": sName, "vLink": vLink}


def guest_project(pRequest: Request, pProjectId: int, pUser: dict) -> dict:
    """Hanya project dan log milik link ini. Selain itu dijawab 'tidak ditemukan'."""
    vLink = pUser["vLink"]
    if pProjectId != vLink["IPROJID"]:
        raise AppError(404, "PROJECT_MISSING")
    sLog = pRequest.path_params.get("sLog")
    if sLog is not None and sLog not in vLink["ALOGS"]:
        raise AppError(404, "LOG_MISSING")
    vProject = get_db()[sCOL_PROJECTS].find_one({"IPROJID": pProjectId, "BACTIVE": "Y"})
    return {**vProject, "sAccess": vLink["VACCESS"], "aGuestLogs": vLink["ALOGS"]}


def owns(pUser: dict, pDoc: dict) -> bool:
    """Milik sendiri. Untuk tamu: dibuat lewat link yang sama dengan nama yang sama."""
    return pDoc["ICREATOR"] == pUser["IUSERID"] and ("sGuest" not in pUser or pDoc["VCREATOR"].startswith(f"{pUser['sGuest']} ("))
