# =========================
# ENDPOINT PROJECT (/api/projects)
# =========================
from datetime import date, datetime, time
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from core.auth_deps import get_admin, get_manager, get_project, get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from core.settings import get_settings
from services.project import backup_status, category_service, edit_log, project_request, trash
from services.project import project_service as svc

router = APIRouter(prefix="/api/projects", tags=["projects"])


class ProjectIn(BaseModel):
    name: str = Field(max_length=200)
    code: str = Field(max_length=20)
    keepMonths: int = edit_log.nKEEP_DEFAULT
    category: str = Field("", max_length=20)
    logs: list[Literal["SIT", "UAT_INT", "UAT_EXT"]] = Field(["SIT"], max_length=3)


AccessMap = dict[Annotated[int, Field(ge=1, le=2**53)], Literal["NONE", "VIEW", "EDIT", "MANAGE"]]  # {nomor user: akses}


class RequestIn(BaseModel):
    name: str = Field(max_length=200)
    code: str = Field(max_length=20)
    category: str = Field("", max_length=20)
    logs: list[Literal["SIT", "UAT_INT", "UAT_EXT"]] = Field(["SIT"], max_length=3)
    plan: bool = False  # Timeline langsung diisi setelah disetujui
    access: AccessMap = Field(default={}, max_length=project_request.nMAX_PEOPLE)  # usulan anggota. Pengajunya sendiri selalu Manage


class ApproveIn(BaseModel):
    ver: int = Field(ge=1, le=2**31)
    access: AccessMap = Field(max_length=project_request.nMAX_PEOPLE)


class RejectIn(BaseModel):
    reason: str = Field(max_length=300)


class SetCategoryIn(BaseModel):
    category: str = Field(max_length=20)


class ProjectEditIn(BaseModel):
    name: str = Field(max_length=200)
    keepMonths: int
    confirm: bool = False
    category: str | None = Field(None, max_length=20)  # null = tidak diubah


class CategoryIn(BaseModel):
    id: str = Field("", max_length=20)  # kosong = kategori baru
    name: str = Field(max_length=100)
    code: str = Field(max_length=20)


class CategoriesIn(BaseModel):
    items: list[CategoryIn] = Field(min_length=1, max_length=category_service.nMAX)


class CodeIn(BaseModel):
    code: str = Field(max_length=20)


class ClearIn(BaseModel):
    before: date  # riwayat sebelum tanggal ini. Tanggalnya sendiri tidak ikut
    confirm: bool = False


class ColorIn(BaseModel):
    color: str = Field("", max_length=7)  # #2563eb, atau kosong = warna awal


@router.get("")
def list_projects(vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.list_projects(get_db(), vUser))


@router.put("/{iProject}/color")
def set_color(vBody: ColorIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.set_color(get_db(), vUser, vProject, vBody.color))


@router.post("")
def create_project(vBody: ProjectIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.create_project(get_db(), vAdmin, vBody.name, vBody.code, vBody.keepMonths, vBody.logs, vBody.category))


@router.get("/categories")
def list_categories(vUser: dict = Depends(get_manager)):
    return res(1, tr("OK"), category_service.list_categories(get_db(), vUser))


@router.put("/categories")
def save_categories(vBody: CategoriesIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), category_service.save(get_db(), vAdmin, [v.model_dump() for v in vBody.items]))


@router.get("/requests")
def list_requests(vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), project_request.list_requests(get_db(), vUser))


@router.get("/requests/people")
def request_people(vUser: dict = Depends(get_manager)):
    return res(1, tr("OK"), project_request.people(get_db()))


@router.post("/requests")
def ask_project(vBody: RequestIn, vUser: dict = Depends(get_manager)):
    return res(1, tr("OK"), project_request.ask(get_db(), vUser, vBody.model_dump()))


@router.put("/requests/{iRequest}")
def change_request(iRequest: int, vBody: RequestIn, vUser: dict = Depends(get_manager)):
    return res(1, tr("OK"), project_request.change(get_db(), vUser, iRequest, vBody.model_dump()))


@router.delete("/requests/{iRequest}")
def cancel_request(iRequest: int, vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), project_request.cancel(get_db(), vUser, iRequest))


@router.post("/requests/{iRequest}/approve")
def approve_request(iRequest: int, vBody: ApproveIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), project_request.approve(get_db(), vAdmin, iRequest, vBody.ver, vBody.access))


@router.post("/requests/{iRequest}/reject")
def reject_request(iRequest: int, vBody: RejectIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), project_request.reject(get_db(), vAdmin, iRequest, vBody.reason))


@router.put("/{iProject}/category")
def set_category(vBody: SetCategoryIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.set_category(get_db(), vUser, vProject, vBody.category))


@router.get("/trash/list")
def list_trash(vAdmin: dict = Depends(get_admin)):
    trash.purge_expired(get_db(), 5)  # di laptop tidak ada jadwal harian
    return res(1, tr("OK"), trash.list_trash(get_db()))


@router.post("/trash/{iDeleted}/restore")
def restore_project(iDeleted: int, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.project_res(get_db(), trash.restore(get_db(), vAdmin, iDeleted)))


@router.post("/trash/{iDeleted}/purge")
def purge_project(iDeleted: int, vBody: CodeIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), trash.purge(get_db(), vAdmin["IUSERID"], iDeleted, vBody.code))


@router.post("/{iProject}/delete")
def delete_project(vBody: CodeIn, vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    trash.to_trash(get_db(), vAdmin, vProject, vBody.code)
    return res(1, tr("OK"))


@router.get("/{iProject}")
def open_project(vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), svc.open_project(get_db(), vProject))


@router.put("/{iProject}")
def update_project(vBody: ProjectEditIn, vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.update_project(get_db(), vAdmin, vProject, vBody.name, vBody.keepMonths, vBody.confirm, vBody.category))


def _find(item: str | None = Query(None, max_length=40), q: str = Query("", max_length=100), since: datetime | None = None, until: datetime | None = None,
          Id: list[str] = Query([], max_length=200), Field: list[str] = Query([], max_length=200), User: list[str] = Query([], max_length=200)) -> dict:
    return {"item": item, "q": q, "since": since, "until": until, "picks": {"Id": Id, "Field": Field, "User": User}}


@router.get("/backup/status")
def backup_state(vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), backup_status.read_status(get_db()))


@router.get("/{iProject}/edits")
def list_edits(sort: Literal["Time", "Id", "Field", "User"] = "Time", desc: bool = True, offset: int = Query(0, ge=0, le=10**9), limit: int = Query(50, ge=1, le=500),
               vFind: dict = Depends(_find), vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), edit_log.list_edits(get_db(), vProject["IPROJID"], vFind, sort, desc, offset, limit))


@router.post("/{iProject}/edits/clear")
def clear_edits(vBody: ClearIn, vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    dUntil = datetime.combine(vBody.before, time(), ZoneInfo(get_settings().APP_TIMEZONE))
    return res(1, tr("OK"), edit_log.clear_before(get_db(), vAdmin, vProject, dUntil, vBody.before.isoformat(), vBody.confirm))


@router.get("/{iProject}/edits/choices")
def list_edit_choices(column: Literal["Id", "Field", "User"], vFind: dict = Depends(_find), vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), edit_log.list_choices(get_db(), vProject["IPROJID"], vFind, column))
