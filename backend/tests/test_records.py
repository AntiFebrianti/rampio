# =========================
# TES SIT & UAT, MASTER, SALIN KE UAT, DAN KERJA BERSAMA
# =========================
from datetime import datetime, timedelta, timezone

import pytest


def code(pResp) -> str:
    return pResp.json()["Data"]["Code"]


def data(pResp):
    assert pResp.status_code == 200, pResp.text
    return pResp.json()["Data"]


def scn(**pMore) -> dict:
    return {"Title": "Login", "Application": "Web", "Module": "Account", "TestType": "Positive", "Priority": "High",
            "Expected": "Masuk", "Steps": "1. Buka", **pMore}


@pytest.fixture()
def fnAdd(vAdmin):
    def _add(pProject: int, pKind: str = "SIT", pClient=None, **pMore) -> dict:
        if pKind != "SIT":
            vAdmin.post(f"/api/projects/{pProject}/logs", json={"name": pKind, "code": pKind, "type": "UAT_INT"})
        return data((pClient or vAdmin).post(f"/api/projects/{pProject}/records/{pKind}", json={"values": scn(**pMore)}))
    return _add


def edit(pClient, pProject, pRow, pBase=None, pKind="SIT", **pChanges):
    vBase = pBase if pBase is not None else {s: pRow[s] for s in pChanges}
    return pClient.put(f"/api/projects/{pProject}/records/{pKind}/{pRow['RowId']}", json={"changes": pChanges, "base": vBase})


def test_ids_per_project_and_never_reused(vAdmin, fnProject, fnAdd):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    aRows = [fnAdd(iOne)["Row"], fnAdd(iOne)["Row"], fnAdd(iTwo)["Row"], fnAdd(iOne, "UAT")["Row"]]
    assert [v["Id"] for v in aRows] == ["ONE-SIT-0001", "ONE-SIT-0002", "TWO-SIT-0001", "ONE-UAT-0001"]
    data(vAdmin.delete(f"/api/projects/{iOne}/records/SIT/{aRows[1]['RowId']}"))
    assert fnAdd(iOne)["Row"]["Id"] == "ONE-SIT-0003"
    vList = data(vAdmin.get(f"/api/projects/{iOne}/records/SIT"))
    assert [v["Id"] for v in vList["Rows"]] == ["ONE-SIT-0001", "ONE-SIT-0003"] and vList["Next"] is None


def test_access_levels(vAdmin, fnProject, fnMember, fnAdd):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    iUser, vSari = fnMember("sari", iOne)
    vRow = fnAdd(iOne)["Row"]
    vMine = fnAdd(iOne, pClient=vSari)["Row"]
    sUrl = f"/api/projects/{iOne}"
    # Project lain: semua alamat menjawab 404
    for vResp in (vSari.get(f"/api/projects/{iTwo}/records/SIT"), vSari.get(f"/api/projects/{iTwo}/master"),
                  vSari.post(f"/api/projects/{iTwo}/records/SIT", json={"values": scn()})):
        assert vResp.status_code == 404
    # Baris project lain tidak bisa disentuh lewat alamat project sendiri
    vOther = fnAdd(iTwo)["Row"]
    assert edit(vSari, iOne, vOther, Title="x").status_code == 404
    assert vSari.delete(f"{sUrl}/records/SIT/{vOther['RowId']}").status_code == 404
    # Edit: mengisi semua, menghapus hanya buatan sendiri, tidak boleh mengubah nama Master
    data(edit(vSari, iOne, vRow, Title="Login 2"))
    assert code(vSari.delete(f"{sUrl}/records/SIT/{vRow['RowId']}")) == "REC_DELETE"
    data(vSari.delete(f"{sUrl}/records/SIT/{vMine['RowId']}"))
    iNode = data(vSari.get(f"{sUrl}/master"))["Nodes"][0]["NodeId"]
    assert code(vSari.put(f"{sUrl}/master/nodes/{iNode}", json={"name": "X"})) == "MANAGE_ONLY"
    # View: tidak bisa mengubah apa pun
    data(vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "VIEW"}}))
    assert len(data(vSari.get(f"{sUrl}/records/SIT"))["Rows"]) == 1
    for vResp in (edit(vSari, iOne, vRow, Title="x"), vSari.post(f"{sUrl}/records/SIT", json={"values": scn()}),
                  vSari.delete(f"{sUrl}/records/SIT/{vRow['RowId']}"), vSari.post(f"{sUrl}/records/SIT/copy", json={"source": "SIT", "rowIds": [1]}),
                  vSari.post(f"{sUrl}/master/values", json={"list": "PIC", "name": "x"})):
        assert code(vResp) == "VIEW_ONLY"
    # Manage: boleh mengubah Master, tetap bukan Admin
    data(vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "MANAGE"}}))
    data(vSari.put(f"{sUrl}/master/nodes/{iNode}", json={"name": "Web App"}))
    assert vSari.get("/api/users").status_code == 403


def test_validation(vAdmin, fnProject):
    sUrl = f"/api/projects/{fnProject('ONE')}/records/"
    vResp = vAdmin.post(sUrl + "SIT", json={"values": {"Title": " ", "Application": "Web"}})
    assert vResp.json()["Data"]["Fields"] == ["Title", "Steps", "Module", "Priority", "Expected"]
    assert code(vAdmin.post(sUrl + "SIT", json={"values": scn(Status="DONE")})) == "REC_CHOICE"
    assert code(vAdmin.post(sUrl + "SIT", json={"values": scn(Title="x" * 501)})) == "REC_LONG"
    assert code(vAdmin.post(sUrl + "SIT", json={"values": scn(Party="Client")})) == "INVALID_REQUEST"
    assert code(vAdmin.post(sUrl + "SIT", json={"values": scn(BACTIVE="N")})) == "INVALID_REQUEST"
    assert vAdmin.get(sUrl + "XXX").status_code == 404


def test_status_sets_tested_date_and_history(vAdmin, fnProject, fnAdd):
    iProject = fnProject("ONE")
    vRow = fnAdd(iProject)["Row"]
    assert vRow["Status"] == "OPEN" and not vRow["TestDate"]
    vRow = data(edit(vAdmin, iProject, vRow, Status="FAILED", Actual="Error"))["Row"]
    assert vRow["TestDate"] and vRow["Pic"] == "Admin Satu" and vRow["RetestStatus"] == "IN PROGRESS"
    aEdits = data(vAdmin.get(f"/api/projects/{iProject}/edits?item={vRow['Id']}"))["Rows"]
    assert {(v["Field"], v["OldValue"], v["NewValue"]) for v in aEdits} == {
        ("Created", "", "Login"), ("Status", "OPEN", "FAILED"), ("Actual Result", "", "Error"), ("PIC Testing", "", "Admin Satu"),
        ("Tested Date", "", vRow["TestDate"]), ("Retest Status", "", "IN PROGRESS")}
    assert code(edit(vAdmin, iProject, vRow, Status="CLOSED")) == "REC_CHOICE"  # SIT tidak punya CLOSED
    vRow = data(edit(vAdmin, iProject, vRow, Status="OPEN"))["Row"]
    assert (vRow["TestDate"], vRow["RetestStatus"]) == ("", "")


def test_history_is_paged(vAdmin, fnProject, fnAdd):
    iProject = fnProject("ONE")
    for n in range(4):
        fnAdd(iProject, Title=f"T{n}")
    sUrl = f"/api/projects/{iProject}/edits"
    vPage = data(vAdmin.get(f"{sUrl}?limit=3"))
    assert [v["NewValue"] for v in vPage["Rows"]] == ["T3", "T2", "T1"] and vPage["Total"] == 5
    assert [v["NewValue"] for v in data(vAdmin.get(f"{sUrl}?offset=3&limit=3"))["Rows"]] == ["T0", "Project ONE"]
    assert data(vAdmin.get(f"{sUrl}?item=ONE-SIT-0001"))["Total"] == 1
    assert vAdmin.get(f"{sUrl}?limit=501").status_code == 422


def test_history_search_filter_sort(vAdmin, fnProject, fnMember, fnAdd):
    iProject, iOther = fnProject("ONE"), fnProject("TWO")
    _, vSari = fnMember("sari", iProject)
    vRow = fnAdd(iProject, Title="Harga (50%)")["Row"]
    data(edit(vSari, iProject, vRow, Title="Login"))
    fnAdd(iOther, Title="Rahasia")
    sUrl = f"/api/projects/{iProject}/edits"
    fnGet = lambda s, sPath="": data(vAdmin.get(f"{sUrl}{sPath}?{s}"))
    assert fnGet("")["Total"] == 3
    assert fnGet("q=(50%25)")["Total"] == 2 and fnGet("q=.*")["Total"] == 0  # tanda khusus dibaca apa adanya
    assert fnGet("q=rahasia")["Total"] == 0  # project lain tidak ikut tercari
    assert fnGet("q=LOGIN")["Rows"][0]["NewValue"] == "Login"
    sField = fnGet("q=login")["Rows"][0]["Field"]
    assert fnGet(f"Field={sField}")["Total"] == 1 and fnGet(f"Field={sField}&Field=Created")["Total"] == 3
    assert dict(fnGet("column=Field", "/choices")) == {"Created": 2, sField: 1}
    assert dict(fnGet("column=Field&Field=Created", "/choices")) == {"Created": 2, sField: 1}
    assert len(fnGet("column=User", "/choices")) == 2
    assert [v["NewValue"] for v in fnGet("desc=false")["Rows"]][-1] == "Login"
    assert fnGet("sort=Field&desc=false")["Rows"][0]["Field"] == "Created"
    assert fnGet("since=2999-01-01T00:00:00Z")["Total"] == 0 and fnGet("until=2999-01-01T00:00:00Z")["Total"] == 3
    assert vAdmin.get(f"{sUrl}?sort=VPASS").status_code == 422 and vAdmin.get(f"{sUrl}/choices?column=OldValue").status_code == 422
    assert vSari.get(f"/api/projects/{iOther}/edits/choices?column=User").status_code == 404


def test_two_people_do_not_overwrite(vAdmin, fnProject, fnMember, fnAdd):
    iProject = fnProject("ONE")
    _, vSari = fnMember("sari", iProject)
    vRow = fnAdd(iProject)["Row"]
    data(edit(vSari, iProject, vRow, Title="Dari Sari"))
    # Field yang sama: ditolak dan nilai terbaru dikirim. Field lain: tetap tersimpan.
    vResp = edit(vAdmin, iProject, vRow, Title="Dari Admin")
    assert vResp.status_code == 409 and vResp.json()["Data"]["Row"]["Title"] == "Dari Sari"
    vNew = data(edit(vAdmin, iProject, vRow, Priority="Low"))["Row"]
    assert (vNew["Title"], vNew["Priority"]) == ("Dari Sari", "Low")
    # Keduanya mengetik nilai yang sama: bukan konflik
    data(edit(vAdmin, iProject, vRow, Title="Dari Sari"))


def test_sync_changes_and_editing(vAdmin, fnProject, fnMember, fnAdd):
    iProject = fnProject("ONE")
    _, vSari = fnMember("sari", iProject)
    vRow = fnAdd(iProject)["Row"]
    sUrl = f"/api/projects/{iProject}/records/SIT/sync"
    sPast = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    sFuture = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
    vSync = data(vSari.post(sUrl, json={"clientId": "tab-sari-1", "since": sPast, "rowId": vRow["RowId"], "field": "Title"}))
    assert [v["Id"] for v in vSync["Rows"]] == [vRow["Id"]] and vSync["Editing"] == []  # tanda sendiri tidak ikut
    vSync = data(vAdmin.post(sUrl, json={"clientId": "tab-admin-1", "since": sFuture}))
    assert vSync["Rows"] == [] and vSync["Editing"] == [{"RowId": vRow["RowId"], "Field": "Title", "User": "Sari"}]
    data(vSari.post(sUrl, json={"clientId": "tab-sari-1", "since": sPast}))
    assert data(vAdmin.post(sUrl, json={"clientId": "tab-admin-1", "since": sPast}))["Editing"] == []
    data(vAdmin.delete(f"/api/projects/{iProject}/records/SIT/{vRow['RowId']}"))
    assert data(vSari.post(sUrl, json={"clientId": "tab-sari-1", "since": sPast}))["Rows"] == [{"RowId": vRow["RowId"], "Deleted": True}]


def test_copy_to_uat(vAdmin, fnProject, fnAdd):
    iProject = fnProject("ONE")
    vOne = fnAdd(iProject, Status="PASSED", Actual="ok", Pic="Sari", Steps="1. Buka")["Row"]
    data(vAdmin.post(f"/api/projects/{iProject}/logs", json={"name": "UAT", "code": "UAT", "type": "UAT_INT"}))
    vTwo = fnAdd(iProject)["Row"]
    sUrl = f"/api/projects/{iProject}/records/UAT/copy"
    aNew = data(vAdmin.post(sUrl, json={"source": "SIT", "rowIds": [vOne["RowId"]]}))
    assert [(v["Id"], v["SourceId"], v["Status"], v["Actual"], v["Pic"], v["TestDate"], v["Steps"]) for v in aNew] == [
        ("ONE-UAT-0001", "ONE-SIT-0001", "OPEN", "", "", "", "1. Buka")]
    # Yang sudah pernah disalin dilewati
    assert [v["SourceId"] for v in data(vAdmin.post(sUrl, json={"source": "SIT", "rowIds": [vOne["RowId"], vTwo["RowId"]]}))] == ["ONE-SIT-0002"]
    assert code(vAdmin.post(sUrl, json={"source": "SIT", "rowIds": [vOne["RowId"]]})) == "COPY_EMPTY"
    # Menyalin hanya ke tahap berikutnya: UT -> SIT -> UAT, tidak pernah mundur
    data(vAdmin.post(f"/api/projects/{iProject}/logs", json={"name": "UT", "code": "UT", "type": "UT"}))
    vUt = data(vAdmin.post(f"/api/projects/{iProject}/records/UT", json={"values": scn()}))["Row"]
    sSit = f"/api/projects/{iProject}/records/SIT/copy"
    assert code(vAdmin.post(sSit, json={"source": "UAT", "rowIds": [aNew[0]["RowId"]]})) == "INVALID_REQUEST"
    assert data(vAdmin.post(sSit, json={"source": "UT", "rowIds": [vUt["RowId"]]}))[0]["SourceId"] == "ONE-UT-0001"


def names(pMaster) -> list[tuple]:
    vById = {v["NodeId"]: v for v in pMaster["Nodes"]}
    return sorted((vById[v["ParentId"]]["Name"] if v["ParentId"] else "", v["Level"], v["Name"]) for v in pMaster["Nodes"])


def test_master_learns_from_scenarios(vAdmin, fnProject, fnAdd):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    vNew = fnAdd(iOne, Section="Umum", Tab="Bulan", Pic="QA Finance")
    assert [v["Value"] for v in vNew["Added"]] == ["Web", "Umum", "Account", "Bulan", "QA Finance"]
    vNew = fnAdd(iOne, Application="web ", Section="UMUM", Pic="QA-Finance")
    assert (vNew["Row"]["Application"], vNew["Row"]["Section"]) == ("Web", "Umum")  # ejaan disamakan
    assert vNew["Added"] == [{"Label": "PIC", "Value": "QA-Finance", "Near": "QA Finance"}]
    vMaster = data(vAdmin.get(f"/api/projects/{iOne}/master"))
    assert names(vMaster) == [("", 0, "Web"), ("Account", 3, "Bulan"), ("Umum", 2, "Account"), ("Web", 1, "Umum")]
    # Project lain tidak ikut melihat Application maupun PIC
    vMaster = data(vAdmin.get(f"/api/projects/{iTwo}/master"))
    assert vMaster["Nodes"] == [] and [v["Value"] for v in vMaster["Values"] if v["List"] in ("PIC", "PARTY")] == ["Client", "Internal"]


def test_master_rename_and_merge(vAdmin, fnProject, fnAdd):
    iProject = fnProject("ONE")
    sUrl = f"/api/projects/{iProject}/master"
    fnAdd(iProject, Module="Login", Tab="A")
    fnAdd(iProject, Module="Log In", Tab="a")
    fnAdd(iProject, Module="Log In", Tab="B")
    fnAdd(iProject, Application="Lain", Module="Log In")
    vMaster = data(vAdmin.get(sUrl))
    vNode = {(v["Level"], v["Name"], v["ParentId"]): v["NodeId"] for v in vMaster["Nodes"]}
    iWeb = vNode[(0, "Web", 0)]
    iOld = vNode[(2, "Log In", iWeb)]
    vResp = vAdmin.put(f"{sUrl}/nodes/{iOld}", json={"name": "login"})
    assert code(vResp) == "NODE_EXISTS" and vResp.json()["Data"]["CanMerge"]
    vMaster = data(vAdmin.put(f"{sUrl}/nodes/{iOld}", json={"name": "login", "merge": True}))
    assert [v for v in names(vMaster) if v[0] == "Web" or v[0] == "Login"] == [("Login", 3, "A"), ("Login", 3, "B"), ("Web", 2, "Login")]
    aRows = data(vAdmin.get(f"/api/projects/{iProject}/records/SIT"))["Rows"]
    assert [(v["Application"], v["Module"], v["Tab"]) for v in aRows] == [
        ("Web", "Login", "A"), ("Web", "Login", "A"), ("Web", "Login", "B"), ("Lain", "Log In", "")]
    # Yang masih dipakai tidak bisa dihapus
    assert code(vAdmin.delete(f"{sUrl}/nodes/{iWeb}")) == "NODE_USED"
    data(vAdmin.post(f"{sUrl}/nodes", json={"parentId": iWeb, "level": 1, "name": "Kosong"}))
    assert code(vAdmin.post(f"{sUrl}/nodes", json={"parentId": iWeb, "level": 1, "name": "kosong"})) == "NODE_EXISTS"
    assert code(vAdmin.post(f"{sUrl}/nodes", json={"parentId": iWeb, "level": 3, "name": "Tab"})) == "NODE_LEVEL"


def test_master_values(vAdmin, fnProject, fnAdd):
    iProject = fnProject("ONE")
    sUrl = f"/api/projects/{iProject}/master/values"
    fnAdd(iProject, Pic="Budi")
    fnAdd(iProject, Pic="Budi S")
    vId = {v["Value"]: v["ValueId"] for v in data(vAdmin.get(f"/api/projects/{iProject}/master"))["Values"]}
    assert code(vAdmin.delete(f"{sUrl}/{vId['Budi']}")) == "NODE_USED"
    data(vAdmin.put(f"{sUrl}/{vId['Budi']}", json={"name": "Budi S", "merge": True}))
    assert {v["Pic"] for v in data(vAdmin.get(f"/api/projects/{iProject}/records/SIT"))["Rows"]} == {"Budi S"}
    vMaster = data(vAdmin.delete(f"{sUrl}/{vId['Client']}"))
    assert [v["Value"] for v in vMaster["Values"] if v["List"] in ("PIC", "PARTY")] == ["Budi S", "Internal"]
    # Nilai awal yang sengaja dihapus tidak muncul lagi saat project dibuka
    data(vAdmin.get(f"/api/projects/{iProject}"))
    assert "Client" not in [v["Value"] for v in data(vAdmin.get(f"/api/projects/{iProject}/master"))["Values"]]
