# =========================
# CEK SERVER: /api/health
# =========================
from fastapi import APIRouter

from core.database import get_client
from core.i18n import tr
from core.response import res
from core.settings import get_settings, sAPP

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health():
    get_client().admin.command("ping")
    return res(1, tr("OK"), {"Database": "OK", "App": sAPP, "Env": get_settings().APP_ENV})
