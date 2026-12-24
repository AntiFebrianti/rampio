from datetime import datetime, timedelta, timezone

import pytest

from core.timeutil import now_utc
from services.project import edit_log
from tests.conftest import sPASS

sEDITS, sPROJECTS = "MYDFMESH_LOGEDITS", "MYDFMESH_MSTPROJECTS"


def code(pResp) -> str:
    return pResp.json()["Data"]["Code"]


def test_member_only_sees_own_projects(vDb, vAdmin, fnProject, fnMember):
    iOne, iTwo = fnProject("MYF"), fnProject("WED")
    iUser, vSari = fnMember("sari", iOne)
    assert [v["Code"] for v in vSari.get("/api/projects").json()["Data"]] == ["MYF"]
    assert vSari.get(f"/api/projects/{iOne}").status_code == 200
    # Project client lain: jawabannya sama persis dengan project yang tidak ada
    vHidden, vMissing = vSari.get(f"/api/projects/{iTwo}"), vSari.get("/api/projects/999")
    assert (vHidden.status_code, vHidden.json()) == (404, vMissing.json())
    assert vSari.get(f"/api/projects/{iTwo}/edits").status_code == 404

    # Pindah akses berlaku seketika tanpa masuk ulang
    vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "NONE", iTwo: "EDIT"}})
    assert [v["Code"] for v in vSari.get("/api/projects").json()["Data"]] == ["WED"]
    assert vSari.get(f"/api/projects/{iOne}").status_code == 404
    vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "VIEW"}})
    assert vDb["MYDFMESH_MSTMEMBERS"].count_documents({"IUSERID": iUser}) == 2


def test_member_cannot_do_admin_work(fnProject, fnMember):
    iProject = fnProject("MYF")
    iUser, vSari = fnMember("sari", iProject)
    for vResp in (
        vSari.get("/api/users"),
        vSari.put(f"/api/users/{iUser}/access", json={"changes": {iProject: "EDIT"}}),
        vSari.post(f"/api/users/{iUser}/reject"),
        vSari.post("/api/projects", json={"name": "X", "code": "XX"}),
        vSari.put(f"/api/projects/{iProject}", json={"name": "X", "keepMonths": 6}),
    ):
        assert (vResp.status_code, code(vResp)) == (403, "ADMIN_ONLY")


def test_reject_ends_session(vAdmin, fnProject, fnMember, fnClient):
    iUser, vSari = fnMember("sari", fnProject("MYF"))
    assert vAdmin.post(f"/api/users/{iUser}/reject").status_code == 200
    assert vSari.get("/api/projects").status_code == 401
    vResp = fnClient().post("/api/auth/login", json={"identity": "sari", "password": sPASS})
    assert code(vResp) == "ACCOUNT_CLOSED"


def test_admin_account_and_bad_access(vDb, vAdmin, fnProject, fnRegister):
    iAdmin = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": "admin1"})["IUSERID"]
    assert code(vAdmin.post(f"/api/users/{iAdmin}/reject")) == "USER_IS_ADMIN"
    fnRegister("budi")
    iBudi = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": "budi"})["IUSERID"]
    assert code(vAdmin.put(f"/api/users/{iBudi}/access", json={"changes": {}})) == "ACCESS_EMPTY"
    assert code(vAdmin.put(f"/api/users/{iBudi}/access", json={"changes": {99: "EDIT"}})) == "PROJECT_MISSING"
    assert vDb["MYDFMESH_MSTUSERS"].find_one({"IUSERID": iBudi})["VSTATUS"] == "PENDING"


@pytest.mark.parametrize("sCode,sError", [("m", "PROJECT_CODE"), ("1AB", "PROJECT_CODE"), ("TOOLONG", "PROJECT_CODE"), ("myf", "PROJECT_CODE_TAKEN")])
def test_project_code_rules(vAdmin, fnProject, sCode, sError):
    fnProject("MYF")
    assert code(vAdmin.post("/api/projects", json={"name": "A", "code": sCode})) == sError


def _old_edits(pDb, pProject: int, *pDays: int):
    for i, nDays in enumerate(pDays):
        pDb[sEDITS].insert_one({"IEDITID": -(pProject * 10 + i), "IPROJID": pProject, "DLOGDT": now_utc() - timedelta(days=nDays),
                                "IACTORID": 1, "VACTORNM": "Lama", "VVIA": "WEB", "VITEMID": "X", "VFIELD": "F", "VOLDVAL": "", "VNEWVAL": ""})


def test_default_history_is_six_months(vAdmin):
    vResp = vAdmin.post("/api/projects", json={"name": "A", "code": "AAA"})
    assert vResp.json()["Data"]["KeepMonths"] == 6


def test_shorter_history_needs_confirmation(vDb, vAdmin, fnProject):
    iOne, iTwo = fnProject("MYF", 12), fnProject("WED", 12)
    _old_edits(vDb, iOne, 300, 120, 10)
    _old_edits(vDb, iTwo, 300)
    vBody = {"name": "Project MYF", "keepMonths": 3}
    vResp = vAdmin.put(f"/api/projects/{iOne}", json=vBody)
    assert (vResp.status_code, code(vResp), vResp.json()["Data"]["Count"]) == (409, "KEEP_SHORTER", 2)
    assert vDb[sEDITS].count_documents({"IPROJID": iOne}) == 4  # belum ada yang dihapus

    assert vAdmin.put(f"/api/projects/{iOne}", json={**vBody, "confirm": True}).json()["Data"]["KeepMonths"] == 3
    assert vDb[sEDITS].count_documents({"IPROJID": iOne, "VACTORNM": "Lama"}) == 1
    assert vDb[sEDITS].count_documents({"IPROJID": iTwo}) == 2  # project lain tidak tersentuh
    vLast = vAdmin.get(f"/api/projects/{iOne}/edits").json()["Data"]["Rows"][0]
    assert (vLast["Field"], vLast["OldValue"], vLast["NewValue"], vLast["User"]) == ("History (Months)", "12", "3", "Admin Satu")
    assert code(vAdmin.put(f"/api/projects/{iOne}", json={"name": "A", "keepMonths": 5})) == "KEEP_INVALID"


def test_old_history_is_cleaned_once_a_day(vDb, vAdmin, fnProject):
    iProject = fnProject("MYF", 3)
    _old_edits(vDb, iProject, 200)
    vAdmin.get(f"/api/projects/{iProject}")
    assert vDb[sEDITS].count_documents({"VACTORNM": "Lama"}) == 1  # hari ini sudah dibersihkan
    vDb[sPROJECTS].update_one({"IPROJID": iProject}, {"$set": {"DPURGED": now_utc() - timedelta(days=2)}})
    vAdmin.get(f"/api/projects/{iProject}")
    assert vDb[sEDITS].count_documents({"VACTORNM": "Lama"}) == 0


def test_months_ago_at_month_end():
    dAug = datetime(2027, 8, 31, 10, tzinfo=timezone.utc)
    assert edit_log.months_ago(dAug, 6) == datetime(2027, 2, 28, 10, tzinfo=timezone.utc)
    assert edit_log.months_ago(dAug, 24).year == 2025
    assert edit_log.months_ago(datetime(2027, 1, 15, tzinfo=timezone.utc), 3).month == 10


def test_color(vAdmin, fnProject, fnMember):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    _, vSari = fnMember("sari", iOne, pAccess="MANAGE")
    colors = lambda c: {v["Code"]: v["Color"] for v in c.get("/api/projects").json()["Data"]}  # noqa: E731
    assert len(set(colors(vAdmin).values())) == 2  # project baru memakai warna yang belum dipakai
    sFirst, sUrl = colors(vAdmin)["ONE"], f"/api/projects/{iOne}/color"
    assert vSari.put(sUrl, json={"color": "#FFAA00"}).json()["Data"]["Color"] == "#ffaa00" == colors(vAdmin)["ONE"]
    for sBad in ("red", "#fff", "#gggggg", "url(x)", "#12345"):
        assert vSari.put(sUrl, json={"color": sBad}).status_code == 422
    assert vSari.put(f"/api/projects/{iTwo}/color", json={"color": "#ffaa00"}).status_code == 404
    aEdits = vAdmin.get(f"/api/projects/{iOne}/edits").json()["Data"]["Rows"]
    assert (aEdits[0]["Field"], aEdits[0]["OldValue"], aEdits[0]["NewValue"]) == ("Project Color", sFirst, "#ffaa00")
    assert vSari.put(sUrl, json={"color": ""}).json()["Data"]["Color"] == sFirst
