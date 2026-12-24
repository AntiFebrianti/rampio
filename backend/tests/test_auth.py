from datetime import timedelta

import pytest

from core.timeutil import now_utc
from services.auth import auth_service
from services.auth.invite_service import make_invite
from tests.conftest import sPASS

sUSERS = "MYDFMESH_MSTUSERS"


def code(pResp) -> str:
    return pResp.json()["Data"]["Code"]


def test_new_account_must_be_approved(vDb, fnRegister, fnClient, vAdmin, fnProject):
    iProject = fnProject("MYF")
    assert fnRegister("sari").status_code == 200
    vClient = fnClient()
    vResp = vClient.post("/api/auth/login", json={"identity": "sari", "password": sPASS})
    assert (vResp.status_code, code(vResp)) == (403, "ACCOUNT_PENDING")
    # Status akun tidak dibocorkan bila password salah
    vResp = vClient.post("/api/auth/login", json={"identity": "sari", "password": "Salah-123"})
    assert (vResp.status_code, code(vResp)) == (401, "LOGIN_FAILED")

    vSari = next(v for v in vAdmin.get("/api/users").json()["Data"] if v["Username"] == "sari")
    assert vSari["Status"] == "PENDING"
    vAdmin.put(f"/api/users/{vSari['UserId']}/access", json={"changes": {iProject: "EDIT"}})
    vResp = vClient.post("/api/auth/login", json={"identity": "SARI@example.com", "password": sPASS})
    assert vResp.json()["Data"]["User"]["Role"] == "MEMBER"
    assert "VPASSHASH" not in vResp.text and "$2b$" not in vAdmin.get("/api/users").text


def test_register_cannot_choose_role(vDb, fnClient):
    fnClient().post("/api/auth/register", json={
        "key": make_invite(vDb, {"IUSERID": 0})["Key"], "username": "nakal", "displayName": "Nakal", "email": "n@example.com", "password": sPASS,
        "role": "ADMIN", "VROLE": "ADMIN", "status": "ACTIVE"})
    vUser = vDb[sUSERS].find_one({"VUSERNAME": "nakal"})
    assert (vUser["VROLE"], vUser["VSTATUS"]) == ("MEMBER", "PENDING")


@pytest.mark.parametrize("sPassword,sCode", [
    ("Ab-1", "PW_LENGTH"), ("abcdefgh-", "PW_LETTER_NUMBER"), ("abcdefg12", "PW_SYMBOL"),
    ("abcde 12-", "PW_CHARS"), ("budi-12345", "PW_WEAK"), ("aaaa-12345", "PW_WEAK"),
])
def test_weak_password(fnRegister, sPassword, sCode):
    vResp = fnRegister("budi", sPassword)
    assert vResp.status_code == 422
    assert sCode in vResp.json()["Data"]["Errors"]


def test_duplicate_and_queue_limit(vDb, fnRegister, monkeypatch):
    assert fnRegister("budi").status_code == 200
    assert code(fnRegister("budi")) == "USERNAME_TAKEN"
    monkeypatch.setattr(auth_service, "nMAX_PENDING", 1)
    assert code(fnRegister("wati")) == "REG_FULL"


def test_lock_after_five_wrong(vDb, vAdmin, fnClient):
    vClient = fnClient()
    for _ in range(4):
        assert vClient.post("/api/auth/login", json={"identity": "admin1", "password": "Salah-123"}).status_code == 401
    assert code(vClient.post("/api/auth/login", json={"identity": "admin1", "password": "Salah-123"})) == "LOGIN_LOCKED"
    assert vClient.post("/api/auth/login", json={"identity": "admin1", "password": sPASS}).status_code == 423
    vDb[sUSERS].update_one({"VUSERNAME": "admin1"}, {"$set": {"DLOCKUNTIL": now_utc() - timedelta(seconds=1)}})
    assert vClient.post("/api/auth/login", json={"identity": "admin1", "password": sPASS}).status_code == 200


def test_password_change_ends_other_sessions(vAdmin, fnLogin):
    vOther = fnLogin("admin1")
    vResp = vAdmin.put("/api/auth/password", json={"oldPassword": sPASS, "newPassword": "Teh-Manis_88"})
    assert vResp.status_code == 200
    assert vAdmin.get("/api/auth/status").json()["Data"]["State"] == "ACTIVE"
    assert vOther.get("/api/auth/status").json()["Data"]["State"] == "OUT"
    assert code(vOther.get("/api/projects")) == "NOT_SIGNED_IN"


def test_logout_and_csrf(vAdmin):
    assert vAdmin.post("/api/auth/logout", headers={"X-DFM-Client": ""}).status_code == 403
    assert vAdmin.post("/api/auth/logout").status_code == 200
    assert vAdmin.get("/api/projects").status_code == 401


def test_session_is_renewed_while_used(vAdmin, monkeypatch):
    from core import auth_deps
    monkeypatch.setattr(auth_deps, "nRENEW_AFTER_SECONDS", -1)
    assert "DFM_SESSION" in vAdmin.get("/api/auth/status", headers={"X-DFM-Active": "1"}).headers.get("set-cookie", "")
    assert "set-cookie" not in vAdmin.get("/api/auth/status").headers  # pengambilan data berkala tidak memperpanjang


def test_idle_session_ends(vAdmin, monkeypatch):
    from core import security
    fnNow = security.now_utc
    for nMinutes, nCode in ((59, 200), (60, 401)):
        monkeypatch.setattr(security, "now_utc", lambda n=nMinutes: fnNow() + timedelta(minutes=n))
        assert vAdmin.get("/api/projects").status_code == nCode


def test_prefs_and_language(vAdmin):
    vResp = vAdmin.put("/api/auth/prefs", json={"theme": "DARK", "lang": "EN"})
    assert vResp.json()["Data"]["Theme"] == "DARK"
    vResp = vAdmin.get("/api/projects/999", headers={"X-DFM-Lang": "EN"})
    assert vResp.json()["Message"] == "Project not found"


def test_register_needs_invite(vDb, vAdmin, fnProject, fnMember, fnClient):
    vForm = {"username": "budi", "displayName": "Budi", "email": "budi@example.com", "password": sPASS}
    _, vSari = fnMember("sari", fnProject("ONE"))
    assert code(vSari.post("/api/users/invite")) == "ADMIN_ONLY" and fnClient().post("/api/users/invite").status_code == 401
    assert fnClient().post("/api/auth/register", json=vForm).status_code == 422
    assert code(fnClient().post("/api/auth/register", json={**vForm, "key": "salah"})) == "INVITE_INVALID"
    sKey = vAdmin.post("/api/users/invite").json()["Data"]["Key"]
    assert sKey not in str(list(vDb["MYDFMESH_MSTCONFIGS"].find({})))  # yang disimpan hanya sidiknya
    assert fnClient().post("/api/auth/invite/check", json={"key": sKey}).status_code == 200
    # Isian ditolak: undangannya masih bisa dipakai. Setelah berhasil: tidak bisa lagi.
    assert fnClient().post("/api/auth/register", json={**vForm, "key": sKey, "username": "sari"}).status_code == 409
    assert fnClient().post("/api/auth/register", json={**vForm, "key": sKey}).status_code == 200
    assert vDb[sUSERS].find_one({"VUSERNAME": "budi"})["VSTATUS"] == "PENDING"
    assert code(fnClient().post("/api/auth/register", json={**vForm, "key": sKey, "username": "wati", "email": "w@example.com"})) == "INVITE_INVALID"
    # Kedaluwarsa
    sOld = vAdmin.post("/api/users/invite").json()["Data"]["Key"]
    vDb["MYDFMESH_MSTCONFIGS"].update_many({"VCONFCD": {"$regex": "^INVITE_"}}, {"$set": {"DEXPIRES": now_utc()}})
    assert code(fnClient().post("/api/auth/invite/check", json={"key": sOld})) == "INVITE_INVALID"
