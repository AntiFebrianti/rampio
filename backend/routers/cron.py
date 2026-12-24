# =========================
# PEKERJAAN HARIAN, dipanggil Vercel sesuai backend/vercel.json.
# Tanpa login: hanya mengerjakan yang memang sudah waktunya, jadi dipanggil siapa pun hasilnya sama. Jawabannya tidak memuat data.
# =========================
from fastapi import APIRouter

from core.database import get_db
from core.i18n import tr
from core.response import res
from services.plan.plan_daily import record_all
from services.project.trash import purge_expired

router = APIRouter(prefix="/api/cron", tags=["cron"])


@router.get("/trash")
def empty_trash():
    purge_expired(get_db(), 40)
    return res(1, tr("OK"))


@router.get("/daily")
def record_day():
    record_all(get_db())
    return res(1, tr("OK"))
