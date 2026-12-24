# =========================
# MEMBUAT ADMIN PERTAMA, atau mengganti password akun yang lupa.
# Dari folder backend:  python -m scripts.create_admin           (tambahkan --online untuk database asli)
#                       python -m scripts.create_admin --reset
# =========================
import sys
from getpass import getpass

from core.audit import write_audit
from core.database import get_db
from core.errors import AppError
from core.i18n import tr
from core.settings import get_settings, pick_database
from services.auth.auth_service import create_user, set_password
from services.auth.user_common import find_by_identity, require_strong_password


def _new_password() -> str:
    print("Password: 8-64 karakter, berisi huruf, angka, dan simbol @ _ - ! . $ # &  (tidak terlihat saat diketik)")
    sFirst = getpass("Password baru      : ")
    if sFirst != getpass("Ulangi password    : "):
        raise SystemExit("GAGAL: kedua password berbeda.")
    return sFirst


def main() -> int:
    bReset = "--reset" in sys.argv
    pick_database()
    vDb = get_db()
    print(f"Database tujuan: {get_settings().MONGODB_DB}\n")
    try:
        if bReset:
            vUser = find_by_identity(vDb, input("Username atau email : "))
            if not vUser:
                raise SystemExit("GAGAL: akun tidak ditemukan.")
            sPassword = _new_password()
            require_strong_password(sPassword, vUser["VUSERNAME"])
            set_password(vDb, vUser["IUSERID"], sPassword)
            write_audit(vDb, None, "PASSWORD_RESET_SCRIPT", "USER", vUser["IUSERID"])
            print(f"\nPassword {vUser['VUSERNAME']} sudah diganti. Semua perangkatnya harus masuk lagi.")
            return 0
        sUsername = input("Username           : ")
        sName = input("Nama tampilan      : ")
        sEmail = input("Email              : ")
        vUser = create_user(vDb, sUsername, sName, sEmail, _new_password(), "EN", "ADMIN", "ACTIVE")
        print(f"\nAdmin {vUser['VUSERNAME']} sudah dibuat. Silakan masuk di http://localhost:5200")
        return 0
    except AppError as vError:
        print(f"\nGAGAL: {tr(vError.sCode, **vError.vArgs)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
