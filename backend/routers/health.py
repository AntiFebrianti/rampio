# =========================
# CEK SERVER: /api/health. DbMs = waktu tempuh sekali ke database (milidetik). Di atas 50 berarti database jauh dari server dan semua Save ikut lambat.
# =========================
import os
from time import perf_counter

from fastapi import APIRouter

from core.database import get_client
from core.i18n import tr
from core.response import res
from core.settings import get_settings, sAPP

router = APIRouter(prefix="/api", tags=["health"])


def _ping() -> float:
    nStart = perf_counter()
    get_client().admin.command("ping")
    return (perf_counter() - nStart) * 1000


@router.get("/health")
def health():
    _ping()  # yang pertama ikut menghitung membuka koneksi
    nMs = min(_ping() for _ in range(3))
    return res(1, tr("OK"), {"Database": "OK", "App": sAPP, "Env": get_settings().APP_ENV, "Region": os.environ.get("VERCEL_REGION", "-"), "DbMs": round(nMs, 1)})
