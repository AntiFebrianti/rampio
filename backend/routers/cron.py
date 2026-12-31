# =========================
# PEKERJAAN HARIAN, dipanggil Vercel sesuai backend/vercel.json.
# Tanpa login: hanya mengerjakan yang memang sudah waktunya, jadi dipanggil siapa pun hasilnya sama. Jawabannya tidak memuat data,
# dan pekerjaannya paling sering dikerjakan sekali per 10 menit (core/once.py).
# =========================
from fastapi import APIRouter

from core.database import get_db
from core.i18n import tr
from core.once import claim
from core.response import res
from services.backup import backup_service
from services.guest.link_service import purge_old
from services.notify import notify_service
from services.plan.plan_daily import record_all
from services.project import project_request
from services.project.trash import purge_expired
from services.trash import trash_service
from services.usage import usage_service

router = APIRouter(prefix="/api/cron", tags=["cron"])


@router.get("/trash")
def empty_trash():
    if claim(get_db(), "TRASH"):
        backup_service.run_due(get_db(), 25)  # sejam setelah /daily: melanjutkan yang belum sempat atau gagal
        purge_expired(get_db(), 15)
        trash_service.run_expired(get_db(), 15)
        purge_old(get_db())
    return res(1, tr("OK"))


@router.get("/daily")
def record_day():
    vDb = get_db()
    if claim(vDb, "DAILY"):
        record_all(vDb)
        notify_service.daily(vDb)
        project_request.purge(vDb)
        usage_service.warn(vDb)
        backup_service.run_due(vDb, 40)
    return res(1, tr("OK"))
