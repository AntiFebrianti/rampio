# =========================
# TES TIMELINE: hari kerja, tiga cara hitung persen, pergeseran, bentrok dua user, dan hak akses
# =========================
import random
from datetime import date, timedelta

import pytest

from scripts import backup, restore
from services.plan.workdays import Calendar
from services.plan import plan_acts, plan_common, plan_service
from tests.test_records import code, data, fnAdd  # noqa: F401

aFIRST = [{"name": "Requirement", "days": 3}, {"name": "Development", "days": 5}, {"name": "UAT", "days": 2}]


@pytest.fixture()
def fnToday(monkeypatch):
    return lambda s: [monkeypatch.setattr(m, "today", lambda: s) for m in (plan_service, plan_common, plan_acts)]


def settings(**p) -> dict:
    return {"client": "PT Contoh", "clientLabel": "CTH", "start": "2027-01-04", "end": "2027-01-29", "workdays": [0, 1, 2, 3, 4],
            "holidays": [{"from": "2027-01-06", "to": "2027-01-06", "name": "Libur"}], "method": "AVERAGE", "phases": aFIRST, **p}


def act(pName: str, pStart: str, pEnd: str, **p) -> dict:
    return {"name": pName, "start": pStart, "end": pEnd, **p}


@pytest.fixture()
def vPlan(vAdmin, fnProject, fnToday):
    fnToday("2027-01-04")
    iOne = fnProject("ONE")
    sUrl = f"/api/projects/{iOne}/plan"
    return iOne, sUrl, data(vAdmin.put(f"{sUrl}/settings", json=settings()))


def test_calendar_matches_plain_counting():
    vRand = random.Random(7)
    for _ in range(300):
        aDays = sorted(vRand.sample(range(7), vRand.randint(1, 7)))
        dOff = date(2027, 1, 1) + timedelta(days=vRand.randint(0, 60))
        dOffTo = dOff + timedelta(days=vRand.randint(0, 12))
        vCal = Calendar({"AWORKDAYS": aDays, "AHOLIDAYS": [{"DFROM": dOff.isoformat(), "DTO": dOffTo.isoformat()}]})
        aAll = [date(2026, 12, 1) + timedelta(days=n) for n in range(400)]
        aWork = [d for d in aAll if d.weekday() in aDays and not dOff <= d <= dOffTo]
        dFrom, nDays = date(2027, 1, 1) + timedelta(days=vRand.randint(0, 40)), vRand.randint(1, 20)
        aLater = [d for d in aWork if d >= dFrom]
        dTo = vCal.finish(dFrom, nDays)
        assert dTo == aLater[nDays - 1] and vCal.count(dFrom, dTo) == nDays and vCal.snap(dFrom) == aLater[0]
        assert vCal.move(aLater[0], nDays) == aLater[nDays]
        assert vCal.move(aLater[nDays], -nDays) == aLater[0]
        dMoved, dEnd = vCal.move_range(aLater[0], dTo, 3)
        assert dMoved == aLater[3] and vCal.count(dMoved, dEnd) == nDays


def test_first_plan(vPlan, vAdmin):
    _, sUrl, v = vPlan
    # Rabu 6 Januari libur, jadi 3 hari kerja selesai Kamis, dan fase berikutnya mulai Jumat
    assert [(p["Name"], p["Start"], p["End"], p["Days"]) for p in v["Phases"]] == [
        ("Requirement", "2027-01-04", "2027-01-07", 3), ("Development", "2027-01-08", "2027-01-14", 5), ("UAT", "2027-01-15", "2027-01-18", 2)]
    assert v["Summary"] | {"Milestone": None} == {
        "Progress": 0, "Planned": 0, "Current": ["Requirement"], "DaysLeft": 19, "Total": 3, "Done": 0, "Late": 0, "Milestone": None, "LastDate": "2027-01-18", "OverEnd": False}
    assert v["Settings"]["Holidays"] == [{"From": "2027-01-06", "To": "2027-01-06", "Name": "Libur"}] and v["Settings"]["ClientLabel"] == "CTH"
    assert code(vAdmin.put(f"{sUrl}/settings", json=settings())) == "PLAN_CHANGED"  # ver 0 = seolah belum pernah dibuat
    v = data(vAdmin.put(f"{sUrl}/settings", json=settings(end="2027-01-15", ver=1)))
    assert v["Summary"]["OverEnd"] and len(v["Phases"]) == 3  # fase awal tidak dibuat dua kali


def test_settings_are_checked(vAdmin, fnProject):
    sUrl = f"/api/projects/{fnProject('ONE')}/plan"
    assert data(vAdmin.get(sUrl))["Settings"] is None
    assert code(vAdmin.post(f"{sUrl}/phases", json=act("A", "2027-01-04", "2027-01-05"))) == "PLAN_NONE"
    for vBad, sCode in (({"end": "2027-01-01"}, "PLAN_DATES"), ({"end": "2047-01-01"}, "PLAN_LONG"), ({"workdays": []}, "PLAN_WORKDAYS"), ({"workdays": [9]}, "PLAN_WORKDAYS"),
                        ({"clientLabel": "A/B"}, "PLAN_LABEL"), ({"holidays": [{"from": "2027-01-01", "to": "2027-06-01"}]}, "PLAN_HOLIDAY"),
                        ({"phases": [{"name": " ", "days": 1}]}, "PLAN_NAME")):
        assert code(vAdmin.put(f"{sUrl}/settings", json=settings(**vBad))) == sCode, vBad
    assert vAdmin.put(f"{sUrl}/settings", json=settings(phases=[{"name": "A", "days": 0}])).status_code == 422
    assert data(vAdmin.get(sUrl))["Settings"] is None


def test_progress_methods(vPlan, vAdmin, fnToday):
    _, sUrl, v = vPlan
    iReq, iDev, iUat = (p["PhaseId"] for p in v["Phases"])
    data(vAdmin.post(f"{sUrl}/phases/{iReq}/activities", json=act("Pendek", "2027-01-04", "2027-01-04", progress=100)))
    data(vAdmin.post(f"{sUrl}/phases/{iReq}/activities", json=act("Panjang", "2027-01-05", "2027-01-08", progress=50)))  # 3 hari kerja
    v = data(vAdmin.post(f"{sUrl}/phases/{iReq}/activities", json=act("Tanda tangan", "2027-01-07", "2027-01-09", milestone=True, progress=60)))
    vMile = v["Phases"][0]["Activities"][-1]
    assert (vMile["End"], vMile["Progress"], vMile["Milestone"]) == ("2027-01-07", 0, True)  # milestone satu hari, selesai atau belum
    assert v["Phases"][0]["Activities"][1]["Outside"] and not v["Phases"][0]["Activities"][0]["Outside"]
    assert v["Summary"]["Milestone"] == {"Name": "Tanda tangan", "Date": "2027-01-07", "Late": False}
    # AVERAGE: (100 + 50 + 0 + 0) / 4 = 37,5 dibulatkan ke bawah. Milestone tidak ikut.
    assert (v["Phases"][0]["Progress"], v["Summary"]["Progress"]) == (75, 37)
    # DAYS: fase (1*100 + 3*50) / 4 = 62,5. Project: 62,5 * 3 hari / (3 + 5 + 2) = 18,75, berapa pun jumlah aktivitasnya
    v = data(vAdmin.put(f"{sUrl}/settings", json=settings(method="DAYS", ver=1)))
    assert (v["Phases"][0]["Progress"], v["Summary"]["Progress"]) == (62, 18)
    # MANUAL: fase 75, 0, 0 dengan bobot 2, 1, 1
    data(vAdmin.put(f"{sUrl}/settings", json=settings(method="MANUAL", ver=2)))
    v = data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Requirement", "2027-01-04", "2027-01-07", weight=2, ver=1)))
    assert v["Summary"]["Progress"] == 37
    for i in (iReq, iDev, iUat):
        v = data(vAdmin.put(f"{sUrl}/phases/{i}", json=act("X", "2027-01-04", "2027-01-07", weight=0, ver=next(p["Ver"] for p in v["Phases"] if p["PhaseId"] == i))))
    assert v["Summary"]["Progress"] == 0  # semua bobot 0 tidak membuat error


def test_planned_and_late(vPlan, vAdmin, fnToday):
    _, sUrl, v = vPlan
    iReq = v["Phases"][0]["PhaseId"]
    # Kamis 7: sudah lewat 2 dari 3 hari kerja. Jumat 8: seharusnya selesai, jadi terlambat.
    for sDay, nPlan, sStatus in (("2027-01-04", 0, "PROGRESS"), ("2027-01-06", 66, "PROGRESS"), ("2027-01-07", 66, "PROGRESS"), ("2027-01-08", 100, "LATE"), ("2026-12-30", 0, "UPCOMING")):
        fnToday(sDay)
        p = data(vAdmin.get(sUrl))["Phases"][0]
        assert (p["Planned"], p["Status"]) == (nPlan, sStatus), sDay
    fnToday("2027-02-01")
    v = data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": iReq, "progress": 100}))
    assert v["Phases"][0]["Status"] == "DONE" and (v["Summary"]["Done"], v["Summary"]["Late"], v["Summary"]["DaysLeft"]) == (1, 2, -1)


def test_shift(vPlan, vAdmin):
    _, sUrl, v = vPlan
    iReq, iDev, iUat = (p["PhaseId"] for p in v["Phases"])
    data(vAdmin.post(f"{sUrl}/phases/{iDev}/activities", json=act("Selesai", "2027-01-08", "2027-01-08", progress=100)))
    data(vAdmin.post(f"{sUrl}/phases/{iDev}/activities", json=act("Belum", "2027-01-11", "2027-01-12")))
    # Tanpa menggeser fase berikutnya
    v = data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Requirement", "2027-01-04", "2027-01-11", ver=1)))
    assert [p["Start"] for p in v["Phases"]] == ["2027-01-04", "2027-01-08", "2027-01-15"]
    data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Requirement", "2027-01-04", "2027-01-07", ver=2)))
    # Mundur 2 hari kerja dan semua setelahnya ikut. Lamanya tetap, dan aktivitas yang sudah selesai tidak bergeser.
    v = data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Requirement", "2027-01-04", "2027-01-11", moveNext=True, ver=3)))
    assert [(p["Start"], p["End"], p["Days"]) for p in v["Phases"]] == [("2027-01-04", "2027-01-11", 5), ("2027-01-12", "2027-01-18", 5), ("2027-01-19", "2027-01-20", 2)]
    assert [(a["Name"], a["Start"], a["End"]) for a in v["Phases"][1]["Activities"]] == [("Selesai", "2027-01-08", "2027-01-08"), ("Belum", "2027-01-13", "2027-01-14")]
    # Dikembalikan: semuanya kembali seperti semula
    v = data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Requirement", "2027-01-04", "2027-01-07", moveNext=True, ver=4)))
    assert [(p["Start"], p["End"]) for p in v["Phases"]][1:] == [("2027-01-08", "2027-01-14"), ("2027-01-15", "2027-01-18")]
    # Fase yang sudah selesai tidak ikut bergeser
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": iUat, "progress": 100}))
    v = data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Requirement", "2027-01-04", "2027-01-11", moveNext=True, ver=5)))
    assert next(p for p in v["Phases"] if p["PhaseId"] == iUat)["Start"] == "2027-01-15"
    assert code(vAdmin.put(f"{sUrl}/progress", json={"phaseId": iDev, "progress": 10})) == "PLAN_FROM_ACTS"


def test_two_people(vPlan, vAdmin, fnMember):
    iOne, sUrl, v = vPlan
    _, vSari = fnMember("sari", iOne)
    iReq = v["Phases"][0]["PhaseId"]
    vAct = data(vAdmin.post(f"{sUrl}/phases/{iReq}/activities", json=act("A", "2027-01-04", "2027-01-05", pic="Budi")))["Phases"][0]["Activities"][0]
    sAct = f"{sUrl}/phases/{iReq}/activities/{vAct['ActId']}"
    data(vSari.put(sAct, json=act("A dari Sari", "2027-01-04", "2027-01-05", pic="Budi", ver=1)))
    assert code(vAdmin.put(sAct, json=act("A dari Admin", "2027-01-04", "2027-01-05", ver=1))) == "PLAN_CHANGED"
    # Kemajuan tidak membuat form yang sedang dibuka orang lain ditolak, dan fase bisa diubah bersamaan dengan aktivitasnya
    data(vSari.put(f"{sUrl}/progress", json={"phaseId": iReq, "actId": vAct["ActId"], "progress": 40}))
    v = data(vAdmin.put(f"{sUrl}/phases/{iReq}", json=act("Analisa", "2027-01-04", "2027-01-07", ver=1)))
    assert (v["Phases"][0]["Name"], v["Phases"][0]["Activities"][0]["Name"], v["Phases"][0]["Activities"][0]["Progress"]) == ("Analisa", "A dari Sari", 40)
    data(vAdmin.delete(sAct))
    assert code(vSari.put(sAct, json=act("A", "2027-01-04", "2027-01-05", ver=2))) == "PLAN_MISSING" == code(vSari.delete(sAct))


def test_access(vPlan, vAdmin, fnMember):
    iOne, sUrl, v = vPlan
    iReq = v["Phases"][0]["PhaseId"]
    _, vView = fnMember("lihat", iOne, pAccess="VIEW")
    _, vEdit = fnMember("isi", iOne, pAccess="EDIT")
    vAct, vPhase = act("A", "2027-01-04", "2027-01-05"), {**act("P", "2027-01-04", "2027-01-05"), "ver": 1}
    assert data(vView.get(sUrl))["Summary"]
    for fnRun in (lambda c: c.post(f"{sUrl}/phases/{iReq}/activities", json=vAct), lambda c: c.put(f"{sUrl}/progress", json={"phaseId": iReq, "progress": 5})):
        assert fnRun(vView).status_code == 403
    data(vEdit.put(f"{sUrl}/progress", json={"phaseId": iReq, "progress": 5}))
    data(vEdit.post(f"{sUrl}/phases/{iReq}/activities", json=vAct))
    for fnRun in (lambda c: c.put(f"{sUrl}/phases/{iReq}", json=vPhase), lambda c: c.post(f"{sUrl}/phases", json=vPhase), lambda c: c.delete(f"{sUrl}/phases/{iReq}"),
                  lambda c: c.put(f"{sUrl}/settings", json=settings(ver=1))):
        assert fnRun(vEdit).status_code == 403


def test_pic_follows_master_and_history(vPlan, vAdmin, vDb):
    iOne, sUrl, v = vPlan
    iReq = v["Phases"][0]["PhaseId"]
    v = data(vAdmin.post(f"{sUrl}/phases/{iReq}/activities", json=act("A", "2027-01-04", "2027-01-05", pic="budi, Sari, BUDI")))
    assert v["Phases"][0]["Activities"][0]["Pic"] == "budi, Sari"
    fnPics = lambda: {x["Value"]: x for x in data(vAdmin.get(f"/api/projects/{iOne}/master"))["Values"] if x["List"] == "PIC"}
    vBudi = fnPics()["budi"]
    assert vBudi["Used"] == 1 and code(vAdmin.delete(f"/api/projects/{iOne}/master/values/{vBudi['ValueId']}")) == "NODE_USED"
    data(vAdmin.put(f"/api/projects/{iOne}/master/values/{vBudi['ValueId']}", json={"name": "Budi S"}))
    assert data(vAdmin.get(sUrl))["Phases"][0]["Activities"][0]["Pic"] == "Budi S, Sari"
    aEdits = data(vAdmin.get(f"/api/projects/{iOne}/edits?item=Timeline&limit=50"))["Rows"]
    assert {"Project Dates", "Client", "Holidays", "Phase", "Activity"} <= {e["Field"] for e in aEdits}
    data(vAdmin.delete(f"{sUrl}/phases/{iReq}"))
    vLast = data(vAdmin.get(f"/api/projects/{iOne}/edits?item=Timeline&q=Requirement / A"))["Rows"][0]
    assert vLast["OldValue"].startswith("Requirement / A") and not vLast["NewValue"]


def test_backup_keeps_plan(vPlan, vAdmin, vDb, tmp_path):
    iOne, sUrl, v = vPlan
    data(vAdmin.post(f"{sUrl}/phases/{v['Phases'][0]['PhaseId']}/activities", json=act("A", "2027-01-04", "2027-01-05")))
    vBefore = data(vAdmin.get(sUrl))
    vPath, _ = backup.write_backup(vDb, tmp_path)
    data(vAdmin.delete(f"{sUrl}/phases/{v['Phases'][0]['PhaseId']}"))
    restore.restore_project(vDb, vPath, "ONE")
    assert data(vAdmin.get(sUrl)) == vBefore
