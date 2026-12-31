# =========================
# ENDPOINT BACKUP. Melihat dan membuat: Admin & Manage. Restore: khusus Admin, dengan password dan kode project.
# =========================
from typing import Literal

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field

from core.auth_deps import get_admin, get_project, get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.backup import backup_service as svc
from services.backup import restore_service

router = APIRouter(prefix="/api", tags=["backups"])
sNAME = Path(max_length=100)


class RestoreIn(BaseModel):
    mode: Literal["MISSING", "ALL"]
    code: str = Field(max_length=20)
    password: str = Field(min_length=1, max_length=200)


@router.get("/backups")
def overview(vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.overview(get_db()))


@router.get("/projects/{iProject}/backups")
def list_backups(vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.list_backups(get_db(), vUser, vProject))


@router.post("/projects/{iProject}/backups")
def make(vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.make(get_db(), vUser, vProject)
    return res(1, tr("OK"), svc.list_backups(get_db(), vUser, vProject))


@router.get("/projects/{iProject}/backups/{sName}/preview")
def preview(sName: str = sNAME, vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), restore_service.preview(get_db(), vProject, sName))


@router.post("/projects/{iProject}/backups/{sName}/restore")
def restore(vBody: RestoreIn, sName: str = sNAME, vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), restore_service.restore(get_db(), vAdmin, vProject, sName, vBody.mode, vBody.code, vBody.password))
