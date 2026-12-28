# =========================
# ENDPOINT USER (/api/users), khusus Admin
# =========================
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth_deps import get_admin
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.auth import invite_service, pic_service, reset_service, user_service as svc, username_service

router = APIRouter(prefix="/api/users", tags=["users"])


class AccessIn(BaseModel):
    changes: dict[int, str] = Field(max_length=500)


class AliasIn(BaseModel):
    text: str = Field(max_length=100)
    fix: bool = False  # nama lama di data yang sudah ada ikut diganti


class UsernameIn(BaseModel):
    username: str = Field(max_length=100)


class RoleIn(BaseModel):
    role: str = Field(max_length=10)


@router.get("")
def list_users(vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.list_users(get_db()))


@router.get("/team")
def get_team(vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), {"Label": pic_service.team_label(get_db())})


@router.put("/team")
def set_team(vBody: AliasIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), pic_service.set_team(get_db(), vAdmin, vBody.text, vBody.fix))


@router.post("/invite")
def invite(vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), invite_service.make_invite(get_db(), vAdmin))


@router.put("/{iUser}/alias")
def set_alias(iUser: int, vBody: AliasIn, vAdmin: dict = Depends(get_admin)):
    pic_service.set_alias(get_db(), vAdmin, iUser, vBody.text, vBody.fix)
    return res(1, tr("OK"), svc.list_users(get_db()))


@router.get("/{iUser}/username")
def username_history(iUser: int, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), username_service.history(get_db(), iUser))


@router.put("/{iUser}/username")
def set_username(iUser: int, vBody: UsernameIn, vAdmin: dict = Depends(get_admin)):
    username_service.change_by_admin(get_db(), vAdmin, iUser, vBody.username)
    return res(1, tr("OK"), svc.list_users(get_db()))


@router.put("/{iUser}/access")
def set_access(iUser: int, vBody: AccessIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.set_access(get_db(), vAdmin, iUser, vBody.changes))


@router.put("/{iUser}/role")
def set_role(iUser: int, vBody: RoleIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.set_role(get_db(), vAdmin, iUser, vBody.role))


@router.post("/{iUser}/reset-link")
def reset_link(iUser: int, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), reset_service.make_key(get_db(), vAdmin, iUser))


@router.post("/{iUser}/reject")
def reject(iUser: int, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.reject(get_db(), vAdmin, iUser))
