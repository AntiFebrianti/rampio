# =========================
# TES RISK & ISSUE (log khusus untuk hal yang ditunggu dari client) dan CATATAN PROGRESS HARIAN
# =========================
from datetime import datetime, timezone

import pytest
from bson import BSON

from core.database import sCOL_DAILY
from scripts import backup, restore
from services.plan import plan_daily
from tests.test_plan_logs import fnToday, vSit  # noqa: F401
from tests.test_records import code, data, edit, fnAdd  # noqa: F401


@pytest.fixture()
def vRisk(vAdmin, fnProject):
    iOne = fnProject("ONE")
    aLogs = data(vAdmin.post(f"/api/projects/{iOne}/logs/risk"))
    return iOne, next(v for v in aLogs if v["Type"] == "RISK")


def risk(pClient, pProject, **p):
    return pClient.post(f"/api/projects/{pProject}/records/RSK", json={"values": {"RiskType": "Issue", "Title": "Data harga 2027", **p}})


def test_risk_log(vRisk, vAdmin, fnMember):
    iOne, vLog = vRisk
    _, vSari = fnMember("sari", iOne)
    _, vView = fnMember("lihat", iOne, pAccess="VIEW")
    assert vView.post(f"/api/projects/{iOne}/logs/risk").status_code == 403
    assert len(data(vSari.post(f"/api/projects/{iOne}/logs/risk"))) == 2  # tidak pernah dibuat dua kali
    assert (vLog["Code"], vLog["IsTest"], vLog["Required"]) == ("RSK", False, ["RiskType", "Title", "Status"])
    assert "Application" in vLog["Hidden"] and "Impact" not in vLog["Hidden"]
    v = data(risk(vSari, iOne, AssignedParty="Client", TargetDate="2027-01-05", Impact="UAT mundur"))["Row"]
    assert v["Id"] == "ONE-RSK-0001" and v["Status"] == "OPEN" and v["RaisedDate"] and v["Impact"] == "UAT mundur"
    assert data(risk(vSari, iOne, RiskType="Open Item", Status="MONITORED"))["Row"]["RiskType"] == "Open Item"
    assert "RaisedParty" not in vLog["Hidden"] and "RaisedBy" in vLog["Hidden"]
    assert code(risk(vSari, iOne, Status="PASSED")) == "REC_CHOICE" and code(risk(vSari, iOne, Title="")) == "REC_REQUIRED"
    # Ditutup tanpa perbaikan dan retest
    vDone = data(vSari.put(f"/api/projects/{iOne}/records/RSK/{v['RowId']}", json={"changes": {"Status": "CLOSED"}, "base": {"Status": "OPEN"}}))["Row"]
    assert vDone["EndDate"] and not vDone["RetestBy"] and not vDone["FixedDate"]
    vOpen = data(vSari.put(f"/api/projects/{iOne}/records/RSK/{v['RowId']}", json={"changes": {"Status": "IN PROGRESS"}, "base": {"Status": "CLOSED"}}))["Row"]
    assert vOpen["EndDate"] == ""
    # Field bisa diganti nama, disembunyikan, dan ditambah
    vNew = data(vAdmin.put(f"/api/projects/{iOne}/logs/RSK/fields", json={"labels": {"Impact": "Dampak"}, "hidden": [*vLog["Hidden"], "Remarks"], "custom": [{"Label": "Biaya", "Type": "NUMBER"}]}))
    vNow = next(x for x in vNew if x["Code"] == "RSK")
    assert vNow["Labels"] == {"Impact": "Dampak"} and vNow["Custom"][0]["Label"] == "Biaya" and "Remarks" in vNow["Hidden"]
    assert vAdmin.post(f"/api/projects/{iOne}/records/RSK/export", json={"rowIds": []}).status_code == 200
    assert vAdmin.get(f"/api/projects/{iOne}/export").status_code == 200


def test_risk_stays_internal(vRisk, vAdmin):
    iOne, _ = vRisk
    assert code(vAdmin.post(f"/api/projects/{iOne}/links", json={"label": "Client", "access": "VIEW", "logs": ["RSK"]})) == "LINK_LOGS"
    assert data(vAdmin.post(f"/api/projects/{iOne}/links", json={"label": "Client", "access": "VIEW", "logs": ["RSK", "SIT"]}))[-1]["Logs"] == ["SIT"]
    assert code(vAdmin.post(f"/api/projects/{iOne}/logs", json={"name": "X", "code": "XX", "type": "RISK"})) == "INVALID_REQUEST"


def test_daily_record(vSit, vAdmin, vDb, fnAdd, monkeypatch, tmp_path):  # noqa: F811
    iOne, sUrl, v = vSit
    fnNight = lambda s, h=1: monkeypatch.setattr(plan_daily, "now_utc", lambda: datetime.fromisoformat(f"{s}T{h:02}:30:00+07:00").astimezone(timezone.utc))
    fnRun = lambda: vAdmin.get("/api/cron/daily")
    r = [fnAdd(iOne, Title=f"T{n}")["Row"] for n in range(2)]
    data(edit(vAdmin, iOne, r[0], Status="PASSED"))
    fnNight("2027-01-13")
    assert fnRun().json()["Data"] is None
    vDay = plan_daily.progress_at(vDb, iOne, "2027-01-12")
    assert vDay["Day"] == "2027-01-12" and vDay["Phases"][v["SIT"]] == 50 and vDay["Progress"] == data(vAdmin.get(sUrl))["Summary"]["Progress"]
    # Dipanggil siang hari, atau dua kali: catatan lama tidak berubah
    data(edit(vAdmin, iOne, r[1], Status="PASSED"))
    fnRun()
    fnNight("2027-01-14", 13)
    fnRun()
    assert vDb[sCOL_DAILY].count_documents({}) == 1 and plan_daily.progress_at(vDb, iOne, "2027-01-12")["Phases"][v["SIT"]] == 50
    fnNight("2027-01-15")
    fnRun()
    assert plan_daily.progress_at(vDb, iOne, "2027-01-14")["Phases"][v["SIT"]] == 99
    assert plan_daily.progress_at(vDb, iOne, "2027-01-13")["Day"] == "2027-01-12"  # malam yang terlewat memakai catatan terakhir
    assert plan_daily.progress_at(vDb, iOne, "2027-01-01") is None
    vRow = vDb[sCOL_DAILY].find_one({})
    assert len(BSON.encode(vRow)) < 250
    # Ikut dicadangkan dan dikembalikan
    vPath, _ = backup.write_backup(vDb, tmp_path)
    restore.restore_project(vDb, vPath, "ONE")
    assert vDb[sCOL_DAILY].count_documents({"IPROJID": iOne}) == 2
