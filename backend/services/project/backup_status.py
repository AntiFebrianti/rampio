# Kapan database online terakhir dicadangkan (ditulis scripts/backup.py). Hanya untuk mengingatkan Admin.
from datetime import timedelta

from core.database import sCOL_CONFIGS
from core.settings import get_settings
from core.timeutil import now_utc

sBACKUP = "BACKUP"
nLATE_DAYS = 3


def read_status(pDb) -> dict:
    dLast = (pDb[sCOL_CONFIGS].find_one({"VCONFCD": sBACKUP}) or {}).get("DUPDATED")
    # Di laptop tidak perlu diingatkan: isinya data percobaan
    bLate = get_settings().APP_ENV == "production" and (not dLast or now_utc() - dLast > timedelta(days=nLATE_DAYS))
    return {"LastAt": dLast, "Late": bLate}
