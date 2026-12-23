# =========================
# ENDPOINT DATA (/api/projects/{iProject}/records/{kode log}), misalnya .../records/SIT
# =========================
from dataclasses import replace

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime, BaseModel, Field

from core.auth_deps import get_project, get_project_edit, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.log.log_service import find_log
from services.record import record_service as svc
from services.record.kinds import Kind, kind_of
from services.record.sync_service import sync

router = APIRouter(prefix="/api/projects/{iProject}/records/{sLog}", tags=["records"])


class CreateIn(BaseModel):
    values: dict[str, str] = Field(max_length=60)


class UpdateIn(BaseModel):
    changes: dict[str, str] = Field(max_length=60)
    base: dict[str, str] = Field(max_length=60)


class CopyIn(BaseModel):
    source: str = Field(max_length=5)
    rowIds: list[int] = Field(max_length=svc.nMAX_COPY)


class SyncIn(BaseModel):
    clientId: str = Field(min_length=8, max_length=40)
    since: AwareDatetime
    rowId: int | None = None
    field: str = Field("", max_length=30)


def get_kind(sLog: str, vProject: dict = Depends(get_project)) -> Kind:
    """Akses project dicek dulu (get_project), lalu log-nya harus milik project itu."""
    vKind = kind_of(find_log(get_db(), vProject["IPROJID"], sLog))
    return replace(vKind, bGuest=True) if "aGuestLogs" in vProject else vKind


@router.get("")
def list_rows(after: int = Query(0, ge=0), vProject: dict = Depends(get_project), vKind: Kind = Depends(get_kind)):
    return res(1, tr("OK"), svc.list_rows(get_db(), vProject, vKind, after))


@router.post("")
def create(vBody: CreateIn, vProject: dict = Depends(get_project_edit), vKind: Kind = Depends(get_kind), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.create(get_db(), vUser, vProject, vKind, vBody.values))


@router.post("/copy")
def copy_rows(vBody: CopyIn, vProject: dict = Depends(get_project_edit), vKind: Kind = Depends(get_kind), vUser: dict = Depends(get_user)):
    vSource = kind_of(find_log(get_db(), vProject["IPROJID"], vBody.source))
    return res(1, tr("OK"), svc.copy_rows(get_db(), vUser, vProject, vSource, vKind, vBody.rowIds))


@router.post("/sync")
def sync_rows(vBody: SyncIn, vProject: dict = Depends(get_project), vKind: Kind = Depends(get_kind), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), sync(get_db(), vUser, vProject, vKind, vBody.clientId, vBody.since, vBody.rowId, vBody.field))


@router.put("/{iRow}")
def update(iRow: int, vBody: UpdateIn, vProject: dict = Depends(get_project_edit), vKind: Kind = Depends(get_kind),
           vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.update(get_db(), vUser, vProject, vKind, iRow, vBody.changes, vBody.base))


@router.delete("/{iRow}")
def delete(iRow: int, vProject: dict = Depends(get_project_edit), vKind: Kind = Depends(get_kind), vUser: dict = Depends(get_user)):
    svc.delete(get_db(), vUser, vProject, vKind, iRow)
    return res(1, tr("OK"))
