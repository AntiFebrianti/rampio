# ENDPOINT PEMAKAIAN RUANG (/api/usage), khusus Admin
from fastapi import APIRouter, Depends

from core.auth_deps import get_admin
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.usage import usage_service as svc

router = APIRouter(prefix="/api/usage", tags=["usage"])


@router.get("")
def read(vAdmin: dict = Depends(get_admin)):
    return res(1, tr("OK"), svc.read(get_db()))
