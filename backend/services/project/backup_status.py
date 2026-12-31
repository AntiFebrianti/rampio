# Kapan database online terakhir di-backup: otomatis (services/backup), atau lewat scripts/backup.py bila backup otomatis belum disambungkan. Hanya untuk mengingatkan Admin.
from datetime import timedelta

from core.database import sCOL_CONFIGS
from core.settings import get_settings
from core.timeutil import now_utc
from services.backup import backup_service, backup_store

sBACKUP = "BACKUP"
nLATE_DAYS = 3


def read_status(pDb) -> dict:
    if backup_store.is_on():
        v = backup_service.status(pDb)
        return {**v, "Late": v["Late"] and get_settings().APP_ENV == "production"}
    dLast = (pDb[sCOL_CONFIGS].find_one({"VCONFCD": sBACKUP}) or {}).get("DUPDATED")
    # Di laptop tidak perlu diingatkan: isinya data percobaan
    bLate = get_settings().APP_ENV == "production" and (not dLast or now_utc() - dLast > timedelta(days=nLATE_DAYS))
    return {"On": False, "LastAt": dLast, "Late": bLate}
