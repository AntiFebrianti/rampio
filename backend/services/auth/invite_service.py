# =========================
# UNDANGAN MENDAFTAR. Pendaftaran umum ditutup: tanpa link dari Admin, tidak ada yang bisa membuat akun.
# Satu link untuk satu akun. Yang disimpan hanya sidik kuncinya (MSTCONFIGS), jadi isi database tidak cukup untuk mendaftar.
# Akun barunya tetap menunggu persetujuan Admin, karena link bisa saja diteruskan ke orang lain.
# =========================
import hashlib
import secrets
from datetime import timedelta

from core.audit import write_audit
from core.database import sCOL_CONFIGS
from core.errors import AppError
from core.timeutil import now_utc
from services.auth import auth_service
from services.notify import notify_service

nDAYS = 3
sPREFIX = "INVITE_"


def _code(pKey: str) -> str:
    return sPREFIX + hashlib.sha256(pKey.encode()).hexdigest()


def make_invite(pDb, pAdmin: dict) -> dict:
    dNow = now_utc()
    pDb[sCOL_CONFIGS].delete_many({"VCONFCD": {"$regex": f"^{sPREFIX}"}, "DEXPIRES": {"$lte": dNow}})
    sKey = secrets.token_urlsafe(24)
    pDb[sCOL_CONFIGS].insert_one({"VCONFCD": _code(sKey), "DEXPIRES": dNow + timedelta(days=nDAYS), "ICREATOR": pAdmin["IUSERID"], "DUPDATED": dNow})
    write_audit(pDb, pAdmin["IUSERID"], "INVITE_CREATED", "CONFIG")
    return {"Key": sKey}


def _live(pKey: str) -> dict:
    return {"VCONFCD": _code(pKey), "DEXPIRES": {"$gt": now_utc()}}


def check_invite(pDb, pKey: str) -> None:
    if not pDb[sCOL_CONFIGS].find_one(_live(pKey)):
        raise AppError(400, "INVITE_INVALID")


def register(pDb, pKey: str, pUsername: str, pName: str, pEmail: str, pPassword: str, pLang: str) -> None:
    """Undangan diambil dulu supaya tidak terpakai dua kali, lalu dikembalikan bila isian formulirnya ditolak."""
    vInvite = pDb[sCOL_CONFIGS].find_one_and_delete(_live(pKey))
    if not vInvite:
        raise AppError(400, "INVITE_INVALID")
    try:
        vUser = auth_service.register(pDb, pUsername, pName, pEmail, pPassword, pLang)
    except Exception:
        pDb[sCOL_CONFIGS].insert_one(vInvite)
        raise
    notify_service.user_event(pDb, "REGISTER", vUser)
