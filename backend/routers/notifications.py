# =========================
# ENDPOINT NOTIFIKASI (/api/notifications), selalu milik user yang sedang masuk
# =========================
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from core.auth_deps import get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.notify import notify_service as svc

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class ReadIn(BaseModel):
    ids: list[Annotated[int, Field(ge=1, le=2**53)]] | None = Field(None, max_length=500)  # kosong (null) = semuanya
    read: bool = True


@router.get("")
def list_mine(filter: Literal["ALL", "UNREAD", "READ"] = "ALL", offset: int = Query(0, ge=0, le=10**6), limit: int = Query(3, ge=1, le=100), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), svc.list_mine(get_db(), vUser, filter, offset, limit))


@router.get("/count")
def count(vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), {"Unread": svc.unread(get_db(), vUser)})


@router.put("/read")
def mark(vBody: ReadIn, vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), {"Unread": svc.mark_read(get_db(), vUser, vBody.ids, vBody.read)})
