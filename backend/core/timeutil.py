# =========================
# WAKTU: database menyimpan UTC, tampilan memakai WIB.
# Paket "tzdata" wajib ada agar ZoneInfo berjalan di Windows.
# =========================
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from core.settings import get_settings


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def to_wib(pValue: datetime) -> datetime:
    if pValue.tzinfo is None:
        pValue = pValue.replace(tzinfo=timezone.utc)
    return pValue.astimezone(ZoneInfo(get_settings().APP_TIMEZONE))


def today() -> str:
    """Tanggal hari ini (WIB) dalam bentuk 2026-12-24. Dipakai field tanggal yang bisa diubah user."""
    return to_wib(now_utc()).date().isoformat()
