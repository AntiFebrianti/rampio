# =========================
# KEAMANAN: aturan password, hash, JWT sesi, cookie
# =========================
import re
from datetime import timedelta

import bcrypt
import jwt

from core.settings import get_settings
from core.timeutil import now_utc

sCOOKIE_SESSION = "DFM_SESSION"
nIDLE_MINUTES = 60         # tidak dipakai selama ini -> keluar sendiri. Harus sama dengan nIDLE di frontend (shared/idle.js)
nRENEW_AFTER_SECONDS = 60  # selama dipakai, sesi diperpanjang paling sering tiap menit

# =========================
# PASSWORD: 8-64 karakter, wajib huruf + angka + simbol @ _ - ! . $ # &
# =========================
sSYMBOLS = "@_-!.$#&"
_reALLOWED = re.compile(r"^[A-Za-z0-9@_\-!.$#&]+$")
_reREPEAT = re.compile(r"(.)\1{3,}")
aCOMMON = ("password", "qwerty", "admin123", "12345678", "rahasia", "defectmesh", "rampio", "sayang123", "bismillah")


def check_password_policy(pPassword: str, pUsername: str = "") -> list[str]:
    """Mengembalikan daftar kode pelanggaran (kosong = valid)."""
    aErrors = []
    if not 8 <= len(pPassword) <= 64:
        aErrors.append("PW_LENGTH")
    if not re.search(r"[A-Za-z]", pPassword) or not re.search(r"[0-9]", pPassword):
        aErrors.append("PW_LETTER_NUMBER")
    if not any(sChar in sSYMBOLS for sChar in pPassword):
        aErrors.append("PW_SYMBOL")
    if pPassword and not _reALLOWED.match(pPassword):
        aErrors.append("PW_CHARS")
    sLower = pPassword.lower()
    bHasName = len(pUsername) >= 3 and pUsername.lower() in sLower
    if _reREPEAT.search(pPassword) or bHasName or any(sWord in sLower for sWord in aCOMMON):
        aErrors.append("PW_WEAK")
    return aErrors


# =========================
# HASH
# =========================
def hash_secret(pPlain: str) -> str:
    return bcrypt.hashpw(pPlain.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_secret(pPlain: str, pHash: str | None) -> bool:
    if not pHash:
        return False
    try:
        return bcrypt.checkpw(pPlain.encode("utf-8"), pHash.encode("utf-8"))
    except ValueError:
        return False


# Dipakai saat username tidak ditemukan, agar lama respons sama dengan password salah
sDUMMY_HASH = "$2b$12$/Ef072diipn1fXwIxiivTOgDT2JKAEX2ploWfyoge1srlJNcpdq.a"


# =========================
# JWT SESI
# "ver" = ISESSVER akun. Angka itu dinaikkan saat password diganti atau akses dicabut,
# sehingga semua sesi lama langsung tidak berlaku.
# =========================
def create_session_token(pUser: dict) -> str:
    dNow = now_utc()
    return jwt.encode({
        "sub": str(pUser["IUSERID"]),
        "ver": pUser["ISESSVER"],
        "iat": int(dNow.timestamp()),
        "exp": int((dNow + timedelta(minutes=nIDLE_MINUTES)).timestamp()),
    }, get_settings().JWT_SECRET_KEY, algorithm="HS256")


def decode_session_token(pToken: str) -> dict | None:
    try:
        vPayload = jwt.decode(pToken, get_settings().JWT_SECRET_KEY, algorithms=["HS256"],
                              options={"require": ["exp", "iat", "sub", "ver"]})
    except jwt.InvalidTokenError:
        return None
    # Umurnya ikut dihitung dari iat, supaya sesi lama yang dibuat dengan batas lebih panjang juga mengikuti batas ini
    return vPayload if now_utc().timestamp() - vPayload["iat"] < nIDLE_MINUTES * 60 else None


# =========================
# COOKIE (httpOnly: tidak bisa dibaca JavaScript)
# =========================
def session_cookie() -> dict:
    return {
        "key": sCOOKIE_SESSION,
        "httponly": True,
        "secure": get_settings().APP_ENV == "production",
        "samesite": "lax",  # link dari email / chat tetap dikenali sebagai sudah masuk
        "path": "/",
        "max_age": nIDLE_MINUTES * 60,
    }
