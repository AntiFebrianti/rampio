# =========================
# TEMPAT GAMBAR BUKTI, bisa berbeda di tiap pemasangan:
#   S3         : IMAGE_STORE_URL terisi (Backblaze B2, AWS S3, Cloudflare R2)
#   CLOUDINARY : CLOUDINARY_URL terisi
#   MONGODB    : dua-duanya kosong, gambar ikut di database
# IMAGE_STORE memaksa salah satunya, misalnya selama gambar dipindah. Tiap gambar mencatat tempatnya sendiri (VCLOUDID),
# jadi gambar lama tetap terbuka setelah tempatnya diganti, selama kunci lamanya masih ada.
# Memindahkan gambar lama: python -m scripts.move_pictures
# =========================
import base64
import secrets
import urllib.parse

from core import cloud, s3
from core.errors import AppError
from core.settings import get_settings, place, sNAME

sS3 = "s3:"  # awalan VCLOUDID untuk gambar di S3


def store() -> s3.Store | None:
    return s3.parse(get_settings().IMAGE_STORE_URL)


def mode() -> str:
    if sAsked := get_settings().IMAGE_STORE:
        return sAsked
    return "S3" if store() else "CLOUDINARY" if cloud.is_on() else "MONGODB"


def is_on() -> bool:
    """True = gambar asli disimpan di luar database."""
    return mode() != "MONGODB"


def folders(pProject: dict, pLogName: str) -> list[str]:
    """Rampio / Online / ABC - Nama Project / SIT. Laptop dan online terpisah, dan dua project bernama sama tidak bercampur."""
    return [sNAME, place(), f"{pProject['VPROJCD']} - {pProject['VPROJNM']}", pLogName]


def upload(pName: str, pFolders: list[str], pData: bytes, pType: str) -> str:
    if mode() == "CLOUDINARY":
        return cloud.upload(pName, pFolders, pData)
    sKey = "/".join([*map(cloud.folder_name, pFolders), f"{cloud.folder_name(pName).replace(' ', '_')}_{secrets.token_hex(8)}.{pType.rpartition('/')[2]}"])
    s3.put(store(), sKey, pData)
    return sS3 + sKey


def download(pRef: str) -> bytes | None:
    return s3.get(store(), pRef.removeprefix(sS3)) if pRef.startswith(sS3) else cloud.download(pRef)


def delete(pRef: str) -> None:
    if pRef.startswith(sS3):
        s3.delete(store(), pRef.removeprefix(sS3))
    else:
        cloud.delete(pRef)


def drop_folder(pProject: dict) -> None:
    """Folder project yang sudah kosong di Cloudinary. S3 tidak mengenal folder. Gagal dibiarkan: folder kosong tidak mengganggu apa pun."""
    vAcc = cloud.account()
    if not vAcc:
        return
    sPath = urllib.parse.quote("/".join(map(cloud.folder_name, folders(pProject, "")[:3])), safe="/")
    sKey = base64.b64encode(f"{vAcc.sKey}:{vAcc.sSecret}".encode()).decode()
    try:
        cloud.http("DELETE", f"https://api.cloudinary.com/v1_1/{vAcc.sCloud}/folders/{sPath}", {"Authorization": f"Basic {sKey}"})
    except (AppError, ValueError):
        pass
