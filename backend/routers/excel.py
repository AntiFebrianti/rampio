# =========================
# ENDPOINT EXCEL: export satu log / satu project, template, dan import (baca -> periksa -> simpan)
# =========================
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from core.auth_deps import get_project, get_project_edit, get_user
from core.body import raw_body
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.excel import export_service, import_service
from services.excel.reader import nMAX_BYTES, nMAX_ROWS, read_file
from services.log.log_service import find_log
from services.record.kinds import kind_of

router = APIRouter(prefix="/api/projects/{iProject}", tags=["excel"])
sXLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ExportIn(BaseModel):
    rowIds: list[int] = Field([], max_length=20_000)


class RowIn(BaseModel):
    No: int
    Cells: dict[str, str] = Field(max_length=80)


class ImportIn(BaseModel):
    rows: list[RowIn] = Field(max_length=nMAX_ROWS)
    defaults: dict[str, str] = Field({}, max_length=60)
    pairs: dict[str, dict[str, str]] = Field({}, max_length=60)
    force: list[int] = Field([], max_length=nMAX_ROWS)


def _file(pFile: tuple[str, bytes]) -> Response:
    # filename* dibaca semua browser, dan aman untuk nama log berhuruf bukan Latin
    return Response(pFile[1], media_type=sXLSX, headers={"Content-Disposition": f"attachment; filename=\"export.xlsx\"; filename*=UTF-8''{quote(pFile[0])}"})


def get_log(sLog: str, vProject: dict = Depends(get_project)) -> dict:
    return find_log(get_db(), vProject["IPROJID"], sLog)


@router.get("/export")
def export_project(vProject: dict = Depends(get_project), vUser: dict = Depends(get_user)):
    return _file(export_service.export_project(get_db(), vUser, vProject))


@router.post("/records/{sLog}/export")
def export_log(vBody: ExportIn, vProject: dict = Depends(get_project), vLog: dict = Depends(get_log), vUser: dict = Depends(get_user)):
    return _file(export_service.export_log(get_db(), vUser, vProject, vLog, vBody.rowIds))


@router.get("/records/{sLog}/template")
def template(vProject: dict = Depends(get_project), vLog: dict = Depends(get_log)):
    return _file(export_service.template(get_db(), vProject, vLog))


read_body = raw_body(nMAX_BYTES, "XLS_BIG")


@router.post("/records/{sLog}/import/read")
def import_read(sheet: str = Query("", max_length=60), header: int = Query(0, ge=0), vProject: dict = Depends(get_project_edit),
                vLog: dict = Depends(get_log), aData: bytes = Depends(read_body)):
    return res(1, tr("OK"), read_file(kind_of(vLog), aData, sheet, header))


@router.post("/records/{sLog}/import/check")
def import_check(vBody: ImportIn, vProject: dict = Depends(get_project_edit), vLog: dict = Depends(get_log)):
    return res(1, tr("OK"), import_service.check(get_db(), vProject, vLog, kind_of(vLog), [v.model_dump() for v in vBody.rows],
                                                    vBody.defaults, vBody.pairs))


@router.post("/records/{sLog}/import/save")
def import_save(vBody: ImportIn, vProject: dict = Depends(get_project_edit), vLog: dict = Depends(get_log), vUser: dict = Depends(get_user)):
    return res(1, tr("OK"), import_service.save(get_db(), vUser, vProject, vLog, kind_of(vLog), [v.model_dump() for v in vBody.rows],
                                                   vBody.defaults, vBody.pairs, vBody.force))
