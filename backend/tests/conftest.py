# =========================
# TES memakai database tiruan di memori (mongomock), jadi tidak menyentuh Atlas sama sekali.
# Dari folder backend:  python -m pytest -q
# Untuk MongoDB sungguhan (isinya DIKOSONGKAN): isi TEST_MONGODB_URI, hanya memakai database DVMYDFM.
# =========================
import os

import mongomock
import pytest

sURI = os.environ.get("TEST_MONGODB_URI", "")
os.environ.update({
    "MONGODB_URI": sURI or "mongodb://localhost", "MONGODB_DB": "DVMYDFM", "APP_ENV": "development",
    "JWT_SECRET_KEY": "x" * 40, "FRONTEND_ORIGIN": "http://localhost:5200",
    "CLOUDINARY_URL": "", "IMAGE_STORE_URL": "", "BACKUP_STORE_URL": "", "BACKUP_KEY": "",  # tes tidak pernah menyentuh penyimpanan sungguhan
})

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from core import database, once  # noqa: E402
from routers import auth  # noqa: E402
from scripts.init_db import setup_collections  # noqa: E402
from services.auth.auth_service import create_user  # noqa: E402
from services.auth.invite_service import make_invite  # noqa: E402

# mongomock belum mengenal parameter sort milik pymongo terbaru
_fnReplace = mongomock.collection.BulkOperationBuilder.add_replace
mongomock.collection.BulkOperationBuilder.add_replace = lambda self, *a, sort=None, **k: _fnReplace(self, *a, **k)

sPASS = "Kopi-Susu_77"
once.nMINUTES = 0  # tes memanggil cron berkali-kali; batasnya diuji di test_audit.py
auth.nSAME_SECONDS = 0


@pytest.fixture()
def vDb():
    if not sURI:
        database._vClient = mongomock.MongoClient(tz_aware=True)
    vDatabase = database.get_db()
    assert vDatabase.name == "DVMYDFM"
    for sName in vDatabase.list_collection_names():
        vDatabase.drop_collection(sName)
    assert setup_collections(vDatabase)
    return vDatabase


@pytest.fixture()
def fnClient(vDb):
    """Satu client = satu browser (cookie terpisah)."""
    return lambda: TestClient(app, headers={"X-DFM-Client": "web"})


@pytest.fixture()
def fnLogin(fnClient):
    def _login(pIdentity: str, pPassword: str = sPASS):
        vClient = fnClient()
        vResp = vClient.post("/api/auth/login", json={"identity": pIdentity, "password": pPassword})
        assert vResp.status_code == 200, vResp.text
        return vClient
    return _login


@pytest.fixture()
def vAdmin(vDb, fnLogin):
    create_user(vDb, "admin1", "Admin Satu", "admin@example.com", sPASS, "ID", "ADMIN", "ACTIVE")
    return fnLogin("admin1")


@pytest.fixture()
def fnRegister(vDb, fnClient):
    def _register(pUsername: str, pPassword: str = sPASS):
        return fnClient().post("/api/auth/register", json={
            "key": make_invite(vDb, {"IUSERID": 0})["Key"], "username": pUsername, "displayName": pUsername.title(), "email": f"{pUsername}@example.com", "password": pPassword})
    return _register


@pytest.fixture()
def fnProject(vAdmin):
    def _project(pCode: str, pMonths: int = 6) -> int:
        vResp = vAdmin.post("/api/projects", json={"name": f"Project {pCode}", "code": pCode, "keepMonths": pMonths})
        assert vResp.status_code == 200, vResp.text
        return vResp.json()["Data"]["ProjectId"]
    return _project


@pytest.fixture()
def fnMember(vDb, vAdmin, fnRegister, fnLogin):
    """Daftar -> disetujui untuk project tertentu -> masuk."""
    def _member(pUsername: str, *pProjects: int, pAccess: str = "EDIT"):
        assert fnRegister(pUsername).status_code == 200
        iUser = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": pUsername})["IUSERID"]
        vResp = vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {i: pAccess for i in pProjects}})
        assert vResp.status_code == 200, vResp.text
        return iUser, fnLogin(pUsername)
    return _member
