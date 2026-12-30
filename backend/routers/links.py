# =========================
# ENDPOINT LINK CLIENT (/api/projects/{iProject}/links), khusus Admin dan Manage. Semua perubahan membalas daftar terbaru.
# =========================
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth_deps import get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.guest import link_service as svc

router = APIRouter(prefix="/api/projects/{iProject}/links", tags=["links"])


class PersonIn(BaseModel):
    email: str = Field(max_length=200)
    name: str = Field("", max_length=200)


class LinkIn(BaseModel):
    label: str = Field(max_length=200)
    access: str = Field(max_length=10)
    logs: list[str] = Field(max_length=100)
    days: int | None = None
    mode: str | None = Field(None, max_length=10)  # ANYONE | PEOPLE. Kosong = tidak diubah
    people: list[PersonIn] = Field([], max_length=svc.nMAX_PEOPLE)

    def who(self) -> tuple[str | None, list[tuple[str, str]]]:
        return self.mode, [(v.email, v.name) for v in self.people]


def _links(pProject: dict):
    return res(1, tr("OK"), svc.list_links(get_db(), pProject))


@router.get("")
def list_links(vProject: dict = Depends(get_project_manage)):
    return _links(vProject)


@router.post("")
def create_link(vBody: LinkIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.create_link(get_db(), vUser, vProject, vBody.label, vBody.access, vBody.logs, vBody.days or 30, vBody.who())
    return _links(vProject)


@router.put("/{iLinkId}")
def update_link(iLinkId: int, vBody: LinkIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.update_link(get_db(), vUser, vProject, iLinkId, vBody.label, vBody.access, vBody.logs, vBody.days, vBody.who())
    return _links(vProject)


@router.post("/{iLinkId}/renew")
def renew_link(iLinkId: int, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.renew_link(get_db(), vUser, vProject, iLinkId)
    return _links(vProject)


@router.delete("/{iLinkId}")
def close_link(iLinkId: int, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    svc.close_link(get_db(), vUser, vProject, iLinkId)
    return _links(vProject)
