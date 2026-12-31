# =========================
# MENYAMBUNGKAN BACKBLAZE B2 (atau AWS S3, Cloudflare R2) untuk backup otomatis atau gambar bukti.
# Dari folder backend:  .venv\Scripts\python -m scripts.connect_storage
# Kuncinya diketik di layar ini saja: tidak tampil, tidak dikirim ke mana pun selain ke tempat penyimpanannya, dan disimpan di backend/.env.
# =========================
import base64
import secrets
import sys
from getpass import getpass

from core import s3
from core.errors import AppError
from core.settings import get_settings, pick_database, sNAME
from scripts import env_file

vUSES = {"1": ("BACKUP_STORE_URL", "backup otomatis"), "2": ("IMAGE_STORE_URL", "gambar bukti")}


def _secret(pText: str) -> str:
    """Ctrl+V di jendela CMD lama bisa masuk sebagai satu tanda aneh, bukan isi tempelannya."""
    sValue = "".join(s for s in getpass(pText) if s.isprintable()).strip()
    print(f"  diterima: {len(sValue)} huruf")
    return sValue


def ask() -> s3.Store | None:
    print("\nSalin dari halaman bucket dan Application Keys. Tanpa https://")
    sHost = input("Endpoint (contoh s3.us-east-005.backblazeb2.com): ").strip().removeprefix("https://").strip("/")
    sBucket = input("Nama bucket: ").strip()
    sKey = input("keyID: ").strip()
    print("applicationKey sengaja TIDAK tampil. Tempel dengan klik kanan, lalu Enter.")
    return s3.parse(f"s3://{sKey}:{_secret('applicationKey: ')}@{sHost}/{sBucket}")


def try_store(pStore: s3.Store) -> bool:
    """Menulis, membaca, melihat daftar, dan menghapus satu file kecil."""
    sKey, aText = f"{sNAME}-test/{secrets.token_hex(8)}.txt", secrets.token_bytes(32)
    try:
        s3.put(pStore, sKey, aText)
        vTests = {"Tulis dan baca file": s3.get(pStore, sKey) == aText, "Melihat daftar file": sKey in s3.list_keys(pStore, f"{sNAME}-test/")}
        s3.delete(pStore, sKey)
        vTests["Hapus file"] = s3.get(pStore, sKey) is None
    except AppError as vError:
        print("Kuncinya ditolak. Periksa keyID, applicationKey, dan hak aksesnya (Read and Write untuk bucket ini)."
              if vError.sCode == "STORE_KEY" else "Tempatnya tidak bisa dihubungi. Periksa endpoint, nama bucket, dan internet.")
        return False
    for sName, bOk in vTests.items():
        print(f"  {sName:<22}: {'OK' if bOk else 'GAGAL'}")
    return all(vTests.values())


def main() -> int:
    pick_database()
    print("Untuk apa?\n  1. Backup otomatis\n  2. Gambar bukti (menggantikan Cloudinary untuk gambar baru)")
    sLine, sUse = vUSES.get(input("Pilih (1/2): ").strip(), ("", ""))
    if not sLine:
        print("Pilih 1 atau 2. Tidak ada yang diubah.")
        return 1
    vStore = ask()
    if not vStore:
        print("\nAda yang kosong atau bentuknya belum benar. Tidak ada yang diubah.")
        return 1
    print("\nMencoba sambungan...")
    if not try_store(vStore):
        print("Belum disimpan. Tidak ada yang diubah.")
        return 1
    aLines = [sLine]
    bVercel = env_file.set_both(sLine, f"s3://{vStore.sKey}:{vStore.sSecret}@{vStore.sHost}/{vStore.sBucket}")
    if sLine == "BACKUP_STORE_URL":
        # Kunci yang sudah ada tidak pernah diganti: backup lama hanya bisa dibuka dengan kunci lamanya
        sKey = get_settings().BACKUP_KEY or base64.b64encode(secrets.token_bytes(32)).decode()
        env_file.set_both("BACKUP_KEY", sKey)
        aLines.append("BACKUP_KEY")
    print(f"\nTersambung untuk {sUse}. Disimpan di backend/.env{' dan backend/.env.vercel' if bVercel else ''}.")
    print(f"\nSupaya berlaku juga di website: buka backend/{'.env.vercel' if bVercel else '.env'} dengan Notepad, lalu tambahkan {' dan '.join(aLines)}")
    print("di Vercel > rampio-api > Settings > Environment Variables, dan Redeploy. Jangan kirim isinya ke siapa pun.")
    if "BACKUP_KEY" in aLines:
        print("\nPENTING: simpan BACKUP_KEY di pengelola password. Tanpa kunci itu, semua backup tidak bisa dibuka lagi.")
    print("\nTerakhir, jalankan ulang backend di laptop.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
