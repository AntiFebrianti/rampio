# =========================
# SETTINGS (dibaca dari .env di laptop / Environment Variables di Vercel)
# =========================
import base64
import os
import sys
from functools import lru_cache

from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

sAPP = "MYDFMESH"  # kode di database, jangan diubah
sNAME = "Rampio"  # nama yang tampil. Di frontend: src/shared/brand.js dan index.html
aALLOWED_DB = ("DVMYDFM", "DBMYDFM")


class Settings(BaseSettings):
    # hide_input_in_errors: connection string & secret tidak pernah ikut tercetak di pesan error
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True)

    APP_ENV: str = "development"
    MONGODB_URI: str
    MONGODB_DB: str = "DVMYDFM"
    JWT_SECRET_KEY: str
    FRONTEND_ORIGIN: str = "http://localhost:5200"
    FILES_MAX_MB: int = 300  # batas semua gambar bukti. Atlas gratis hanya 512 MB untuk seluruh isi database
    CLOUDINARY_URL: str = ""  # gambar bukti, diisi oleh: python -m scripts.connect_cloud. Kosong = gambar disimpan di database
    IMAGE_STORE_URL: str = ""  # pilihan lain untuk gambar: s3://KEY_ID:SECRET@endpoint/bucket, diisi oleh: python -m scripts.connect_storage
    IMAGE_STORE: str = ""  # kosong = otomatis. S3, CLOUDINARY, atau MONGODB untuk memaksa (lihat core/images.py)
    BACKUP_STORE_URL: str = ""  # backup otomatis, bentuknya sama. Kosong = halaman Backup belum aktif
    BACKUP_KEY: str = ""  # pengunci isi backup, 32 byte base64. Hilang = backup lama tidak bisa dibuka lagi
    BACKUP_DIR: str = ""  # folder cadangan di laptop, diisi oleh: python -m scripts.backup
    APP_TIMEZONE: str = "Asia/Jakarta"

    @field_validator("APP_ENV")
    @classmethod
    def _check_env(cls, pValue: str) -> str:
        if pValue not in ("development", "production"):
            raise ValueError("APP_ENV must be 'development' or 'production'")
        return pValue

    @field_validator("MONGODB_URI")
    @classmethod
    def _check_uri(cls, pValue: str) -> str:
        if not pValue.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MONGODB_URI must start with mongodb:// or mongodb+srv://")
        return pValue

    @field_validator("MONGODB_DB")
    @classmethod
    def _check_db(cls, pValue: str) -> str:
        if pValue not in aALLOWED_DB:
            raise ValueError(f"MONGODB_DB must be one of {aALLOWED_DB}")
        return pValue

    @field_validator("IMAGE_STORE")
    @classmethod
    def _check_store(cls, pValue: str) -> str:
        if pValue not in ("", "S3", "CLOUDINARY", "MONGODB"):
            raise ValueError("IMAGE_STORE must be empty, S3, CLOUDINARY or MONGODB")
        return pValue

    @field_validator("BACKUP_KEY")
    @classmethod
    def _check_backup_key(cls, pValue: str) -> str:
        try:
            bGood = not pValue or len(base64.b64decode(pValue, validate=True)) == 32
        except ValueError:
            bGood = False
        if not bGood:
            raise ValueError("BACKUP_KEY must be 32 bytes in base64")
        return pValue

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _check_secret(cls, pValue: str) -> str:
        if len(pValue) < 32:
            raise ValueError("JWT_SECRET_KEY is too short (min 32 characters)")
        return pValue


@lru_cache
def get_settings() -> Settings:
    return Settings()


def place(pDbName: str = "") -> str:
    """Nama folder di tempat penyimpanan, supaya isi laptop dan online tidak bercampur."""
    return "Online" if (pDbName or get_settings().MONGODB_DB) == "DBMYDFM" else "Laptop"


def pick_database() -> None:
    """Untuk skrip: tambahan --online memakai database asli (DBMYDFM) walaupun .env laptop memakai database percobaan."""
    if "--online" in sys.argv:
        sys.argv.remove("--online")
        os.environ["MONGODB_DB"] = "DBMYDFM"
        get_settings.cache_clear()
    try:
        get_settings()
    except ValidationError as vError:
        print("backend/.env belum benar. Isi atau perbaiki baris ini:")
        for vItem in vError.errors():
            print(f"  - {vItem['loc'][0]}: {vItem['msg']}")
        sys.exit(1)
