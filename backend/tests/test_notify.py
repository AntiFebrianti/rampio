# =========================
# TES NOTIFIKASI, PEMAKAIAN RUANG, DAN MENGHAPUS HISTORY
# =========================
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from core import cloud
from core.database import sCOL_EDITS, sCOL_NOTIFS, sCOL_PHASES
from core.settings import get_settings
from core.timeutil import now_utc, today
from services.notify import notify_service
from services.usage import usage_service
from tests.test_guest import fnLink  # noqa: F401
from tests.test_issues import add_issue, add_log
from tests.test_plan_logs import fnToday, vSit  # noqa: F401
from tests.test_records import data, edit, fnAdd  # noqa: F401
from tests.test_risk_daily import risk

sURL = "/api/notifications"


def notes(pClient, pFilter="UNREAD", **p):
    return data(pClient.get(sURL, params={"filter": pFilter, "limit": 100, **p}))


def kinds(pClient, pFilter="UNREAD"):
    return [(v["Type"], v["Count"], v["Args"].get("Id") or v["Args"].get("User")) for v in notes(pClient, pFilter)["Rows"]]


@pytest.fixture()
def vTeam(vAdmin, fnProject, fnMember):
    iOne = fnProject("ONE")
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    aAll = {"admin": vAdmin, "edit": fnMember("isi", iOne)[1], "manage": fnMember("kelola", iOne, pAccess="MANAGE")[1], "view": fnMember("lihat", iOne, pAccess="VIEW")[1]}
    for c in aAll.values():
        c.put(f"{sURL}/read", json={})
    return iOne, aAll


# =========================
# AKUN
# =========================
def test_forgot_password(vDb, vAdmin, fnClient, fnMember, fnProject, fnLogin):
    iSari, _ = fnMember("sari", fnProject("ONE"))
    vAdmin.put(f"{sURL}/read", json={})
    aReplies = [fnClient().post("/api/auth/forgot", json={"identity": s}).json() for s in ("sari", "SARI@example.com", "tidak-ada", "sari")]
    assert all(v == aReplies[0] and v["Data"] is None for v in aReplies)  # tidak membocorkan akun mana yang ada
    vRow, = notes(vAdmin)["Rows"]
    assert (vRow["Type"], vRow["Args"]) == ("RESET", {"User": "Sari", "UserId": iSari})
    sKey = data(vAdmin.post(f"/api/users/{iSari}/reset-link"))["Key"]
    assert notes(vAdmin)["Unread"] == 1
    data(fnClient().post("/api/auth/reset", json={"key": sKey, "password": "Kopi-Susu_99"}))
    assert notes(vAdmin)["Unread"] == 0 and notes(vAdmin, "READ")["Rows"][0]["Type"] == "RESET"  # selesai sendiri
    fnClient().post("/api/auth/forgot", json={"identity": "admin1"})
    assert notes(vAdmin)["Unread"] == 0  # tidak kepada dirinya sendiri


def test_register(vDb, vAdmin, fnRegister):
    assert fnRegister("budi").status_code == 200 and fnRegister("lemah", "123").status_code == 422
    vRow, = notes(vAdmin)["Rows"]
    assert (vRow["Type"], vRow["Args"]["User"], vRow["Project"]) == ("REGISTER", "Budi", "")
    data(vAdmin.post(f"/api/users/{vRow['Args']['UserId']}/reject"))
    assert notes(vAdmin)["Unread"] == 0


# =========================
# DATA PROJECT
# =========================
def test_client_issue_reaches_the_team(vTeam, fnLink):  # noqa: F811
    iOne, c = vTeam
    _, vGuest, sGuest = fnLink(iOne, ["ISS"])
    for n in range(3):
        data(vGuest.post(f"{sGuest}/records/ISS", json={"values": {"Title": f"Salah {n}", "Description": "x", "Application": "Web"}}))
    for s in ("admin", "edit", "manage"):
        vRow, = notes(c[s])["Rows"]  # digabung selama belum dibaca
        assert (vRow["Type"], vRow["Count"], vRow["Args"]["Id"], vRow["Args"]["Log"], vRow["Project"]) == ("NEW", 3, "ONE-ISS-0003", "ISS", "ONE"), s
        assert "Client" in vRow["Args"]["User"] or "(" in vRow["Args"]["User"]
    assert notes(c["view"])["Total"] == 0
    c["edit"].put(f"{sURL}/read", json={"ids": [notes(c["edit"])["Rows"][0]["NotifId"]]})
    data(vGuest.post(f"{sGuest}/records/ISS", json={"values": {"Title": "Lagi", "Description": "x", "Application": "Web"}}))
    assert kinds(c["edit"]) == [("NEW", 1, "ONE-ISS-0004")] and kinds(c["manage"]) == [("NEW", 4, "ONE-ISS-0004")]


def test_only_what_matters(vTeam, fnAdd):  # noqa: F811
    """Skenario baru tidak dikabarkan, dan yang mengerjakan tidak dikabari pekerjaannya sendiri."""
    iOne, c = vTeam
    r = fnAdd(iOne)["Row"]
    assert kinds(c["edit"]) == []
    r = data(edit(c["admin"], iOne, r, Status="FAILED", Actual="x"))["Row"]
    assert kinds(c["edit"]) == kinds(c["manage"]) == [("FAILED", 1, r["Id"])] and kinds(c["admin"]) == kinds(c["view"]) == []
    for s in ("edit", "manage"):
        c[s].put(f"{sURL}/read", json={})
    r = data(edit(c["admin"], iOne, r, Actual="Lebih jelas"))["Row"]
    assert kinds(c["edit"]) == []  # tetap FAILED, hanya diperbaiki tulisannya
    r = data(edit(c["admin"], iOne, r, RetestStatus="DONE", Solution="x"))["Row"]
    r = data(edit(c["admin"], iOne, r, RetestStatus="REOPENED", RetestNote="Masih"))["Row"]
    assert kinds(c["edit"]) == [("REOPEN", 1, r["Id"])] and kinds(c["admin"]) == []
    v = fnAdd(iOne, Title="Kedua")["Row"]
    v = data(edit(c["edit"], iOne, v, Status="PASSED"))["Row"]
    data(edit(c["edit"], iOne, v, Status="FAILED", Actual="Rusak lagi"))
    assert kinds(c["admin"]) == [("FAILED", 1, v["Id"])]
    vNew = fnAdd(iOne, Title="Langsung gagal", Status="FAILED", Actual="x")["Row"]
    assert kinds(c["edit"])[0] == ("FAILED", 1, vNew["Id"])
    i = add_issue(c["edit"], iOne)
    i = data(edit(c["edit"], iOne, i, pKind="ISS", Status="DONE", Solution="x"))["Row"]
    data(edit(c["edit"], iOne, i, pKind="ISS", Status="REOPENED", RetestNote="x"))
    assert ("REOPEN", 1, i["Id"]) in kinds(c["admin"]) and ("NEW", 1, i["Id"]) in kinds(c["admin"])


def test_failure_never_blocks_saving(vTeam, monkeypatch):
    iOne, c = vTeam
    monkeypatch.setattr(notify_service, "next_seq", lambda *a: 1 / 0)
    assert add_issue(c["edit"], iOne)["Id"] == "ONE-ISS-0001"


def test_access_is_checked_when_reading(vDb, vTeam, vAdmin, fnMember, fnProject):
    iOne, c = vTeam
    add_issue(vAdmin, iOne)
    assert len(kinds(c["edit"])) == 1
    iUser = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": "isi"})["IUSERID"]
    data(vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "NONE"}}))
    assert notes(c["edit"], "ALL")["Total"] == 0 and data(c["edit"].get(f"{sURL}/count"))["Unread"] == 0
    # Notifikasi orang lain tidak bisa ditandai
    iTheirs = notes(c["manage"])["Rows"][0]["NotifId"]
    vAdmin.put(f"{sURL}/read", json={"ids": [iTheirs]})
    assert notes(c["manage"])["Unread"] == 1


def test_filter_and_pages(vTeam, vDb):
    _, c = vTeam
    notify_service._send(vDb, [1], "REGISTER", "x", {"User": "X", "UserId": 9})
    vAll = data(c["admin"].get(sURL))
    assert vAll["Total"] == 4 and len(vAll["Rows"]) == 3 and vAll["Unread"] == 1  # tiga pendaftaran di fixture, sudah dibaca
    assert len(notes(c["admin"], "ALL", offset=3, limit=3)["Rows"]) == 1 and notes(c["admin"], "READ")["Total"] == 3
    iNew = notes(c["admin"])["Rows"][0]["NotifId"]
    assert data(c["admin"].put(f"{sURL}/read", json={"ids": [iNew]}))["Unread"] == 0
    assert data(c["admin"].put(f"{sURL}/read", json={"ids": [iNew], "read": False}))["Unread"] == 1


def test_daily_reminders(vDb, vSit, vAdmin, fnAdd, monkeypatch):  # noqa: F811
    iOne, _, v = vSit
    sYesterday = (date.fromisoformat(today()) - timedelta(days=1)).isoformat()
    data(vAdmin.post(f"/api/projects/{iOne}/logs/risk"))
    for s, sStatus in (("A", "OPEN"), ("B", "OPEN"), ("C", "CLOSED")):
        data(risk(vAdmin, iOne, Title=s, RaisedDate=sYesterday, TargetDate=sYesterday, Status=sStatus))
    fnAdd(iOne)
    vDb[sCOL_PHASES].update_one({"IPHASEID": v["SIT"]}, {"$set": {"DSTART": "2020-01-01", "DEND": sYesterday}})
    vDb[sCOL_NOTIFS].delete_many({})
    for _ in range(2):  # dipanggil dua kali tetap satu
        assert vAdmin.get("/api/cron/daily").status_code == 200
    assert sorted(kinds(vAdmin)) == [("DUE", 2, "ONE-RSK-0001"), ("LATE", 1, None)]
    vAdmin.put(f"{sURL}/read", json={})
    vAdmin.get("/api/cron/daily")
    assert notes(vAdmin)["Unread"] == 0
    vDb[sCOL_NOTIFS].update_many({}, {"$set": {"DCREATED": now_utc() - timedelta(days=31)}})
    monkeypatch.setattr(notify_service, "today", lambda: "2020-06-01")
    vAdmin.get("/api/cron/daily")
    assert vDb[sCOL_NOTIFS].count_documents({}) == 0


# =========================
# PEMAKAIAN RUANG
# =========================
vREPLY = {"plan": "Free", "credits": {"usage": 16.5, "limit": 25, "used_percent": 66}, "storage": {"usage": 5 * 1024**3, "credits_usage": 5}, "bandwidth": {"usage": 100, "credits_usage": 0.1},
          "transformations": {"usage": 12, "credits_usage": 0.01}, "resources": 40}


def test_usage(vTeam, monkeypatch):
    iOne, c = vTeam
    add_issue(c["admin"], iOne)
    v = data(c["admin"].get("/api/usage"))
    assert v["Cloudinary"] == {"State": "NONE"} and v["Mongo"]["State"] in ("ON", "OFF")
    vOne = next(p for p in v["Projects"] if p["Code"] == "ONE")
    assert (vOne["Rows"], vOne["Pictures"], vOne["Trash"]) == (1, 0, False) and vOne["Edits"] > 0
    monkeypatch.setattr(get_settings(), "CLOUDINARY_URL", "cloudinary://123456789012345:Rahasia-x_1@awan")
    aCalls = []
    monkeypatch.setattr(cloud, "http", lambda *a, **k: aCalls.append(a) or (200, json.dumps(vREPLY).encode()))
    vResp = c["admin"].get("/api/usage")
    vCloud = data(vResp)["Cloudinary"]
    assert (vCloud["State"], vCloud["Percent"], vCloud["Level"], vCloud["Resources"]) == ("ON", 66.0, "YELLOW", 40) and "Rahasia" not in vResp.text
    assert aCalls[0][1] == "https://api.cloudinary.com/v1_1/awan/usage"
    for nStatus, aBody in ((401, b"{}"), (0, b""), (200, b"bukan json"), (200, b"[]")):
        monkeypatch.setattr(cloud, "http", lambda *a, x=(nStatus, aBody), **k: x)
        assert data(c["admin"].get("/api/usage"))["Cloudinary"] == {"State": "OFF"}


def test_usage_size_and_levels(vDb, vAdmin, monkeypatch):
    class Db:
        name = "DBMYDFM"

        def command(self, pName, pWhat=None):
            return {"dataSize": 200 * 1024**2, "indexSize": 10 * 1024**2} if pName == "dbStats" else {"size": 1024**2, "totalIndexSize": 1024**2}
    vFake = type("C", (), {"list_database_names": lambda s: ["admin", "local", "DBMYDFM", "LAIN"], "__getitem__": lambda s, n: Db()})()
    monkeypatch.setattr(usage_service, "get_client", lambda: vFake)
    v = usage_service.mongo(Db())
    assert (v["Used"], v["Percent"], v["Level"]) == (420 * 1024**2, 82.0, "RED")
    assert sum(p["Size"] for p in v["Parts"]) == v["Used"] and v["Parts"][-1] == {"Key": "DATABASE", "Name": "LAIN", "Size": 210 * 1024**2}
    assert [usage_service.level(n) for n in (0, 59.9, 60, 79.9, 80, 130)] == ["GREEN", "GREEN", "YELLOW", "YELLOW", "RED", "RED"]
    monkeypatch.setattr(usage_service, "mongo", lambda p: v)
    for _ in range(2):
        usage_service.warn(vDb)
    vRow, = notes(vAdmin)["Rows"]
    assert (vRow["Type"], vRow["Args"]) == ("STORAGE", {"Title": "MongoDB", "Percent": 82})


# =========================
# HISTORY
# =========================
def test_clear_history(vDb, vTeam):
    iOne, c = vTeam
    sUrl = f"/api/projects/{iOne}/edits/clear"
    vDb[sCOL_EDITS].update_many({"IPROJID": iOne}, {"$set": {"DLOGDT": datetime(2026, 1, 9, 18, tzinfo=timezone.utc)}})  # 10 Jan pukul 01.00 WIB
    nAll = vDb[sCOL_EDITS].count_documents({"IPROJID": iOne})
    assert c["manage"].post(sUrl, json={"before": "2026-02-01"}).status_code == 403
    assert data(c["admin"].post(sUrl, json={"before": "2026-01-10", "confirm": True}))["Count"] == 0  # tanggalnya sendiri tidak ikut
    vDb[sCOL_EDITS].delete_many({"VITEMID": "History"})
    assert data(c["admin"].post(sUrl, json={"before": "2026-01-11"}))["Count"] == nAll == vDb[sCOL_EDITS].count_documents({"IPROJID": iOne})  # baru dihitung
    assert data(c["admin"].post(sUrl, json={"before": "2026-01-11", "confirm": True}))["Count"] == nAll
    vLeft, = data(c["admin"].get(f"/api/projects/{iOne}/edits"))["Rows"]
    assert (vLeft["Id"], vLeft["Field"], vLeft["User"]) == ("History", "Deleted", "Admin Satu") and "2026-01-11" in vLeft["OldValue"]
