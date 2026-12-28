# =========================
# TES HUBUNGAN FASE DAN LOG: persen dari hasil tes, 99% sampai ditutup, kunci setelah tanggal lewat, dan menyisipkan fase
# =========================
import pytest

from core.database import get_client
from scripts import go_online
from scripts.init_db import setup_collections
from services.plan import plan_acts, plan_common, plan_logs, plan_service
from tests.test_issues import add_issue, add_log
from tests.test_plan import act, settings
from tests.test_records import code, data, edit, fnAdd  # noqa: F401


@pytest.fixture()
def fnToday(monkeypatch):
    def _set(s):
        for m in (plan_service, plan_common, plan_acts, plan_logs):
            monkeypatch.setattr(m, "today", lambda: s)
    return _set


@pytest.fixture()
def vSit(vAdmin, fnProject, fnToday):
    """Project ONE: Development 4-8 Jan, SIT 11-15 Jan (log SIT), UAT 18-22 Jan (log UAT baru)."""
    fnToday("2027-01-12")
    iOne = fnProject("ONE")
    sUrl = f"/api/projects/{iOne}/plan"
    aRows = [{"name": "Development", "days": 5}, {"name": "SIT", "days": 5, "log": "SIT"}, {"name": "UAT", "days": 5, "log": "+UAT_INT"}]
    v = data(vAdmin.put(f"{sUrl}/settings", json=settings(holidays=[], phases=aRows)))
    return iOne, sUrl, {p["Name"]: p["PhaseId"] for p in v["Phases"]}


def phase(pPlan: dict, pName: str) -> dict:
    return next(p for p in pPlan["Phases"] if p["Name"] == pName)


def test_logs_are_made_and_linked(vSit, vAdmin):
    iOne, sUrl, v = vSit
    vPlan = data(vAdmin.get(sUrl))
    assert [[x["Code"] for x in p["Logs"]] for p in vPlan["Phases"]] == [[], ["SIT"], ["UAT"]] and vPlan["LooseLogs"] == []
    assert {x["Code"]: x["PhaseId"] for x in data(vAdmin.get(f"/api/projects/{iOne}/logs"))} == {"SIT": v["SIT"], "UAT": v["UAT"]}


def test_first_logs_are_checked_first(vAdmin, fnProject):
    sUrl = f"/api/projects/{fnProject('ONE')}/plan"
    for aLogs in (["SIT", "SIT"], ["+SIT", ""], ["XX", ""], ["+UAT_INT", "+UAT_INT"]):
        aRows = [{"name": f"F{n}", "days": 1, "log": s} for n, s in enumerate(aLogs)]
        assert code(vAdmin.put(f"{sUrl}/settings", json=settings(phases=aRows))) == "PLAN_LOG_TWICE", aLogs
    assert data(vAdmin.get(sUrl))["Settings"] is None


def test_project_starts_with_chosen_logs(vAdmin):
    for n, (aLogs, aWant) in enumerate((([], []), (["SIT"], ["SIT"]), (["UAT_EXT", "UAT_INT", "SIT"], ["SIT", "UAT", "ISS"]))):
        i = data(vAdmin.post("/api/projects", json={"name": "A", "code": f"AB{n}", "logs": aLogs}))["ProjectId"]
        assert [v["Code"] for v in data(vAdmin.get(f"/api/projects/{i}/logs"))] == aWant
    assert vAdmin.post("/api/projects", json={"name": "A", "code": "ZZ", "logs": ["UT"]}).status_code == 422


def test_progress_from_results(vSit, vAdmin, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    fnSit = lambda: phase(data(vAdmin.get(sUrl)), "SIT")
    # Log kosong: persen diisi sendiri
    assert fnSit()["Mode"] == "OWN" and phase(data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 30})), "SIT")["Progress"] == 30
    aRows = [fnAdd(iOne, Title=f"T{n}")["Row"] for n in range(3)]
    assert (fnSit()["Mode"], fnSit()["Progress"]) == ("LOG", 0)
    aRows[0] = data(edit(vAdmin, iOne, aRows[0], Status="PASSED"))["Row"]
    assert fnSit()["Progress"] == 33 and code(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 50})) == "PLAN_FROM_LOGS"
    for r in aRows[1:]:
        data(edit(vAdmin, iOne, r, Status="PASSED"))
    assert (fnSit()["Progress"], fnSit()["Closed"], fnSit()["Logs"][0]["Passed"]) == (99, None, 3)  # semua PASSED tetap harus dikonfirmasi
    vDone = phase(data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100})), "SIT")
    assert vDone["Progress"] == 100 and vDone["Closed"]["By"] == "Admin Satu" and not vDone["Locked"]
    # Waktunya masih ada: boleh ditambah, dan persennya turun menurut jumlahnya
    vNew = fnAdd(iOne, Title="Tambahan")["Row"]
    assert (fnSit()["Progress"], fnSit()["Closed"]) == (75, None)
    data(edit(vAdmin, iOne, vNew, Status="PASSED"))
    assert fnSit()["Progress"] == 99
    assert phase(data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100})), "SIT")["Progress"] == 100


def test_confirm_only_counts_after_the_end(vSit, vAdmin, fnToday, fnAdd):  # noqa: F811
    """Aturan Anti: selama masa fase mengikuti log, setelah lewat mengikuti konfirmasi."""
    iOne, sUrl, v = vSit
    fnSit = lambda: phase(data(vAdmin.get(sUrl)), "SIT")
    fnClose = lambda: vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100})
    aRows = [fnAdd(iOne, Title=f"T{n}")["Row"] for n in range(10)]
    for n in range(8):
        aRows[n] = data(edit(vAdmin, iOne, aRows[n], Status="PASSED"))["Row"]
    assert fnSit()["Progress"] == 80 and code(fnClose()) == "PLAN_NOT_PASSED"
    fnToday("2027-01-15")  # hari terakhir belum lewat
    assert code(fnClose()) == "PLAN_NOT_PASSED"
    fnToday("2027-01-16")
    assert (fnSit()["Progress"], fnSit()["Status"]) == (80, "LATE")  # belum dikonfirmasi: tetap dari log
    p = phase(data(fnClose()), "SIT")
    assert (p["Progress"], p["Status"], p["Locked"], p["Logs"][0]["Open"]) == (100, "DONE", True, 2)
    # Log yang diubah belakangan tidak lagi memengaruhi
    data(edit(vAdmin, iOne, aRows[0], Status="FAILED", Actual="x"))
    assert fnSit()["Progress"] == 100
    # Tanggal selesai dimundurkan: kembali mengikuti log, dan setelah lewat lagi harus dikonfirmasi lagi
    data(vAdmin.put(f"{sUrl}/phases/{v['SIT']}", json=act("SIT", "2027-01-11", "2027-01-20", ver=1)))
    assert fnSit()["Progress"] == 70
    fnToday("2027-01-21")
    assert (fnSit()["Progress"], fnSit()["Status"]) == (70, "LATE")


def test_confirmed_early_then_failed(vSit, vAdmin, fnToday, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    fnSit = lambda: phase(data(vAdmin.get(sUrl)), "SIT")["Progress"]
    a, b = (data(edit(vAdmin, iOne, fnAdd(iOne, Title=s)["Row"], Status="PASSED"))["Row"] for s in "AB")
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    assert fnSit() == 100
    data(edit(vAdmin, iOne, a, Status="FAILED", Actual="x"))
    assert fnSit() == 50
    fnToday("2027-02-01")  # konfirmasi lama dibuat sebelum gagal, jadi tidak berlaku diam-diam
    assert fnSit() == 50


def test_locked_after_the_end(vSit, vAdmin, fnToday, fnMember, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    _, vSari = fnMember("sari", iOne)
    vRow = fnAdd(iOne)["Row"]
    fnToday("2027-01-16")
    fnAdd(iOne, Title="Belum dikonfirmasi, jadi masih boleh")
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    sSit = f"/api/projects/{iOne}/records/SIT"
    vBody = {"values": {"Title": "Telat", "Steps": "1", "Expected": "2", "Application": "Telat App", "Module": "B", "Priority": "High"}}
    for c in (vSari, vAdmin):
        assert code(c.post(sSit, json=vBody)) == "LOG_DONE"
    assert next(x for x in data(vAdmin.get(f"/api/projects/{iOne}/logs")) if x["Code"] == "SIT")["Locked"]
    assert "Telat App" not in [x["Name"] for x in data(vAdmin.get(f"/api/projects/{iOne}/master"))["Nodes"]]  # yang ditolak tidak masuk Master
    data(edit(vSari, iOne, vRow, Status="PASSED"))  # hasil tes data lama tetap bisa diubah
    # Menurunkan persen dan membuka lagi hanya oleh Manage
    assert code(vSari.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 0})) == "PLAN_LOCKED"
    assert vSari.post(f"{sUrl}/phases/{v['SIT']}/reopen").status_code == 403
    vOpen = phase(data(vAdmin.post(f"{sUrl}/phases/{v['SIT']}/reopen")), "SIT")
    assert (vOpen["Progress"], vOpen["Reopened"], vOpen["Locked"]) == (50, True, False)
    assert code(vAdmin.post(f"{sUrl}/phases/{v['SIT']}/reopen")) == "PLAN_NOT_DONE"
    data(vSari.post(sSit, json=vBody))
    assert phase(data(vAdmin.get(sUrl)), "SIT")["Progress"] == 33
    data(vSari.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    assert code(vSari.post(sSit, json=vBody)) == "LOG_DONE"
    # Tanggal fase diperpanjang: otomatis terbuka
    data(vAdmin.put(f"{sUrl}/phases/{v['SIT']}", json=act("SIT", "2027-01-11", "2027-01-20", ver=1)))
    data(vSari.post(sSit, json=vBody))


def test_import_and_copy_are_locked(vSit, vAdmin, fnToday, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    vRow = fnAdd(iOne)["Row"]
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["UAT"], "progress": 100}))
    fnToday("2027-02-01")
    assert code(vAdmin.post(f"/api/projects/{iOne}/records/UAT/copy", json={"source": "SIT", "rowIds": [vRow["RowId"]]})) == "LOG_DONE"
    # Import yang berisi baris baru ditolak seluruhnya: baris lama di file yang sama juga tidak berubah
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    sSit = f"/api/projects/{iOne}/records/SIT"
    vOld, vNew = {"Id": vRow["Id"], "Title": "Berubah"}, {"Title": "Baru", "Steps": "1", "Expected": "2", "Application": "A", "Module": "B", "Priority": "High"}
    fnSave = lambda *a: vAdmin.post(f"{sSit}/import/save", json={"rows": [{"No": n + 2, "Cells": x} for n, x in enumerate(a)], "force": [2]})
    assert code(fnSave(vOld, vNew)) == "LOG_DONE" and data(vAdmin.get(sSit))["Rows"][0]["Title"] == vRow["Title"]
    assert data(fnSave(vOld))["Updated"] == 1  # hanya mengubah yang lama: boleh


def test_issue_log_does_not_change_progress(vSit, vAdmin, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    add_log(vAdmin, iOne, "CHK", "OTHER", "Checkpoint")
    data(vAdmin.put(f"{sUrl}/logs", json={"links": {"CHK": v["Development"]}}))
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["Development"], "progress": 60}))
    add_issue(vAdmin, iOne, "CHK")
    p = phase(data(vAdmin.get(sUrl)), "Development")
    assert (p["Mode"], p["Progress"], p["Logs"][0]["Open"], p["Logs"][0]["IsTest"]) == ("OWN", 60, 1, False)
    # Fase dengan log tes tidak pernah dihitung dari aktivitasnya, walaupun log-nya masih kosong
    data(vAdmin.post(f"{sUrl}/phases/{v['SIT']}/activities", json=act("Persiapan", "2027-01-11", "2027-01-11", progress=100)))
    p = phase(data(vAdmin.get(sUrl)), "SIT")
    assert (p["Mode"], p["Progress"], len(p["Activities"])) == ("OWN", 0, 1)
    fnAdd(iOne)
    p = phase(data(vAdmin.get(sUrl)), "SIT")
    assert (p["Mode"], p["Progress"]) == ("LOG", 0)


def test_insert_phase(vSit, vAdmin):
    iOne, sUrl, v = vSit
    fnDates = lambda p: {x["Name"]: (x["Start"], x["End"]) for x in p["Phases"]}
    vNew = {"name": "Checkpoint", "code": "chk", "type": "OTHER"}
    # Barengan dengan Development: tidak ada yang bergeser
    a = fnDates(data(vAdmin.post(f"{sUrl}/phases", json={**act("Training", "2027-01-04", "2027-01-05")})))
    assert a["SIT"] == ("2027-01-11", "2027-01-15")
    # Disisipkan setelah SIT selama 2 hari: UAT mundur 2 hari kerja, yang lain tetap
    vPlan = data(vAdmin.post(f"{sUrl}/phases", json={**act("Checkpoint", "2027-01-18", "2027-01-19"), "moveNext": True, "newLog": vNew}))
    a = fnDates(vPlan)
    assert a["UAT"] == ("2027-01-20", "2027-01-26") and a["SIT"] == ("2027-01-11", "2027-01-15") and a["Checkpoint"] == ("2027-01-18", "2027-01-19")
    assert [x["Code"] for x in phase(vPlan, "Checkpoint")["Logs"]] == ["CHK"]
    # Kode log sudah dipakai: tidak ada fase yang terlanjur dibuat atau bergeser
    assert code(vAdmin.post(f"{sUrl}/phases", json={**act("Lagi", "2027-01-20", "2027-01-21"), "moveNext": True, "newLog": vNew})) == "NODE_EXISTS"
    assert fnDates(data(vAdmin.get(sUrl))) == a


def test_links_change_and_phase_delete_keeps_log(vSit, vAdmin, fnToday, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    fnAdd(iOne)
    vPlan = data(vAdmin.put(f"{sUrl}/phases/{v['Development']}", json={**act("Development", "2027-01-04", "2027-01-08", ver=1), "logs": ["SIT"]}))
    assert [x["Code"] for x in phase(vPlan, "Development")["Logs"]] == ["SIT"] and not phase(vPlan, "SIT")["Logs"]
    vPlan = data(vAdmin.put(f"{sUrl}/phases/{v['Development']}", json=act("Dev", "2027-01-04", "2027-01-08", ver=2)))
    assert phase(vPlan, "Dev")["Logs"]  # logs tidak dikirim = tidak diubah
    vPlan = data(vAdmin.delete(f"{sUrl}/phases/{v['Development']}"))
    assert [x["Code"] for x in vPlan["LooseLogs"]] == ["SIT"] and len(data(vAdmin.get(f"/api/projects/{iOne}/records/SIT"))["Rows"]) == 1
    # Fase lain yang sudah lewat dan dikonfirmasi tetap 100% saat log berisi dihubungkan
    fnToday("2027-01-20")
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    assert phase(data(vAdmin.put(f"{sUrl}/logs", json={"links": {"SIT": v["SIT"]}})), "SIT")["Progress"] == 100
    assert code(vAdmin.put(f"{sUrl}/logs", json={"links": {"SIT": 999}})) == "PLAN_MISSING"
    assert code(vAdmin.put(f"{sUrl}/logs", json={"links": {"XX": 0}})) == "LOG_MISSING"


def test_copy_online_keeps_links(vSit, vAdmin, vDb, fnToday, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    fnAdd(iOne)
    fnToday("2027-01-20")
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    vOnline = get_client()["DBMYDFM"]
    setup_collections(vOnline)
    go_online.next_seq(vOnline, "SE_TXNPHASES", 50)  # nomor online berbeda dari laptop
    go_online.copy_data(vDb, vOnline, ["ONE"])
    vProject = {**vOnline["MYDFMESH_MSTPROJECTS"].find_one({}), "sAccess": "MANAGE"}
    a, b = plan_service.get_plan(vOnline, vProject), plan_service.get_plan(vDb, {**vDb["MYDFMESH_MSTPROJECTS"].find_one({}), "sAccess": "MANAGE"})
    fnBare = lambda p: [(x["Name"], x["Progress"], [y["Code"] for y in x["Logs"]]) for x in p["Phases"]]
    assert fnBare(a) == fnBare(b) and a["Phases"][0]["PhaseId"] > 50
    get_client().drop_database("DBMYDFM")


def test_reopen_follows_results(vSit, vAdmin, fnToday, fnMember, fnAdd):  # noqa: F811
    iOne, sUrl, v = vSit
    _, vSari = fnMember("sari", iOne)
    aRows = [fnAdd(iOne, Title=f"T{n}")["Row"] for n in range(6)]
    for r in aRows[:3]:
        data(edit(vAdmin, iOne, r, Status="PASSED"))
    fnToday("2027-01-20")
    data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100}))
    fnOpen = lambda c: c.post(f"{sUrl}/phases/{v['SIT']}/reopen")
    assert code(fnOpen(vSari)) == "PLAN_LOCKED"
    p = phase(data(fnOpen(vAdmin)), "SIT")
    assert (p["Progress"], p["Reopened"], p["Locked"]) == (50, True, False)
    fnAdd(iOne, Title="Boleh lagi")
    assert phase(data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 100})), "SIT")["Progress"] == 100


def test_groups(vSit, vAdmin):
    iOne, sUrl, v = vSit
    for s, a in (("SIT", ("2027-01-11", "2027-01-15")), ("UAT", ("2027-01-18", "2027-01-22"))):
        data(vAdmin.put(f"{sUrl}/phases/{v[s]}", json={**act(s, *a), "ver": 1, "group": " Testing "}))
    data(vAdmin.put(f"{sUrl}/settings", json=settings(holidays=[], method="DAYS", ver=1)))
    data(vAdmin.post(f"{sUrl}/phases", json=act("Training", "2027-01-12", "2027-01-13")))  # barengan, tetapi tidak memecah kelompok
    vPlan = data(vAdmin.put(f"{sUrl}/progress", json={"phaseId": v["SIT"], "progress": 60}))
    assert [(p["Name"], p["Group"]) for p in vPlan["Phases"]] == [("Development", ""), ("SIT", "Testing"), ("UAT", "Testing"), ("Training", "")]
    assert vPlan["Groups"] == [{"Name": "Testing", "Start": "2027-01-11", "End": "2027-01-22", "Progress": 30, "Status": "PROGRESS"}]
    assert vPlan["Summary"]["Progress"] == 17  # 60 * 5 / (5 + 5 + 5 + 2)
    vPlan = data(vAdmin.put(f"{sUrl}/phases/{v['UAT']}", json=act("UAT", "2027-01-18", "2027-01-22", ver=2)))
    assert phase(vPlan, "UAT")["Group"] == "Testing"  # tidak dikirim = tidak diubah


def test_templates(vSit, vAdmin, fnProject, fnMember, vDb):
    iOne, sUrl, v = vSit
    _, vSari = fnMember("sari", iOne, pAccess="MANAGE")
    _, vBudi = fnMember("budi", iOne, pAccess="EDIT")
    assert vBudi.get(f"{sUrl}/templates").status_code == 403
    vStd, = data(vSari.get(f"{sUrl}/templates"))
    assert [p["Name"] for p in vStd["Phases"] if p["Group"] == "Testing"] == ["SIT", "UAT"] and not vStd["Mine"]
    data(vAdmin.post(f"{sUrl}/phases/{v['Development']}/activities", json=act("Rahasia client", "2027-01-04", "2027-01-05", pic="Pak Client")))
    _, vNew = data(vAdmin.post(f"{sUrl}/templates", json={"name": "Paket kecil"}))
    assert vNew["Phases"] == [{"Group": "", "Name": "Development", "Days": 5, "LogType": ""}, {"Group": "", "Name": "SIT", "Days": 5, "LogType": "SIT"}, {"Group": "", "Name": "UAT", "Days": 5, "LogType": "UAT_INT"}]
    vRow = str(vDb["MYDFMESH_MSTCONFIGS"].find_one({"VNAME": "Paket kecil"}))
    assert not any(s in vRow for s in ("Rahasia", "Pak Client", "PT Contoh", "2027-01"))
    assert code(vSari.post(f"{sUrl}/templates", json={"name": "paket KECIL"})) == "NODE_EXISTS"
    assert vSari.delete(f"{sUrl}/templates/{vNew['Id']}").status_code == 403
    assert len(data(vAdmin.delete(f"{sUrl}/templates/{vNew['Id']}"))) == 1
    # Dipakai di project baru, dengan kelompoknya
    sTwo = f"/api/projects/{fnProject('TWO')}/plan"
    aRows = [{"name": p["Name"], "days": p["Days"], "group": p["Group"], "log": "SIT" if p["LogType"] == "SIT" else ""} for p in vStd["Phases"]]
    vPlan = data(vAdmin.put(f"{sTwo}/settings", json=settings(end="2027-06-30", phases=aRows)))
    assert [g["Name"] for g in vPlan["Groups"]] == ["Foundation", "Testing"] and len(vPlan["Phases"]) == 9


def test_undated_and_deliverables(vSit, vAdmin):
    iOne, sUrl, v = vSit
    sActs = f"{sUrl}/phases/{v['Development']}/activities"
    data(vAdmin.post(sActs, json={"name": "Server", "progress": 0, "doc": True, "sign": True}))
    vPlan = data(vAdmin.post(sActs, json=act("Module", "2027-01-05", "2027-01-08", progress=100)))
    a = phase(vPlan, "Development")["Activities"]
    assert [(x["Name"], x["Start"], x["Status"], x["Doc"], x["Sign"]) for x in a] == [("Module", "2027-01-05", "DONE", False, False), ("Server", "", "UPCOMING", True, True)]
    assert phase(vPlan, "Development")["Progress"] == 50 and phase(vPlan, "Development")["Planned"] == 50
    # Fase digeser: yang belum bertanggal tetap kosong. Setelah pasti, tanggalnya bisa diisi.
    vPlan = data(vAdmin.put(f"{sUrl}/phases/{v['Development']}", json=act("Development", "2027-01-06", "2027-01-12", ver=1)))
    assert phase(vPlan, "Development")["Activities"][-1]["Start"] == ""
    vPlan = data(vAdmin.put(f"{sActs}/1", json={**act("Server", "2027-01-07", "2027-01-08"), "ver": 1}))
    assert phase(vPlan, "Development")["Activities"][-1]["End"] == "2027-01-08"
    assert data(vAdmin.post(sActs, json={"name": "Go", "milestone": True}))["Summary"]["Milestone"] is None


def test_paste(vSit, vAdmin):
    iOne, sUrl, v = vSit
    aSend = [{**act("Development", "2027-01-04", "2027-01-08"), "activities": [act("Modul A", "2027-01-04", "2027-01-05", pic="Budi", progress=75), {"name": "Server"}]},
             {**act("Go-live", "2027-01-25", "2027-01-26"), "progress": 0, "activities": [act("BAST", "2027-01-26", "2027-01-26", milestone=True, sign=True)]}]
    vPlan = data(vAdmin.post(f"{sUrl}/paste", json={"phases": aSend}))
    assert vPlan["Pasted"] == {"Phases": 1, "Activities": 3, "Skipped": 0}
    assert [len(p["Activities"]) for p in vPlan["Phases"]] == [2, 0, 0, 1] and phase(vPlan, "Development")["PhaseId"] == v["Development"]
    # Ditempel lagi: tidak ada yang berganda atau berubah
    vAgain = data(vAdmin.post(f"{sUrl}/paste", json={"phases": [{**aSend[0], "start": "2027-03-01", "end": "2027-03-02"}, aSend[1]]}))
    assert vAgain["Pasted"] == {"Phases": 0, "Activities": 0, "Skipped": 3} and vAgain["Phases"] == vPlan["Phases"]
    # Satu baris salah: tidak ada yang tersimpan
    aBad = [{**act("Baru", "2027-02-01", "2027-02-02"), "activities": []}, {**act("Salah", "2027-02-05", "2027-02-01"), "activities": []}]
    assert code(vAdmin.post(f"{sUrl}/paste", json={"phases": aBad})) == "PLAN_DATES"
    assert len(data(vAdmin.get(sUrl))["Phases"]) == 4
    # Aktivitas baru tidak memakai nomor yang sama
    a = data(vAdmin.post(f"{sUrl}/phases/{phase(vPlan, 'Go-live')['PhaseId']}/activities", json=act("Migrasi", "2027-01-25", "2027-01-25")))
    assert sorted(x["ActId"] for x in phase(a, "Go-live")["Activities"]) == [1, 2]


def test_locked_activity_needs_manage(vSit, vAdmin, fnToday, fnMember):
    """Fase yang terkunci: Edit tidak bisa menurunkan, menambah, atau menghapus aktivitasnya."""
    iOne, sUrl, v = vSit
    _, vSari = fnMember("sari", iOne)
    sActs = f"{sUrl}/phases/{v['Development']}/activities"
    data(vSari.post(sActs, json=act("Modul", "2027-01-04", "2027-01-05", progress=100)))
    fnToday("2027-01-20")
    for vReply in (vSari.delete(f"{sActs}/1"), vSari.post(sActs, json=act("Lagi", "2027-01-04", "2027-01-05")), vSari.put(f"{sUrl}/progress", json={"phaseId": v["Development"], "actId": 1, "progress": 50})):
        assert code(vReply) == "PLAN_LOCKED"
    assert phase(data(vAdmin.delete(f"{sActs}/1")), "Development")["Activities"] == []
