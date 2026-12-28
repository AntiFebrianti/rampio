# =========================
# TES LAPORAN BERKALA: angka periode yang sudah lewat, konsep, terkirim dan revisi, gambar, hak akses, cadangan
# =========================
import pytest

from core.database import sCOL_DAILY, sCOL_ISSUES, sCOL_LOGS, sCOL_REPIMGS, sCOL_REPORTS
from scripts import backup, restore
from scripts.migrate_logs import migrate
from services.plan import plan_acts, plan_common, plan_service
from services.record import date_rules
from services.record.kinds import sRISK, vDEFAULT_HIDDEN
from services.report import report_service
from tests.test_files import aPNG
from tests.test_plan_logs import fnToday, vSit  # noqa: F401
from tests.test_records import code, data, fnAdd  # noqa: F401
from tests.test_risk_daily import risk

vWEEK = {"type": "WEEKLY", "from": "2027-01-06", "to": "2027-01-12"}
sGET = "/data?type=WEEKLY&from=2027-01-06&to=2027-01-12"
aSLIDES = [[{"sKind": "rect", "x": 0, "y": 0, "w": 9, "h": 9, "fill": "#ffffff"}, {"sKind": "text", "x": 0, "y": 0, "w": 9, "h": 9, "s": "Weekly Report", "color": "#000000"}]]


def send(pClient, pUrl, pRev=0, **p):
    return pClient.post(f"{pUrl}/send", json={**vWEEK, "content": {}, "slides": aSLIDES, "name": "TPI-CTH-Weekly Report-20270113", "rev": pRev, **p})


@pytest.fixture()
def vRep(vSit, vAdmin, fnMember, monkeypatch):  # noqa: F811
    iOne, _, v = vSit
    fnDay = lambda s: [monkeypatch.setattr(m, "today", lambda: s) for m in (report_service, plan_service, plan_common, plan_acts, date_rules)]
    fnDay("2027-01-13")
    return iOne, f"/api/projects/{iOne}/reports", v, fnMember("sari", iOne)[1], fnMember("lihat", iOne, pAccess="VIEW")[1], fnDay


def test_period_uses_the_record_of_that_night(vRep, vAdmin, vDb):
    iOne, sUrl, v, _, _, fnDay = vRep
    vNow = data(vAdmin.get(sUrl + sGET))
    assert vNow["RecordDay"] == "" and vNow["Before"] is None and not vNow["NoRecord"] and vNow["Plan"]["Today"] == "2027-01-13"  # dibuat pada hari meeting
    fnDay("2027-02-20")
    vNone = data(vAdmin.get(sUrl + sGET))
    assert vNone["FirstRecord"] == "" and vNone["NoRecord"] and vNone["Plan"]["Today"] == "2027-02-20"  # tidak ada catatannya: persen dan rencana sama-sama hari ini
    for sDay, n in (("2027-01-05", 10), ("2027-01-11", 33), ("2027-01-30", 80)):
        vDb[sCOL_DAILY].insert_one({"VDAYCD": f"{iOne}-{sDay}", "IPROJID": iOne, "DDAY": sDay, "IDONE": n, "IPLAN": n + 7, "OPHASES": {str(v["SIT"]): n}})
    vOld = data(vAdmin.get(sUrl + sGET))
    vPhase = next(p for p in vOld["Plan"]["Phases"] if p["PhaseId"] == v["SIT"])
    assert (vOld["Before"], vOld["RecordDay"], vOld["NoRecord"]) == (10, "2027-01-11", False)
    assert (vOld["Plan"]["Summary"]["Progress"], vOld["Plan"]["Summary"]["Planned"], vPhase["Progress"], vOld["Plan"]["Today"]) == (33, 40, 33, "2027-01-13")
    vEarly = data(vAdmin.get(f"{sUrl}/data?type=WEEKLY&from=2026-12-01&to=2026-12-07"))
    assert vEarly["NoRecord"] and vEarly["FirstRecord"] == "2027-01-05"
    for s in ("type=WEEKLY&from=2027-01-12&to=2027-01-06", "type=HOURLY&from=2027-01-06&to=2027-01-12", "type=CUSTOM&from=2020-01-06&to=2027-01-12"):
        assert code(vAdmin.get(f"{sUrl}/data?{s}")) == "REP_PERIOD"


def test_risks_up_to_the_period(vRep, vAdmin, vDb):
    iOne, sUrl, *_ = vRep
    data(vAdmin.post(f"/api/projects/{iOne}/logs/risk"))
    data(risk(vAdmin, iOne, RaisedDate="2027-01-07", Impact="UAT mundur"))
    data(risk(vAdmin, iOne, RaisedDate="2027-01-13", RiskType="Open Item"))
    aRisks = data(vAdmin.get(sUrl + sGET))["Risks"]
    assert [(r["Title"], r["RiskType"], r["Impact"]) for r in aRisks] == [("Data harga 2027", "Issue", "UAT mundur")]
    # Ditutup di periode ini: tampil sebagai Closed. Periode sebelumnya masih terbuka, periode sesudahnya tidak tampil lagi
    vDb[sCOL_ISSUES].update_one({"IISSUEID": 1}, {"$set": {"VSTATUS": "CLOSED", "VENDDT": "2027-01-10"}})
    fnShow = lambda a, b: [(r["Status"], r["EndDate"]) for r in data(vAdmin.get(f"{sUrl}/data?type=CUSTOM&from={a}&to={b}"))["Risks"]]
    assert fnShow("2027-01-06", "2027-01-12") == [("CLOSED", "2027-01-10")] and fnShow("2027-01-06", "2027-01-09") == [("OPEN", "")]
    assert [s for s, _ in fnShow("2027-01-13", "2027-01-19")] == ["OPEN"]  # tinggal open item
    vDb[sCOL_ISSUES].update_one({"IISSUEID": 1}, {"$set": {"VSTATUS": "OPEN", "VENDDT": ""}})
    vLog = next(x for x in data(vAdmin.get(f"/api/projects/{iOne}/logs")) if x["Code"] == "RSK")
    data(vAdmin.put(f"/api/projects/{iOne}/logs/RSK/fields", json={"labels": {}, "hidden": [*vLog["Hidden"], "Impact"], "custom": []}))
    assert data(vAdmin.get(sUrl + sGET))["Risks"][0]["Impact"] == ""  # field yang disembunyikan tidak sampai ke laporan


def test_draft(vRep, vAdmin):
    _, sUrl, _, vSari, vView, _ = vRep
    vBody = {**vWEEK, "content": {"Summary": "Halo", "Options": {"Template": "PHOTO"}}}
    assert vView.put(f"{sUrl}/draft", json=vBody).status_code == 403
    assert data(vSari.put(f"{sUrl}/draft", json=vBody))["Ver"] == 1
    assert code(vAdmin.put(f"{sUrl}/draft", json=vBody)) == "REP_CHANGED"  # belum melihat konsep milik Sari
    assert data(vAdmin.put(f"{sUrl}/draft", json={**vBody, "ver": 1}))["Ver"] == 2
    assert code(vSari.put(f"{sUrl}/draft", json={**vBody, "ver": 1})) == "REP_CHANGED"
    v = data(vView.get(sUrl + sGET))
    assert (v["Content"]["Summary"], v["Ver"], v["DraftBy"]) == ("Halo", 2, "Admin Satu")
    assert data(vView.get(sUrl))["LastOptions"] == {"Template": "PHOTO"} and data(vView.get(sUrl))["Sent"] == []
    assert code(vAdmin.put(f"{sUrl}/draft", json={**vBody, "content": {"x": "a" * 210_000}, "ver": 2})) == "REP_SLIDES"


def test_sent_is_locked(vRep, vAdmin, vDb, tmp_path):
    iOne, sUrl, _, vSari, vView, _ = vRep
    assert send(vView, sUrl).status_code == 403
    assert [(x["Rev"], x["SentBy"]) for x in data(send(vSari, sUrl))["Sent"]] == [(0, "Sari")]
    assert code(send(vAdmin, sUrl)) == "REP_CHANGED"  # periode yang sama sudah dikirim orang lain
    vAll = data(send(vAdmin, sUrl, 1, name="TPI/../CTH-Rev 1<x>"))["Sent"]
    assert [x["Rev"] for x in vAll] == [1, 0] and vAll[0]["Name"] == "TPI..CTH-Rev 1x"
    vOld = data(vView.get(f"{sUrl}/sent/{vAll[1]['ReportId']}"))
    assert vOld["Slides"] == aSLIDES and [x["Rev"] for x in data(vView.get(sUrl + sGET))["Sent"]] == [0, 1]
    assert vAdmin.get(f"{sUrl}/sent/999").status_code == 404
    assert any(e["Field"] == "Sent" for e in data(vAdmin.get(f"/api/projects/{iOne}/edits"))["Rows"])
    vPath, _ = backup.write_backup(vDb, tmp_path)
    vDb[sCOL_REPORTS].delete_many({})
    restore.restore_project(vDb, vPath, "ONE")
    assert data(vView.get(f"{sUrl}/sent/{vAll[1]['ReportId']}"))["Slides"] == aSLIDES


@pytest.mark.parametrize("vBad", [
    {"sKind": "script", "x": 0}, {"sKind": "rect", "fill": "url(https://jahat.example)"}, {"sKind": "text", "s": "x" * 1001}, {"sKind": "image", "iImage": "http://x"},
    {"sKind": "image", "iImage": 999}, {"sKind": "path", "aPath": [["M", [1]]]}, "x"])
def test_only_known_shapes(vRep, vAdmin, vBad):
    assert code(send(vAdmin, vRep[1], slides=[[vBad]])) == "REP_SLIDES"


def test_reason_for_light(vRep, vAdmin):
    assert code(send(vAdmin, vRep[1], content={"Rag": "RED", "RagReason": " "})) == "REP_REASON"
    assert code(send(vAdmin, vRep[1], slides=[])) == "REP_SLIDES"


def test_images(vRep, vAdmin, vDb, fnMember, fnProject):
    iOne, sUrl, _, vSari, vView, _ = vRep
    fnUp = lambda c, sUse, aBody=aPNG: c.post(f"{sUrl}/images/{sUse}?width=300&height=80", content=aBody)
    _, vBoss = fnMember("boss", iOne, pAccess="MANAGE")
    assert fnUp(vSari, "CLIENT").status_code == 403 and code(fnUp(vBoss, "TEAM")) == "REP_SHARED" and code(vBoss.delete(f"{sUrl}/images/TEAM")) == "REP_SHARED"
    assert code(fnUp(vAdmin, "COVER_PHOTO", b"<svg/>")) == "REP_IMAGE" == code(fnUp(vAdmin, "COVER_PHOTO", aPNG + b"0" * 950_000)) and code(fnUp(vAdmin, "COVER")) == "INVALID_REQUEST" == code(fnUp(vAdmin, "COVER_LAIN"))
    iTeam, iOld = data(fnUp(vAdmin, "TEAM"))["TEAM"]["ImageId"], data(fnUp(vBoss, "CLIENT"))["CLIENT"]["ImageId"]
    r = vView.get(f"{sUrl}/images/{iOld}")
    assert r.content == aPNG and r.headers["content-type"] == "image/png" and "private" in r.headers["cache-control"]
    # Logo tim terlihat di semua project, logo client tidak
    iTwo = fnProject("TWO")
    sTwo = f"/api/projects/{iTwo}/reports"
    assert vAdmin.get(f"{sTwo}/images/{iTeam}").status_code == 200 and vAdmin.get(f"{sTwo}/images/{iOld}").status_code == 404
    # Foto per template juga satu untuk semua project, dan hanya Admin
    assert code(fnUp(vBoss, "COVER_MODERN")) == "REP_SHARED"
    iCover = data(fnUp(vAdmin, "COVER_MODERN"))["COVER_MODERN"]["ImageId"]
    vTwo = data(vAdmin.get(sTwo))["Images"]
    assert set(vTwo) == {"TEAM", "COVER_MODERN"} and vTwo["COVER_MODERN"]["ImageId"] == iCover
    data(vAdmin.delete(f"{sTwo}/images/COVER_MODERN"))
    assert "COVER_MODERN" not in data(vAdmin.get(sUrl))["Images"]
    aSlide = lambda i: [[{"sKind": "image", "x": 0, "y": 0, "w": 5, "h": 5, "iImage": i}]]
    assert code(vAdmin.post(f"{sTwo}/send", json={**vWEEK, "content": {}, "slides": aSlide(iOld), "name": "X", "rev": 0})) == "REP_SLIDES"
    # Logo di laporan yang sudah terkirim tetap ada setelah diganti; yang tidak pernah dipakai dibuang
    iSent = data(send(vAdmin, sUrl, slides=aSlide(iOld)))["Sent"][0]["ReportId"]
    iNew = data(fnUp(vBoss, "CLIENT"))["CLIENT"]["ImageId"]
    assert iNew != iOld and vView.get(f"{sUrl}/images/{iOld}").status_code == 200 and data(vView.get(f"{sUrl}/sent/{iSent}"))["Images"] == [iOld]
    assert "CLIENT" not in data(vBoss.delete(f"{sUrl}/images/CLIENT")) and vView.get(f"{sUrl}/images/{iNew}").status_code == 404
    assert vDb[sCOL_REPIMGS].count_documents({}) == 2


def test_meeting_day(vRep, vAdmin):
    _, sUrl, _, vSari, _, _ = vRep
    assert data(vAdmin.get(sUrl))["MeetingDay"] == 2
    assert vSari.put(f"{sUrl}/meeting", json={"day": 0}).status_code == 403
    assert data(vAdmin.put(f"{sUrl}/meeting", json={"day": 0}))["MeetingDay"] == 0 and data(vSari.get(sUrl))["MeetingDay"] == 0


def test_old_risk_log_shows_raised_by(vRep, vAdmin, vDb):
    iOne, *_ = vRep
    data(vAdmin.post(f"/api/projects/{iOne}/logs/risk"))
    vDb[sCOL_LOGS].update_one({"VTYPE": sRISK}, {"$push": {"AHIDDEN": "RaisedParty"}})
    migrate(vDb)
    assert vDb[sCOL_LOGS].find_one({"VTYPE": sRISK})["AHIDDEN"] == list(vDEFAULT_HIDDEN[sRISK])
    vDb[sCOL_LOGS].update_one({"VTYPE": sRISK}, {"$set": {"AHIDDEN": ["RaisedParty", "Impact"]}})
    migrate(vDb)
    assert vDb[sCOL_LOGS].find_one({"VTYPE": sRISK})["AHIDDEN"] == ["RaisedParty", "Impact"]  # yang sudah diatur sendiri tidak disentuh


def test_hidden_template(vRep, vAdmin):
    _, sUrl, _, vSari, vView, _ = vRep
    fnHide = lambda s, b=True, c=vAdmin: c.put(f"{sUrl}/templates", json={"template": s, "hide": b})
    vPhoto = {"Options": {"Template": "PHOTO"}}
    assert data(vView.get(sUrl))["Templates"] == ["MODERN", "PHOTO", "PLAIN"]
    vSent = data(send(vSari, sUrl, content=vPhoto))["Sent"][0]
    assert fnHide("PHOTO", c=vSari).status_code == 403
    assert data(fnHide("PHOTO")) == ["MODERN", "PLAIN"] == data(fnHide("PHOTO")) == data(vView.get(sUrl))["Templates"]
    # Periode lain: ditolak, juga untuk Admin. Yang terkirim tetap bisa dibuka dan diperbaiki dengan template aslinya
    vNext = {"from": "2027-01-13", "to": "2027-01-19"}
    for c in (vSari, vAdmin):
        assert code(send(c, sUrl, content=vPhoto, **vNext)) == "REP_TEMPLATE" == code(c.put(f"{sUrl}/draft", json={**vWEEK, **vNext, "content": vPhoto}))
    assert data(vView.get(f"{sUrl}/sent/{vSent['ReportId']}"))["Slides"] == aSLIDES and data(vView.get(sUrl + sGET))["SentTemplates"] == ["PHOTO"]
    assert data(vSari.put(f"{sUrl}/draft", json={**vWEEK, "content": vPhoto}))["Ver"] == 1 and send(vSari, sUrl, 1, content=vPhoto).status_code == 200
    data(fnHide("MODERN"))
    assert code(fnHide("PLAIN")) == "REP_LAST_TEMPLATE" and code(fnHide("XXX")) == "INVALID_REQUEST"
    assert data(fnHide("PHOTO", False)) == ["PHOTO", "PLAIN"] and send(vSari, sUrl, content=vPhoto, **vNext).status_code == 200
