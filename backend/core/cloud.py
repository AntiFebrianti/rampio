# =========================
# CLOUDINARY untuk gambar bukti. Diunggah sebagai "authenticated": link biasa ditolak, hanya link bertanda tangan yang bisa membukanya.
# Tanda tangan dibuat di server ini, dan gambarnya selalu diteruskan lewat website, jadi link aslinya tidak pernah sampai ke user.
# =========================
import base64
import hashlib
import json
import logging
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

from core.errors import AppError
from core.settings import get_settings, sNAME

vLog = logging.getLogger("mydfmesh")
_reURL = re.compile(r"^cloudinary://(\d+):([\w-]+)@([\w-]+)$")


class Account(NamedTuple):
    sKey: str
    sSecret: str
    sCloud: str


def account(pUrl: str | None = None) -> Account | None:
    m = _reURL.match((pUrl if pUrl is not None else get_settings().CLOUDINARY_URL).strip())
    return Account(*m.groups()) if m else None


def is_on() -> bool:
    return account() is not None


def http(pMethod: str, pUrl: str, pHeaders: dict, pBody: bytes | None = None) -> tuple[int, bytes]:
    """Satu-satunya pintu keluar ke internet, jadi mudah diganti di tes. (0, b'') = tidak tersambung."""
    vRequest = urllib.request.Request(pUrl, data=pBody, headers=pHeaders, method=pMethod)
    try:
        with urllib.request.urlopen(vRequest, timeout=25) as vResponse:
            return vResponse.status, vResponse.read()
    except urllib.error.HTTPError as vError:
        return vError.code, vError.read()
    except OSError:
        return 0, b""


def sign(pParams: dict, pSecret: str) -> str:
    sText = "&".join(f"{s}={v}" for s, v in sorted(pParams.items()) if v not in ("", None))
    return hashlib.sha1((sText + pSecret).encode()).hexdigest()


def _call(pAction: str, pParams: dict, pFile: bytes | None = None) -> dict:
    vAcc = account()
    if not vAcc:
        raise AppError(503, "CLOUD_KEY")
    vParams = {**pParams, "timestamp": int(time.time())}
    vForm = {**vParams, "api_key": vAcc.sKey, "signature": sign(vParams, vAcc.sSecret)}
    sMark = secrets.token_hex(16)
    aBody = b"".join(f'--{sMark}\r\nContent-Disposition: form-data; name="{s}"\r\n\r\n{v}\r\n'.encode() for s, v in vForm.items())
    if pFile is not None:
        aBody += f'--{sMark}\r\nContent-Disposition: form-data; name="file"; filename="image"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + pFile + b"\r\n"
    nStatus, aReply = http("POST", f"https://api.cloudinary.com/v1_1/{vAcc.sCloud}/image/{pAction}",
                           {"Content-Type": f"multipart/form-data; boundary={sMark}"}, aBody + f"--{sMark}--\r\n".encode())
    if nStatus == 200:
        return json.loads(aReply)
    vLog.error(f"Cloudinary | {pAction} | {nStatus} | {aReply[:200].decode('utf-8', 'replace')}")
    raise AppError(503, "CLOUD_KEY" if nStatus in (401, 403) else "CLOUD_DOWN")


def folder_name(pName: str) -> str:
    """Tanda yang punya arti khusus di alamat atau tanda tangan Cloudinary diganti spasi."""
    return " ".join(re.sub(r"[/\\?&#%<>+|:*\"]", " ", pName).split()) or "-"


def upload(pName: str, pFolders: list[str], pData: bytes) -> str:
    """Hasil: 'public_id.format', disimpan di database untuk membukanya lagi. Ujungnya acak supaya tidak bentrok antara laptop dan online."""
    vReply = _call("upload", {
        "type": "authenticated", "public_id": f"{pName.replace(' ', '_')}_{secrets.token_hex(4)}", "display_name": pName,
        "asset_folder": "/".join(map(folder_name, pFolders))}, pData)
    return f"{vReply['public_id']}.{vReply['format']}"


def signed_url(pRef: str) -> str:
    vAcc = account()
    sSign = base64.urlsafe_b64encode(hashlib.sha1((pRef + vAcc.sSecret).encode()).digest()).decode()[:8]
    return f"https://res.cloudinary.com/{vAcc.sCloud}/image/authenticated/s--{sSign}--/v1/{urllib.parse.quote(pRef)}"


def download(pRef: str) -> bytes | None:
    if not is_on():
        raise AppError(503, "CLOUD_KEY")
    nStatus, aBody = http("GET", signed_url(pRef), {"User-Agent": sNAME})
    if nStatus == 200:
        return aBody
    if nStatus == 404:
        return None
    vLog.error(f"Cloudinary | download | {nStatus}")
    raise AppError(503, "CLOUD_KEY" if nStatus in (401, 403) else "CLOUD_DOWN")


def delete(pRef: str) -> None:
    _call("destroy", {"type": "authenticated", "public_id": pRef.rsplit(".", 1)[0], "invalidate": "true"})
