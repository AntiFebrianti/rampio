# =========================
# ENDPOINT GAMBAR BUKTI. Setiap gambar dibuka lewat project dan log-nya, jadi aksesnya selalu diperiksa.
# =========================
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core.auth_deps import get_admin, get_project, get_project_edit, get_project_manage, get_user
from core.body import raw_body
from core.database import get_db
from core.i18n import tr
from core.response import res
from routers.records import get_kind
from services.file import file_service as svc
from services.record.kinds import Kind

router = APIRouter(prefix="/api/projects/{iProject}", tags=["files"])
read_image = raw_body(svc.nMAX_BYTES + svc.nMAX_THUMB + 4, "FILE_BIG")


class BackupIn(BaseModel):
    lastId: int = Field(ge=0)


class PurgeIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=10)


@router.get("/files-usage")
def usage(vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.usage(get_db(), vProject))


@router.get("/files-backup")
def backup_list(vProject: dict = Depends(get_project_manage)):
    return res(1, tr("OK"), svc.backup_list(get_db(), vProject))


@router.post("/files-backup")
def backup_done(vBody: BackupIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.backup_done(get_db(), vUser, vProject, vBody.lastId))


@router.post("/files-purge")
def purge(vBody: PurgeIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.purge(get_db(), vUser, vProject, vBody.ids))


@router.get("/records/{sLog}/{iRow}/files")
def list_files(iRow: int, vProject: dict = Depends(get_project), vKind: Kind = Depends(get_kind)):
    return res(1, tr("OK"), svc.list_files(get_db(), vProject, vKind, iRow))


@router.post("/records/{sLog}/{iRow}/files")
def add_file(iRow: int, group: str = Query(max_length=10), name: str = Query("", max_length=300), vProject: dict = Depends(get_project_edit),
             vKind: Kind = Depends(get_kind), vUser: dict = Depends(get_user), aBody: bytes = Depends(read_image)):
    return res(1, tr("OK"), svc.add_file(get_db(), vUser, vProject, vKind, iRow, group, name, aBody))


@router.get("/records/{sLog}/files/{iFile}")
def read_file(iFile: int, thumb: bool = False, vProject: dict = Depends(get_project), vKind: Kind = Depends(get_kind)):
    aData, sType = svc.read_file(get_db(), vProject, vKind, iFile, thumb)
    # private: hanya disimpan browser user itu, tidak pernah di server perantara. Isi sebuah gambar tidak pernah berubah.
    return Response(aData, media_type=sType, headers={"Cache-Control": "private, max-age=3600", "Content-Security-Policy": "default-src 'none'"})


@router.delete("/records/{sLog}/files/{iFile}")
def delete_file(iFile: int, vProject: dict = Depends(get_project_edit), vKind: Kind = Depends(get_kind), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.delete_file(get_db(), vUser, vProject, vKind, iFile))
