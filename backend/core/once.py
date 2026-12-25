# =========================
# PEKERJAAN YANG BOLEH DIPANGGIL SIAPA SAJA (cron), tetapi dikerjakan paling sering sekali per beberapa menit.
# Tanpa ini, orang iseng yang memanggilnya terus-menerus bisa menghabiskan jatah database dan Cloudinary.
# =========================
from datetime import timedelta

from pymongo.errors import DuplicateKeyError

from core.database import sCOL_CONFIGS
from core.timeutil import now_utc

nMINUTES = 10


def claim(pDb, pName: str) -> bool:
    """True = giliran ini milik pemanggil. Dari banyak panggilan bersamaan hanya satu yang mendapatkannya."""
    dNow, sCode = now_utc(), f"CRON_{pName}"
    try:
        pDb[sCOL_CONFIGS].update_one({"VCONFCD": sCode, "DUPDATED": {"$lte": dNow - timedelta(minutes=nMINUTES)}}, {"$set": {"DUPDATED": dNow}}, upsert=True)
    except DuplicateKeyError:  # barisnya ada dan masih baru
        return False
    return True
