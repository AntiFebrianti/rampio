# =========================
# GANTI USERNAME. User sendiri: maksimal 3 kali selamanya, dengan password. Admin: tanpa batas dan tidak mengurangi jatah user.
# Login, sesi, akses, dan History memakai nomor akun atau nama tampilan, jadi tidak terpengaruh.
# =========================
import json

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.database import sCOL_AUDITS, sCOL_USERS
from core.errors import AppError
from core.security import check_password_policy
from core.timeutil import now_utc
from services.auth.user_common import clean_username, confirm_password, nRENAMES, username_taken

sACTION = "USERNAME_CHANGED"


def _change(pDb, pUser: dict, pNew: str, pWhere: dict, pInc: int) -> dict | None:
    if pNew == pUser["VUSERNAME"]:
        raise AppError(422, "USERNAME_SAME")
    if username_taken(pDb, pNew, pUser["IUSERID"]):
        raise AppError(409, "USERNAME_TAKEN")
    try:
        # Username yang sekarang ikut dicocokkan, jadi dua permintaan bersamaan tidak memotong jatah dua kali
        return pDb[sCOL_USERS].find_one_and_update(
            {"IUSERID": pUser["IUSERID"], "VUSERNAME": pUser["VUSERNAME"], **pWhere},
            {"$set": {"VUSERNAME": pNew, "DUPDATED": now_utc()}, "$inc": {"INAMECNT": pInc}, "$addToSet": {"AOLDNAMES": pUser["VUSERNAME"]}},
            return_document=ReturnDocument.AFTER)
    except DuplicateKeyError as vError:
        raise AppError(409, "USERNAME_TAKEN") from vError


def change_own(pDb, pUser: dict, pUsername: str, pPassword: str) -> dict:
    if pUser.get("INAMECNT", 0) >= nRENAMES:
        raise AppError(409, "USERNAME_LIMIT", n=nRENAMES)
    sNew = clean_username(pUsername)
    confirm_password(pDb, pUser, pPassword)
    if "PW_WEAK" in check_password_policy(pPassword, sNew):
        raise AppError(422, "USERNAME_IN_PW")
    vUser = _change(pDb, pUser, sNew, {"$or": [{"INAMECNT": {"$lt": nRENAMES}}, {"INAMECNT": {"$exists": False}}]}, 1)
    if not vUser:
        raise AppError(409, "USERNAME_BUSY")
    write_audit(pDb, pUser["IUSERID"], sACTION, "USER", pUser["IUSERID"], {"Old": pUser["VUSERNAME"], "New": sNew, "Count": vUser["INAMECNT"]})
    return vUser


def change_by_admin(pDb, pAdmin: dict, pUserId: int, pUsername: str) -> None:
    vUser = pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "BACTIVE": "Y"})
    if not vUser:
        raise AppError(404, "USER_MISSING")
    sNew = clean_username(pUsername)
    if not _change(pDb, vUser, sNew, {}, 0):
        raise AppError(409, "USERNAME_BUSY")
    write_audit(pDb, pAdmin["IUSERID"], sACTION, "USER", pUserId, {"Old": vUser["VUSERNAME"], "New": sNew})


def history(pDb, pUserId: int) -> dict:
    vUser = pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "BACTIVE": "Y"})
    if not vUser:
        raise AppError(404, "USER_MISSING")
    aRows = list(pDb[sCOL_AUDITS].find({"VACTION": sACTION, "IENTITYID": pUserId}).sort("IAUDITID", -1).limit(100))
    vNames = {v["IUSERID"]: v["VDISPNAME"] for v in pDb[sCOL_USERS].find({"IUSERID": {"$in": [v["IACTORID"] for v in aRows]}}, {"IUSERID": 1, "VDISPNAME": 1})}
    return {"Left": max(0, nRENAMES - vUser.get("INAMECNT", 0)), "Max": nRENAMES,
            "Rows": [{"Time": v["DLOGDT"], "By": vNames.get(v["IACTORID"], ""), "Count": 0, **json.loads(v["VDETAIL"])} for v in aRows]}
