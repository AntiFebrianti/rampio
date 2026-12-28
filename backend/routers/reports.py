# =========================
# ENDPOINT LAPORAN BERKALA (/api/projects/{iProject}/reports). Melihat: View. Mengisi dan menandai terkirim: Edit. Hari meeting dan gambar: Manage.
# Client tidak bisa membukanya, karena tidak ada di daftar routers/guest.py.
# =========================
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core.auth_deps import get_admin, get_project, get_project_edit, get_project_manage, get_user
from core.body import raw_body
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.report import report_images as img
from services.report import report_service as svc

router = APIRouter(prefix="/api/projects/{iProject}/reports", tags=["reports"])
read_image = raw_body(img.nMAX_BYTES, "REP_IMAGE")


class MeetingIn(BaseModel):
    day: int = Field(ge=0, le=6)


class TemplateIn(BaseModel):
    template: str = Field(max_length=20)
    hide: bool


class PeriodIn(BaseModel):
    type: str = Field(max_length=10)
    from_: date = Field(alias="from")
    to: date
    content: dict


class DraftIn(PeriodIn):
    ver: int = Field(0, ge=0)


class SendIn(PeriodIn):
    slides: list = Field(max_length=svc.nMAX_SLIDES)
    name: str = Field(max_length=200)
    rev: int = Field(ge=0, le=999)


@router.get("")
def overview(vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), svc.overview(get_db(), vProject))


@router.get("/data")
def build(type: str = Query(max_length=10), from_: date = Query(alias="from"), to: date = Query(), vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), svc.build(get_db(), vProject, type, from_, to))


@router.put("/draft")
def save_draft(vBody: DraftIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.save_draft(get_db(), vUser, vProject, vBody.type, vBody.from_, vBody.to, vBody.content, vBody.ver))


@router.post("/send")
def send(vBody: SendIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.send(get_db(), vUser, vProject, vBody.type, vBody.from_, vBody.to, vBody.content, vBody.slides, vBody.name, vBody.rev))


@router.get("/sent/{iReport}")
def read_sent(iReport: int, vProject: dict = Depends(get_project)):
    return res(1, tr("OK"), svc.read_sent(get_db(), vProject, iReport))


@router.put("/meeting")
def save_meeting(vBody: MeetingIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.save_meeting_day(get_db(), vUser, vProject, vBody.day))


@router.put("/templates")
def hide_template(vBody: TemplateIn, vProject: dict = Depends(get_project), vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), img.hide(get_db(), vAdmin, vBody.template, vBody.hide))


@router.post("/images/{sUse}")
def save_image(sUse: str, width: int = Query(ge=1, le=5000), height: int = Query(ge=1, le=5000), vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user),
               aBody: bytes = Depends(read_image)):
    return res(1, tr("OK"), img.save(get_db(), vUser, vProject, sUse, width, height, aBody))


@router.delete("/images/{sUse}")
def remove_image(sUse: str, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), img.remove(get_db(), vUser, vProject, sUse))


@router.get("/images/{iImage}")
def read_image_file(iImage: int, vProject: dict = Depends(get_project)):
    aData, sType = img.read(get_db(), vProject, iImage)
    return Response(aData, media_type=sType, headers={"Cache-Control": "private, max-age=86400", "Content-Security-Policy": "default-src 'none'"})
