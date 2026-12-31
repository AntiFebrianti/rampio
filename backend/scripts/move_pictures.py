# =========================
# MEMINDAHKAN GAMBAR BUKTI ke tempat yang sedang dipakai (core/images.py): dari akun Cloudinary lama, S3, atau MongoDB.
# Dari folder backend:  .venv\Scripts\python -m scripts.move_pictures
# Gambar di tempat lama TIDAK dihapus, jadi aman diulang. Laptop dan online dikerjakan bersama, karena project yang disalin memakai gambar yang sama.
# =========================
import sys
from getpass import getpass

from pymongo.errors import PyMongoError

from core import cloud, images
from core.database import get_client, sCOL_FILES, sCOL_LOGS, sCOL_PROJECTS
from core.errors import AppError
from core.settings import aALLOWED_DB, get_settings, pick_database
from services.file.file_service import move_to_cloud
from services.file.image_type import image_type


def _read_old(pRef: str, pOldUrl: str) -> bytes | None:
    """Kunci akun lama hanya dipakai selama membaca."""
    vCfg = get_settings()
    sNow = vCfg.CLOUDINARY_URL
    try:
        vCfg.CLOUDINARY_URL = pOldUrl or sNow
        return images.download(pRef)
    finally:
        vCfg.CLOUDINARY_URL = sNow


def _here(pRef: str, pOldUrl: str) -> bool:
    """Sudah di tempat yang sekarang?"""
    bS3 = pRef.startswith(images.sS3)
    if images.mode() == "S3" or bS3:
        return bS3 and images.mode() == "S3"
    return not pOldUrl or cloud.download(pRef) is not None


def move_all(pDbs: list, pOldUrl: str = "") -> tuple[int, int, int]:
    """Hasil: (dipindah, sudah di tempatnya, gagal)."""
    nMoved = nHere = nFailed = 0
    aRefs = {v["VCLOUDID"]: (d, v) for d in pDbs for v in d[sCOL_FILES].find({"VCLOUDID": {"$nin": [None, ""]}})}
    for sRef, (vDb, v) in aRefs.items():
        try:
            if _here(sRef, pOldUrl):
                nHere += 1
                continue
            aData = _read_old(sRef, pOldUrl)
            vProject = vDb[sCOL_PROJECTS].find_one({"IPROJID": v["IPROJID"]})
            if not aData or not vProject:
                raise AppError(404, "FILE_MISSING")
            vLog = vDb[sCOL_LOGS].find_one({"IPROJID": v["IPROJID"], "VLOGCD": v["VKIND"]}) or {}
            sNew = images.upload(f"{vProject['VPROJCD']}-{v['VKIND']} {v['IFILEID']}", images.folders(vProject, vLog.get("VLOGNM", v["VKIND"])), aData, image_type(aData) or "image/webp")
        except AppError as vError:
            nFailed += 1
            print(f"  gagal: gambar {v['IFILEID']} ({vError.sCode})")
            continue
        for d in pDbs:
            d[sCOL_FILES].update_many({"VCLOUDID": sRef}, {"$set": {"VCLOUDID": sNew}})
        nMoved += 1
    return nMoved, nHere, nFailed


def main() -> int:
    pick_database()
    if not images.is_on():
        print("Tempat gambar belum diatur. Jalankan scripts.connect_cloud atau scripts.connect_storage dulu.")
        return 1
    aDbs = [get_client()[s] for s in aALLOWED_DB]
    print(f"Tempat gambar sekarang: {images.mode()}")
    print("Kalau gambar lama ada di akun Cloudinary LAIN, tempel CLOUDINARY_URL akun lama itu (klik kanan, tidak tampil). Kalau tidak, langsung Enter.")
    sOld = "".join(s for s in getpass("> ") if s.isprintable()).strip().removeprefix("CLOUDINARY_URL=").strip()
    if sOld and not cloud.account(sOld):
        print("Bentuk kuncinya belum benar. Tidak ada yang diubah.")
        return 1
    try:
        nDb = sum(move_to_cloud(d)[0] for d in aDbs)
        nMoved, nHere, nFailed = move_all(aDbs, sOld)
    except PyMongoError as vError:
        print(f"GAGAL: {vError}\nJalankan lagi untuk melanjutkan.")
        return 1
    print(f"\nSelesai. {nMoved + nDb} dipindah, {nHere} sudah di tempatnya, {nFailed} gagal.")
    print("Gambar di tempat lama tidak dihapus. Periksa dulu gambar di laptop dan online sebelum menutup akun lama.")
    return 1 if nFailed else 0


if __name__ == "__main__":
    sys.exit(main())
