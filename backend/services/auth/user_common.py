# =========================
# FUNGSI BERSAMA AKUN: validasi isian, pencarian, cek password dengan batas percobaan
# =========================
import re
from datetime import timedelta

from pymongo import ReturnDocument

from core.audit import write_audit
from core.database import sCOL_USERS
from core.errors import AppError
from core.security import check_password_policy, verify_secret
from core.timeutil import now_utc

nMAX_FAIL = 5
nLOCK_MINUTES = 15
nRENAMES = 3  # berapa kali user boleh mengganti username-nya sendiri, selamanya
_reUSERNAME = re.compile(r"^[a-z0-9_.]{3,30}$")
_reEMAIL = re.compile(r"^[^@\s<>\"']+@[^@\s<>\"']+\.[A-Za-z]{2,}$")


def public_user(pUser: dict) -> dict:
    return {
        "UserId": pUser["IUSERID"],
        "Username": pUser["VUSERNAME"],
        "DisplayName": pUser["VDISPNAME"],
        "Alias": pUser.get("VALIAS") or "",
        "Email": pUser["VEMAIL"],
        "Role": pUser["VROLE"],
        "Theme": pUser.get("VTHEME") or "LIGHT",
        "Lang": pUser.get("VLANG") or "EN",
        "RenamesLeft": max(0, nRENAMES - pUser.get("INAMECNT", 0)),
    }


# =========================
# VALIDASI ISIAN
# =========================
def clean_email(pEmail: str) -> str:
    sEmail = pEmail.strip().lower()
    if len(sEmail) > 150 or not _reEMAIL.match(sEmail):
        raise AppError(422, "EMAIL_INVALID")
    return sEmail


def clean_username(pUsername: str) -> str:
    sUsername = pUsername.strip().lower()
    if not _reUSERNAME.match(sUsername):
        raise AppError(422, "USERNAME_INVALID")
    return sUsername


def clean_name(pName: str) -> str:
    sName = " ".join(pName.split())
    if not 1 <= len(sName) <= 50:
        raise AppError(422, "NAME_INVALID")
    return sName


def require_strong_password(pPassword: str, pUsername: str) -> None:
    aErrors = check_password_policy(pPassword, pUsername)
    if aErrors:
        raise AppError(422, aErrors[0], {"Errors": aErrors})


# =========================
# PENCARIAN
# =========================
def find_by_identity(pDb, pIdentity: str) -> dict | None:
    sKey = pIdentity.strip().lower()
    return pDb[sCOL_USERS].find_one({"$or": [{"VUSERNAME": sKey}, {"VEMAIL": sKey}]}) if sKey else None


def username_taken(pDb, pUsername: str, pExceptId: int = 0) -> bool:
    """Username lama milik orang lain juga dianggap terpakai, supaya tidak bisa diambil untuk menyamar."""
    return bool(pDb[sCOL_USERS].find_one({"$or": [{"VUSERNAME": pUsername}, {"AOLDNAMES": pUsername}], "IUSERID": {"$ne": pExceptId}}, {"_id": 1}))


# =========================
# CEK PASSWORD: 5 kali salah -> terkunci 15 menit
# =========================
def confirm_password(pDb, pUser: dict, pPassword: str, pErrorCode: str = "PW_WRONG", pHttp: int = 400) -> None:
    dNow = now_utc()
    vFilter = {"IUSERID": pUser["IUSERID"]}
    # Kunci yang sudah lewat waktunya dibuka dulu
    pDb[sCOL_USERS].update_one({**vFilter, "DLOCKUNTIL": {"$lte": dNow}}, {"$set": {"DLOCKUNTIL": None, "IFAILCNT": 0}})
    # Jatah percobaan dipotong SEBELUM password dicek (aman dari request bersamaan)
    vNow = pDb[sCOL_USERS].find_one_and_update(
        {**vFilter, "DLOCKUNTIL": None, "IFAILCNT": {"$lt": nMAX_FAIL}}, {"$inc": {"IFAILCNT": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if not vNow:
        _raise_locked(pDb, vFilter)
    if verify_secret(pPassword, vNow["VPASSHASH"]):
        pDb[sCOL_USERS].update_one(vFilter, {"$set": {"IFAILCNT": 0, "DLOCKUNTIL": None}})
        return
    if vNow["IFAILCNT"] >= nMAX_FAIL:
        pDb[sCOL_USERS].update_one(vFilter, {"$set": {"DLOCKUNTIL": dNow + timedelta(minutes=nLOCK_MINUTES)}})
        write_audit(pDb, pUser["IUSERID"], "PASSWORD_LOCKED", "USER", pUser["IUSERID"])
        _raise_locked(pDb, vFilter)
    raise AppError(pHttp, pErrorCode)


def _raise_locked(pDb, pFilter: dict) -> None:
    dUntil = (pDb[sCOL_USERS].find_one(pFilter) or {}).get("DLOCKUNTIL")
    nSeconds = int((dUntil - now_utc()).total_seconds()) if dUntil else 60
    raise AppError(423, "LOGIN_LOCKED", {"RetryAfter": max(nSeconds, 1)}, n=max(1, -(-nSeconds // 60)))
