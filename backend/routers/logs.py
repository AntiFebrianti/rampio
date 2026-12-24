# =========================
# ENDPOINT LOG (/api/projects/{iProject}/logs). Semua perubahan membalas daftar log terbaru.
# Membuat, mengatur, dan menghapus log: Admin atau akses Manage.
# =========================
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth_deps import get_project, get_project_edit, get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.log import log_service as svc
from services.record.link_service import list_issues, list_sources

router = APIRouter(prefix="/api/projects/{iProject}", tags=["logs"])


class LogIn(BaseModel):
    name: str = Field(max_length=200)
    code: str = Field(max_length=20)
    type: str = Field(max_length=20)


class NameIn(BaseModel):
    name: str = Field(max_length=200)


class CustomIn(BaseModel):
    Key: str = Field("", max_length=10)
    Label: str = Field(max_length=200)
    Type: str = Field(max_length=10)
    Options: list[str] = Field([], max_length=100)
    Hidden: bool = False


class FieldsIn(BaseModel):
    labels: dict[str, str] = Field(max_length=60)
    hidden: list[str] = Field(max_length=60)
    custom: list[CustomIn] = Field(max_length=100)


def _logs(pProject: dict):
    aLogs, aGuest = svc.list_logs(get_db(), pProject), pProject.get("aGuestLogs")
    return res(1, tr("OK"), aLogs if aGuest is None else [v for v in aLogs if v["Code"] in aGuest])


@router.get("/logs")
def list_logs(vProject: dict = Depends(get_project)):
    return _logs(vProject)


@router.post("/logs")
def create_log(vBody: LogIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.create_log(get_db(), vUser, vProject, vBody.name, vBody.code, vBody.type)
    return _logs(vProject)


@router.post("/logs/risk")
def open_risk(vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    svc.ensure_risk(get_db(), vUser, vProject)
    return _logs(vProject)


@router.put("/logs/{sLog}")
def rename_log(sLog: str, vBody: NameIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.rename_log(get_db(), vUser, vProject, svc.find_log(get_db(), vProject["IPROJID"], sLog), vBody.name)
    return _logs(vProject)


@router.delete("/logs/{sLog}")
def delete_log(sLog: str, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.delete_log(get_db(), vUser, vProject, svc.find_log(get_db(), vProject["IPROJID"], sLog))
    return _logs(vProject)


@router.put("/logs/{sLog}/fields")
def set_fields(sLog: str, vBody: FieldsIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.set_fields(get_db(), vUser, vProject, svc.find_log(get_db(), vProject["IPROJID"], sLog),
                   vBody.labels, vBody.hidden, [v.model_dump() for v in vBody.custom])
    return _logs(vProject)


@router.get("/issue-options")
def issue_options(vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), list_issues(get_db(), vProject))


@router.get("/logs/{sLog}/sources")
def source_options(sLog: str, vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), list_sources(get_db(), vProject, svc.find_log(get_db(), vProject["IPROJID"], sLog)))
