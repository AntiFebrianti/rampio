# =========================
# SYNC KE EXCEL. /api/data/... dibuka Excel dan Google Sheets tanpa login; yang lain khusus Admin dan Manage.
# =========================
from fastapi import APIRouter, Depends
from fastapi.responses import Response

from core.auth_deps import get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.excel import feed_service as svc
from services.log.log_service import find_log

router = APIRouter(prefix="/api", tags=["feed"])
sFEED = "/projects/{iProject}/records/{sLog}/feed"


def get_log(sLog: str, vProject: dict = Depends(get_project_manage)) -> dict:
    return find_log(get_db(), vProject["IPROJID"], sLog)


@router.api_route("/data/{sFile}", methods=["GET", "HEAD"])
def read_feed(sFile: str):
    return Response(svc.read_feed(get_db(), sFile), media_type="text/csv; charset=utf-8", headers={"X-Robots-Tag": "noindex"})


@router.get(sFEED)
def show_feed(vProject: dict = Depends(get_project_manage), vLog: dict = Depends(get_log)):
    return res(1, tr("OK"), svc.feed_res(vLog, vProject))


@router.post(sFEED)
def renew_feed(vProject: dict = Depends(get_project_manage), vLog: dict = Depends(get_log), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.renew_feed(get_db(), vUser, vProject, vLog))


@router.delete(sFEED)
def close_feed(vProject: dict = Depends(get_project_manage), vLog: dict = Depends(get_log), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.close_feed(get_db(), vUser, vProject, vLog))
