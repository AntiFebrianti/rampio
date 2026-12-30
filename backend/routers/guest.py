# =========================
# ENDPOINT CLIENT (/api/guest/{iLink}/...). Client TIDAK punya akses ke alamat lain:
# hanya yang ditulis di aOPEN yang dibuka, jadi fitur baru otomatis tertutup untuk client.
# =========================
from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from core.database import get_db
from core.guest import check_key, guest_cookie, session
from core.i18n import tr
from core.response import res
from routers import files, logs, master, records
from services.guest import link_service as svc

router = APIRouter(prefix="/api/guest/{iLink}", tags=["guest"])

sPROJECT, sRECORDS = "/api/projects/{iProject}", "/api/projects/{iProject}/records/{sLog}"
aOPEN = {
    ("GET", f"{sPROJECT}/logs"),
    ("GET", f"{sPROJECT}/master"),
    ("GET", sRECORDS),
    ("POST", sRECORDS),
    ("PUT", f"{sRECORDS}/{{iRow}}"),
    ("POST", f"{sRECORDS}/sync"),
    ("GET", f"{sRECORDS}/{{iRow}}/files"),
    ("POST", f"{sRECORDS}/{{iRow}}/files"),
    ("GET", f"{sRECORDS}/files/{{iFile}}"),
    ("DELETE", f"{sRECORDS}/files/{{iFile}}"),
}


class KeyIn(BaseModel):
    key: str = Field(max_length=60)


class JoinIn(KeyIn):
    name: str = Field(max_length=200)
    email: str = Field("", max_length=200)


@router.post("/open")
def open_link(iLink: int, vBody: KeyIn, vRequest: Request):
    """Name terisi = browser ini sudah pernah masuk lewat link ini."""
    vLink = check_key(iLink, vBody.key)
    sName, sEmail = session(vRequest, vLink) or (None, "")
    if sName:
        svc.touch(get_db(), vLink, sName, sEmail)
    return res(1, tr("OK"), svc.guest_res(get_db(), vLink, sName))


@router.post("/join")
def join_link(iLink: int, vBody: JoinIn):
    vLink = check_key(iLink, vBody.key)
    sName, sEmail = svc.join(get_db(), vLink, vBody.name, vBody.email)
    vResp = res(1, tr("OK"), svc.guest_res(get_db(), vLink, sName))
    vResp.set_cookie(**guest_cookie(vLink, sName, sEmail))
    return vResp


_aLeft = set(aOPEN)
for _vSource in (logs, master, records, files):
    for _vRoute in _vSource.router.routes:
        for _sMethod in _vRoute.methods:
            if (_sMethod, _vRoute.path) in aOPEN:
                router.add_api_route(_vRoute.path.removeprefix("/api"), _vRoute.endpoint, methods=[_sMethod])
                _aLeft.discard((_sMethod, _vRoute.path))
if _aLeft:
    raise RuntimeError(f"Endpoint client tidak ditemukan: {_aLeft}")
