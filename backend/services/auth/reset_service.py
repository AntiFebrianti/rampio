# =========================
# LUPA PASSWORD: Admin membuat link, user menentukan password barunya sendiri, jadi Admin tidak pernah tahu password-nya.
# Kuncinya dihitung dari password yang sekarang. Begitu password berganti, semua link lamanya mati (sekali pakai).
# =========================
import base64
import hashlib
import hmac
import re
from datetime import timedelta

from core.audit import write_audit
from core.database import sCOL_USERS
from core.errors import AppError
from core.settings import get_settings
from core.timeutil import now_utc
from services.auth.auth_service import set_password
from services.auth.user_common import require_strong_password

nHOURS = 24
_reKEY = re.compile(r"^(\d{1,9})-(\d{10})-([\w-]{24})$")


def _sign(pUser: dict, pUntil: int) -> str:
    sText = f"reset:{pUser['IUSERID']}:{pUntil}:{pUser['VPASSHASH']}"
    return base64.urlsafe_b64encode(hmac.new(get_settings().JWT_SECRET_KEY.encode(), sText.encode(), hashlib.sha256).digest()[:18]).decode()


def make_key(pDb, pAdmin: dict, pUserId: int) -> dict:
    vUser = pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "BACTIVE": "Y"})
    if not vUser:
        raise AppError(404, "USER_MISSING")
    if vUser["VSTATUS"] != "ACTIVE" or pUserId == pAdmin["IUSERID"]:
        raise AppError(409, "RESET_NOT_ACTIVE")
    nUntil = int((now_utc() + timedelta(hours=nHOURS)).timestamp())
    write_audit(pDb, pAdmin["IUSERID"], "RESET_LINK", "USER", pUserId)
    return {"Key": f"{pUserId}-{nUntil}-{_sign(vUser, nUntil)}", "Hours": nHOURS}


def find_user(pDb, pKey: str) -> dict:
    m = _reKEY.match(pKey)
    vUser = m and int(m[2]) > now_utc().timestamp() and pDb[sCOL_USERS].find_one({"IUSERID": int(m[1]), "VSTATUS": "ACTIVE", "BACTIVE": "Y"})
    if not vUser or not hmac.compare_digest(_sign(vUser, int(m[2])).encode(), m[3].encode()):
        raise AppError(400, "RESET_INVALID")
    return vUser


def reset(pDb, pKey: str, pPassword: str) -> None:
    vUser = find_user(pDb, pKey)
    require_strong_password(pPassword, vUser["VUSERNAME"])
    set_password(pDb, vUser["IUSERID"], pPassword)
    write_audit(pDb, vUser["IUSERID"], "PASSWORD_RESET", "USER", vUser["IUSERID"])
