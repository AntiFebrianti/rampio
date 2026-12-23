# =========================
# MENYAMBUNGKAN CLOUDINARY untuk gambar bukti (sekali saja). Dari folder backend:  python -m scripts.connect_cloud
# Kuncinya: console.cloudinary.com -> Settings -> API Keys -> baris "API environment variable" (CLOUDINARY_URL=cloudinary://...)
# =========================
import re
import sys
from pathlib import Path

from core import cloud
from core.database import get_db, sCOL_FILES
from core.errors import AppError
from core.settings import get_settings, pick_database, sNAME
from services.file.file_service import move_to_cloud

vENV = Path(__file__).resolve().parent.parent / ".env"
# Gambar PNG 1x1 untuk percobaan
aDOT = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000"
                     "1ff56c7f00d0000000049454e44ae426082")


def ask_url() -> str:
    print("Tempel baris CLOUDINARY_URL dari halaman API Keys, lalu Enter.")
    sText = input("> ").strip().strip('"').removeprefix("CLOUDINARY_URL=").strip().strip('"')
    if cloud.account(sText):
        return sText
    print("\nBentuknya belum benar. Contoh: cloudinary://123456789012345:AbC-dEf_123@namacloud")
    if "<" in sText or "*" in sText:
        print("API secret-nya masih tersembunyi. Tampilkan dulu (ikon mata), lalu salin lagi.")
    return ""


def try_account() -> bool:
    """Unggah, buka, dan hapus satu gambar kecil, sekaligus memastikan link tanpa tanda tangan ditolak."""
    try:
        sRef = cloud.upload("Tes sambungan", [sNAME, "Tes"], aDOT)
        bOpen = cloud.download(sRef) is not None
        sPlain = re.sub(r"/s--.+?--", "", cloud.signed_url(sRef))
        bPrivate = cloud.http("GET", sPlain, {"User-Agent": sNAME})[0] != 200
        cloud.delete(sRef)
    except AppError as vError:
        print("Kuncinya ditolak Cloudinary. Salin ulang dari halaman API Keys." if vError.sCode == "CLOUD_KEY" else "Cloudinary tidak bisa dihubungi. Periksa internet.")
        return False
    print(f"  Unggah dan buka gambar       : {'OK' if bOpen else 'GAGAL'}")
    print(f"  Link tanpa izin ditolak      : {'OK' if bPrivate else 'GAGAL'}")
    return bOpen and bPrivate


def write_env(pUrl: str) -> None:
    sText = vENV.read_text(encoding="utf-8")
    sLine = f"CLOUDINARY_URL={pUrl}"
    if re.search(r"(?m)^CLOUDINARY_URL=.*$", sText):
        sText = re.sub(r"(?m)^CLOUDINARY_URL=.*$", lambda _: sLine, sText)
    else:
        sText = f"{sText.rstrip()}\n{sLine}\n"
    vENV.write_text(sText, encoding="utf-8")


def main() -> int:
    pick_database()
    sUrl = ask_url()
    if not sUrl:
        return 1
    get_settings().CLOUDINARY_URL = sUrl
    print("\nMencoba sambungan...")
    if not try_account():
        print("Belum disimpan. Tidak ada yang diubah.")
        return 1
    write_env(sUrl)
    print("Tersambung. Kuncinya disimpan di backend/.env.\n")
    vDb = get_db()
    nOld = vDb[sCOL_FILES].count_documents({"VCLOUDID": {"$in": [None, ""]}})
    if nOld and input(f"Pindahkan {nOld} gambar lama dari database ke Cloudinary? (y/n): ").strip().lower() in ("y", "ya"):
        nMoved, nFailed = move_to_cloud(vDb)
        print(f"{nMoved} dipindah." + (f" {nFailed} gagal dan tetap di database. Jalankan lagi untuk mencoba ulang." if nFailed else ""))
    print("\nSelesai. Jalankan ulang backend.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
