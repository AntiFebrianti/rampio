# =========================
# ENDPOINT NOTIFIKASI (/api/notifications), selalu milik user yang sedang masuk
# =========================
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from core.auth_deps import get_admin, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.notify import notify_rules, notify_service as svc

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class ReadIn(BaseModel):
    ids: list[Annotated[int, Field(ge=1, le=2**53)]] | None = Field(None, max_length=500)  # kosong (null) = semuanya
    read: bool = True


Role = Literal["VIEW", "EDIT", "MANAGE", "ADMIN"]


class SwitchIn(BaseModel):
    code: str = Field(max_length=20)
    on: bool


class RolesIn(BaseModel):
    roles: list[Role] = Field(max_length=4)


class RuleIn(RolesIn):
    logType: str = Field(max_length=10)
    field: str = Field(max_length=20)
    value: str = Field("", max_length=20)


@router.get("")
def list_mine(filter: Literal["ALL", "UNREAD", "READ"] = "ALL", offset: int = Query(0, ge=0, le=10**6), limit: int = Query(3, ge=1, le=100), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.list_mine(get_db(), vUser, filter, offset, limit))


@router.get("/count")
def count(vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), {"Unread": svc.unread(get_db(), vUser)})


@router.put("/read")
def mark(vBody: ReadIn, vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), {"Unread": svc.mark_read(get_db(), vUser, vBody.ids, vBody.read)})


# =========================
# PENGATURAN: milik sendiri (semua user), dan aturan untuk semua project (Admin)
# =========================
@router.get("/settings")
def settings(vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), notify_rules.read(get_db(), vUser))


@router.put("/settings")
def switch(vBody: SwitchIn, vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), notify_rules.switch(get_db(), vUser, vBody.code, vBody.on))


@router.post("/rules")
def add_rule(vBody: RuleIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), notify_rules.add(get_db(), vAdmin, vBody.logType, vBody.field, vBody.value, vBody.roles))


@router.put("/rules/{sRule}")
def set_roles(sRule: str, vBody: RolesIn, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), notify_rules.set_roles(get_db(), vAdmin, sRule, vBody.roles))


@router.delete("/rules/{sRule}")
def remove_rule(sRule: str, vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), notify_rules.remove(get_db(), vAdmin, sRule))
