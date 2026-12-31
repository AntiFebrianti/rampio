# =========================
# ENDPOINT TRASH. Melihat dan memulihkan: Edit (hanya hapusannya sendiri) dan Manage. Hapus permanen: Manage. Semua project: Admin.
# =========================
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth_deps import get_admin, get_project_edit, get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.project import trash as project_trash
from services.trash import trash_service as svc

router = APIRouter(prefix="/api", tags=["trash"])


class KeysIn(BaseModel):
    keys: list[str] = Field(min_length=1, max_length=200)


@router.get("/trash")
def list_all(vAdmin: dict = Depends(get_admin)):
    vDb = get_db()
    project_trash.purge_expired(vDb, 5)  # di laptop tidak ada jadwal harian
    svc.run_expired(vDb, 5)
    return res(1, tr("OK"), svc.list_all(vDb, project_trash.list_trash(vDb)))


@router.get("/projects/{iProject}/trash")
def list_items(vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    svc.run_expired(get_db(), 5, vProject["IPROJID"])
    return res(1, tr("OK"), svc.list_items(get_db(), vProject, vUser))


@router.post("/projects/{iProject}/trash/restore")
def restore(vBody: KeysIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.restore(get_db(), vUser, vProject, vBody.keys))


@router.post("/projects/{iProject}/trash/purge")
def purge(vBody: KeysIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.purge(get_db(), vUser, vProject, vBody.keys))
