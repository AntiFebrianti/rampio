# =========================
# ENDPOINT MASTER (/api/projects/{iProject}/master). Semua perubahan membalas isi Master terbaru.
# Tambah = akses Edit. Ubah nama, gabung, hapus = akses Manage, karena berdampak ke banyak data.
# =========================
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from core.auth_deps import get_project, get_project_edit, get_project_manage, get_user
from core.database import get_db
from core.i18n import tr
from core.response import res
from services.master import node_service, value_service

router = APIRouter(prefix="/api/projects/{iProject}/master", tags=["master"])


class NodeIn(BaseModel):
    parentId: int = 0
    level: int
    name: str = Field(max_length=200)


class ValueIn(BaseModel):
    list: Literal["PIC", "PARTY", "SOURCE", "CATEGORY", "ROOTCAUSE", "RESOLUTION", "CHANNEL"]
    name: str = Field(max_length=200)


class RenameIn(BaseModel):
    name: str = Field(max_length=200)
    merge: bool = False


def _master(pProject: dict):
    return res(1, tr("OK"), value_service.get_master(get_db(), pProject))


@router.get("")
def get_master(vProject: dict = Depends(get_project)):
    return _master(vProject)


@router.post("/nodes")
def add_node(vBody: NodeIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    node_service.add_node(get_db(), vUser, vProject, vBody.parentId, vBody.level, vBody.name)
    return _master(vProject)


@router.put("/nodes/{iNode}")
def rename_node(iNode: int, vBody: RenameIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    node_service.rename_node(get_db(), vUser, vProject, iNode, vBody.name, vBody.merge)
    return _master(vProject)


@router.delete("/nodes/{iNode}")
def delete_node(iNode: int, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    node_service.delete_node(get_db(), vUser, vProject, iNode)
    return _master(vProject)


@router.post("/values")
def add_value(vBody: ValueIn, vProject: dict = Depends(get_project_edit), vUser: dict = Depends(get_user)):
    value_service.add_value(get_db(), vUser, vProject, vBody.list, vBody.name)
    return _master(vProject)


@router.put("/values/{iValue}")
def rename_value(iValue: int, vBody: RenameIn, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    value_service.rename_value(get_db(), vUser, vProject, iValue, vBody.name, vBody.merge)
    return _master(vProject)


@router.delete("/values/{iValue}")
def delete_value(iValue: int, vProject: dict = Depends(get_project_manage), vUser: dict = Depends(get_user)):
    value_service.delete_value(get_db(), vUser, vProject, iValue)
    return _master(vProject)
