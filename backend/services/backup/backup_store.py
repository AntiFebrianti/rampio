# =========================
# FILE BACKUP di tempat penyimpanan (BACKUP_STORE_URL). Isinya dipadatkan lalu dikunci dengan BACKUP_KEY (AES-256),
# jadi yang memegang bucket-nya pun tidak bisa membacanya.
#   Rampio-backup/<Online|Laptop>/<nomor project>/<waktu>-<jenis>-<user>-<data>-<log>-<fase>-<acak>.bak
#   Nomor 0 = akun dan pengaturan aplikasi, hanya untuk membangun ulang database yang hilang (scripts/rebuild.py).
# Daftarnya dibaca dari nama filenya, bukan dari database, jadi tetap ada walaupun database hilang.
# =========================
import base64
import gzip
import re
import secrets
import zlib
from datetime import datetime, timezone

from bson import json_util
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core import s3
from core.errors import AppError
from core.settings import get_settings, place, sNAME
from core.timeutil import now_utc

vKINDS = {"A": "AUTO", "M": "MANUAL", "R": "BEFORE"}
nSYSTEM = 0
_reNAME = re.compile(r"^(\d{8}T\d{6}Z)-([AMR])-(\d+)-(\d+)-(\d+)-(\d+)-[0-9a-f]{8}$")
_aLOCK = b"rampio-backup-1"
_vJSON = json_util.JSONOptions(json_mode=json_util.JSONMode.CANONICAL, tz_aware=True, tzinfo=timezone.utc)


def store() -> s3.Store | None:
    return s3.parse(get_settings().BACKUP_STORE_URL)


def is_on() -> bool:
    return bool(store() and get_settings().BACKUP_KEY)


def check_on() -> None:
    if not is_on():
        raise AppError(503, "BACKUP_OFF")


def host() -> str:
    """Nama tempatnya untuk ditampilkan. Tidak pernah memuat kunci."""
    sHost = store().sHost if store() else ""
    vNames = {"backblazeb2.com": "Backblaze B2", "amazonaws.com": "AWS S3", "cloudflarestorage.com": "Cloudflare R2"}
    return next((v for s, v in vNames.items() if sHost.endswith(s)), sHost)


def _folder(pDbName: str, pProjectId: int | str = "") -> str:
    return f"{sNAME}-backup/{place(pDbName)}/" + (f"{pProjectId}/" if pProjectId != "" else "")


def _lock() -> AESGCM:
    return AESGCM(base64.b64decode(get_settings().BACKUP_KEY))


def seal(pData: dict) -> bytes:
    aIv = secrets.token_bytes(12)
    return aIv + _lock().encrypt(aIv, gzip.compress(json_util.dumps(pData, json_options=_vJSON).encode(), 6), _aLOCK)


def unseal(pData: bytes) -> dict:
    try:
        vAll = json_util.loads(gzip.decompress(_lock().decrypt(pData[:12], pData[12:], _aLOCK)), json_options=_vJSON)
    except (InvalidTag, OSError, EOFError, ValueError, zlib.error) as vError:
        raise AppError(422, "BACKUP_BROKEN") from vError
    if vAll.get("Format") != 1:
        raise AppError(422, "BACKUP_BROKEN")
    return vAll


def _item(pName: str, pSize: int) -> dict | None:
    m = _reNAME.match(pName)
    if not m:
        return None
    return {"Name": pName, "At": datetime.strptime(m[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc), "Kind": vKINDS[m[2]], "UserId": int(m[3]),
            "Rows": int(m[4]), "Logs": int(m[5]), "Phases": int(m[6]), "Size": pSize}


def save(pDbName: str, pProjectId: int, pKind: str, pUserId: int, pCounts: tuple[int, int, int], pData: dict) -> dict:
    check_on()
    aData = seal(pData)
    sName = f"{now_utc():%Y%m%dT%H%M%SZ}-{pKind}-{max(0, pUserId)}-{'-'.join(map(str, pCounts))}-{secrets.token_hex(4)}"
    s3.put(store(), f"{_folder(pDbName, pProjectId)}{sName}.bak", aData)
    unseal(_read(pDbName, pProjectId, sName))  # dibaca kembali: yang tidak bisa dibuka dianggap gagal sekarang, bukan saat dibutuhkan
    return _item(sName, len(aData))


def _read(pDbName: str, pProjectId: int, pName: str) -> bytes:
    aData = s3.get(store(), f"{_folder(pDbName, pProjectId)}{pName}.bak") if _reNAME.match(pName) else None
    if aData is None:
        raise AppError(404, "BACKUP_MISSING")
    return aData


def load(pDbName: str, pProjectId: int, pName: str) -> dict:
    """Nomor project dan database di dalamnya dicocokkan, jadi file yang tertukar tidak bisa dipulihkan ke tempat lain."""
    check_on()
    vAll = unseal(_read(pDbName, pProjectId, pName))
    if vAll["ProjectId"] != pProjectId or vAll["Database"] != pDbName:
        raise AppError(422, "BACKUP_BROKEN")
    return vAll


def _sorted(pItems: list) -> list[dict]:
    return sorted((v for v in pItems if v), key=lambda v: v["Name"], reverse=True)


def list_project(pDbName: str, pProjectId: int) -> list[dict]:
    """Terbaru di atas."""
    sFolder = _folder(pDbName, pProjectId)
    return _sorted([_item(s.removeprefix(sFolder).removesuffix(".bak"), n) for s, n in s3.list_keys(store(), sFolder).items()])


def list_all(pDbName: str) -> dict[int, list[dict]]:
    sFolder, vOut = _folder(pDbName), {}
    for sKey, nSize in s3.list_keys(store(), sFolder).items():
        sProject, _, sFile = sKey.removeprefix(sFolder).partition("/")
        if sProject.isdigit():
            vOut.setdefault(int(sProject), []).append(_item(sFile.removesuffix(".bak"), nSize))
    return {i: _sorted(a) for i, a in vOut.items()}


def drop(pDbName: str, pProjectId: int, pName: str) -> None:
    s3.delete(store(), f"{_folder(pDbName, pProjectId)}{pName}.bak")


def drop_project(pDbName: str, pProjectId: int) -> None:
    """Project dihapus permanen: semua backup-nya ikut terhapus."""
    if is_on():
        s3.delete_all(store(), _folder(pDbName, pProjectId))
