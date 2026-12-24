# =========================
# FORMAT RESPONS STANDAR
# { "Status": 1|0, "Message": "...", "Data": ... }
# Datanya sudah berupa dict dan list biasa, jadi langsung ditulis sebagai JSON. jsonable_encoder bawaan FastAPI jauh lebih lambat untuk ribuan baris.
# =========================
import json
from datetime import date
from typing import Any

from fastapi.responses import JSONResponse


def _other(pValue):
    if isinstance(pValue, date):  # termasuk datetime
        return pValue.isoformat()
    if isinstance(pValue, (set, frozenset)):
        return list(pValue)
    raise TypeError(f"{type(pValue).__name__} tidak bisa dikirim sebagai JSON")


class _Json(JSONResponse):
    def render(self, content: Any) -> bytes:
        return json.dumps(content, ensure_ascii=False, allow_nan=False, separators=(",", ":"), default=_other).encode("utf-8")


def res(nStatus: int, sMessage: str, aData: Any = None, nHttp: int = 200) -> JSONResponse:
    return _Json({"Status": nStatus, "Message": sMessage, "Data": aData}, nHttp)
