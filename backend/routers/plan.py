# =========================
# ENDPOINT TIMELINE (/api/projects/{iProject}/plan). Semua perubahan membalas Timeline terbaru.
# Pengaturan dan fase: Admin atau Manage. Aktivitas dan kemajuan: Edit. Client tidak bisa membukanya.
# =========================
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth_deps import get_project, get_project_edit, get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.plan import plan_service as svc
from services.plan import plan_templates

router = APIRouter(prefix="/api/projects/{iProject}/plan", tags=["plan"])


class HolidayIn(BaseModel):
    from_: date = Field(alias="from")
    to: date
    name: str = Field("", max_length=100)


class FirstPhaseIn(BaseModel):
    name: str = Field(max_length=200)
    days: int = Field(ge=1, le=1000)
    log: str = Field("", max_length=10)
    group: str = Field("", max_length=100)


class SettingsIn(BaseModel):
    client: str = Field("", max_length=100)
    clientLabel: str = Field("", max_length=40)
    start: date
    end: date
    workdays: list[int] = Field(max_length=7)
    holidays: list[HolidayIn] = Field([], max_length=200)
    method: Literal["AVERAGE", "DAYS", "MANUAL"] = "DAYS"
    phases: list[FirstPhaseIn] = Field([], max_length=svc.nMAX_PHASES)
    ver: int = Field(0, ge=0)


class NewLogIn(BaseModel):
    name: str = Field(max_length=200)
    code: str = Field(max_length=20)
    type: str = Field(max_length=20)


class PhaseIn(BaseModel):
    name: str = Field(max_length=200)
    start: date
    end: date
    weight: int = Field(1, ge=0, le=1000)
    moveNext: bool = False
    logs: list[str] | None = Field(None, max_length=30)  # kosong (null) = tidak diubah
    newLog: NewLogIn | None = None
    group: str | None = Field(None, max_length=100)  # kosong (null) = tidak diubah
    ver: int = 0


class LinksIn(BaseModel):
    links: dict[str, int] = Field(max_length=30)  # {kode log: nomor fase, 0 = lepas}


class ActivityIn(BaseModel):
    name: str = Field(max_length=200)
    pic: str = Field("", max_length=500)
    notes: str = Field("", max_length=2000)
    start: date | None = None  # kosong = belum pasti
    end: date | None = None
    milestone: bool = False
    doc: bool = False
    sign: bool = False
    progress: int = Field(0, ge=0, le=100)
    ver: int = 0


class PastePhaseIn(BaseModel):
    name: str = Field(max_length=200)
    start: date
    end: date
    progress: int = Field(0, ge=0, le=100)
    activities: list[ActivityIn] = Field([], max_length=svc.nMAX_ACTS)


class PasteIn(BaseModel):
    phases: list[PastePhaseIn] = Field(min_length=1, max_length=svc.nMAX_PHASES)


class TemplateIn(BaseModel):
    name: str = Field(max_length=100)


class ProgressIn(BaseModel):
    phaseId: int
    actId: int = 0
    progress: int = Field(ge=0, le=100)


def _new_log(pBody: PhaseIn) -> dict | None:
    return pBody.newLog.model_dump() if pBody.newLog else None


@router.get("")
def get_plan(vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), svc.get_plan(get_db(), vProject))


@router.get("/templates")
def list_templates(vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), plan_templates.list_templates(get_db(), vUser))


@router.post("/templates")
def save_template(vBody: TemplateIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), plan_templates.save_template(get_db(), vUser, vProject, vBody.name))


@router.delete("/templates/{sTemplate}")
def delete_template(sTemplate: str, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), plan_templates.delete_template(get_db(), vUser, sTemplate))


@router.put("/settings")
def save_settings(vBody: SettingsIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.save_settings(get_db(), vUser, vProject, vBody.model_dump(), vBody.ver))


@router.put("/progress")
def set_progress(vBody: ProgressIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.set_progress(get_db(), vUser, vProject, vBody.phaseId, vBody.actId, vBody.progress))


@router.put("/logs")
def link_logs(vBody: LinksIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.link_logs(get_db(), vUser, vProject, vBody.links))


@router.post("/phases/{iPhase}/reopen")
def reopen_phase(iPhase: int, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.reopen_phase(get_db(), vUser, vProject, iPhase))


@router.post("/paste")
def paste_rows(vBody: PasteIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.import_rows(get_db(), vUser, vProject, [v.model_dump() for v in vBody.phases]))


@router.post("/phases")
def add_phase(vBody: PhaseIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.add_phase(get_db(), vUser, vProject, vBody.name, vBody.start, vBody.end, vBody.weight, vBody.moveNext, vBody.logs, _new_log(vBody), vBody.group))


@router.put("/phases/{iPhase}")
def update_phase(iPhase: int, vBody: PhaseIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.update_phase(get_db(), vUser, vProject, iPhase, vBody.ver, vBody.name, vBody.start, vBody.end, vBody.weight, vBody.moveNext, vBody.logs, _new_log(vBody), vBody.group))


@router.delete("/phases/{iPhase}")
def delete_phase(iPhase: int, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.delete_phase(get_db(), vUser, vProject, iPhase))


@router.post("/phases/{iPhase}/activities")
def add_activity(iPhase: int, vBody: ActivityIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.save_activity(get_db(), vUser, vProject, iPhase, 0, 0, vBody.model_dump()))


@router.put("/phases/{iPhase}/activities/{iAct}")
def update_activity(iPhase: int, iAct: int, vBody: ActivityIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.save_activity(get_db(), vUser, vProject, iPhase, iAct, vBody.ver, vBody.model_dump()))


@router.delete("/phases/{iPhase}/activities/{iAct}")
def delete_activity(iPhase: int, iAct: int, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.delete_activity(get_db(), vUser, vProject, iPhase, iAct))
