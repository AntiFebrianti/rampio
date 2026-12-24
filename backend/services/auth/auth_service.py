# =========================
# REGISTRASI, LOGIN, GANTI PASSWORD, PILIHAN TAMPILAN
# Akun baru berstatus PENDING dan belum bisa masuk sampai disetujui Admin (user_service.py).
# =========================
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.database import sCOL_USERS
from core.errors import AppError
from core.i18n import norm_lang
from core.security import hash_secret, sDUMMY_HASH, verify_secret
from core.sequence import next_seq
from core.timeutil import now_utc
from services.auth.user_common import (
    clean_email, clean_name, clean_username, confirm_password, find_by_identity, require_strong_password,
)

nMAX_PENDING = 50  # pendaftaran berhenti bila antrean persetujuan penuh, agar tidak bisa dibanjiri


def create_user(pDb, pUsername: str, pName: str, pEmail: str, pPassword: str, pLang: str,
                pRole: str = "MEMBER", pStatus: str = "PENDING") -> dict:
    sUsername, sName, sEmail = clean_username(pUsername), clean_name(pName), clean_email(pEmail)
    require_strong_password(pPassword, sUsername)
    if pDb[sCOL_USERS].find_one({"VUSERNAME": sUsername}):
        raise AppError(409, "USERNAME_TAKEN")
    if pDb[sCOL_USERS].find_one({"VEMAIL": sEmail}):
        raise AppError(409, "EMAIL_TAKEN")
    dNow = now_utc()
    vUser = {
        "IUSERID": next_seq(pDb, "SE_MSTUSERS"),
        "VUSERNAME": sUsername,
        "VDISPNAME": sName,
        "VEMAIL": sEmail,
        "VPASSHASH": hash_secret(pPassword),
        "VROLE": pRole,
        "VSTATUS": pStatus,
        "ISESSVER": 1,
        "IFAILCNT": 0,
        "DLOCKUNTIL": None,
        "VTHEME": "LIGHT",
        "VLANG": norm_lang(pLang),
        "BACTIVE": "Y",
        "DCREATED": dNow,
        "DUPDATED": dNow,
    }
    try:
        pDb[sCOL_USERS].insert_one(vUser)
    except DuplicateKeyError as vError:  # dua pendaftaran bersamaan
        sKey = str((vError.details or {}).get("keyPattern", ""))
        raise AppError(409, "USERNAME_TAKEN" if "VUSERNAME" in sKey else "EMAIL_TAKEN") from vError
    write_audit(pDb, vUser["IUSERID"], "REGISTERED", "USER", vUser["IUSERID"], {"Role": pRole, "Status": pStatus})
    return vUser


def register(pDb, pUsername: str, pName: str, pEmail: str, pPassword: str, pLang: str) -> dict:
    if pDb[sCOL_USERS].count_documents({"VSTATUS": "PENDING"}) >= nMAX_PENDING:
        raise AppError(429, "REG_FULL")
    return create_user(pDb, pUsername, pName, pEmail, pPassword, pLang)


def login(pDb, pIdentity: str, pPassword: str) -> dict:
    vUser = find_by_identity(pDb, pIdentity)
    if not vUser:
        verify_secret(pPassword, sDUMMY_HASH)
        raise AppError(401, "LOGIN_FAILED")
    confirm_password(pDb, vUser, pPassword, "LOGIN_FAILED", 401)
    # Status akun hanya diberitahukan setelah password benar
    if vUser["VSTATUS"] == "PENDING":
        raise AppError(403, "ACCOUNT_PENDING")
    if vUser["VSTATUS"] != "ACTIVE" or vUser["BACTIVE"] != "Y":
        raise AppError(403, "ACCOUNT_CLOSED")
    write_audit(pDb, vUser["IUSERID"], "LOGIN", "USER", vUser["IUSERID"])
    return vUser


def change_password(pDb, pUser: dict, pOld: str, pNew: str) -> dict:
    confirm_password(pDb, pUser, pOld)
    require_strong_password(pNew, pUser["VUSERNAME"])
    if pOld == pNew:
        raise AppError(422, "PW_SAME")
    vUser = set_password(pDb, pUser["IUSERID"], pNew)
    write_audit(pDb, pUser["IUSERID"], "PASSWORD_CHANGED", "USER", pUser["IUSERID"])
    return vUser


def set_password(pDb, pUserId: int, pNew: str) -> dict:
    """ISESSVER naik: semua perangkat lain langsung keluar."""
    return pDb[sCOL_USERS].find_one_and_update(
        {"IUSERID": pUserId},
        {"$set": {"VPASSHASH": hash_secret(pNew), "IFAILCNT": 0, "DLOCKUNTIL": None, "DUPDATED": now_utc()},
         "$inc": {"ISESSVER": 1}},
        return_document=ReturnDocument.AFTER,
    )


def logout_all(pDb, pUser: dict) -> None:
    pDb[sCOL_USERS].update_one({"IUSERID": pUser["IUSERID"]}, {"$inc": {"ISESSVER": 1}})
    write_audit(pDb, pUser["IUSERID"], "LOGOUT_ALL", "USER", pUser["IUSERID"])


def save_prefs(pDb, pUser: dict, pTheme: str, pLang: str) -> dict:
    return pDb[sCOL_USERS].find_one_and_update(
        {"IUSERID": pUser["IUSERID"]}, {"$set": {"VTHEME": pTheme, "VLANG": pLang}},
        return_document=ReturnDocument.AFTER,
    )
