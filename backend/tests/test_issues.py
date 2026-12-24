# =========================
# TES LOG ISSUE & RETEST: putaran, isian otomatis, hubungan dengan skenario, Master
# =========================
from core.timeutil import today
from tests.test_records import code, data, edit, fnAdd, scn  # noqa: F401


def iss(**pMore) -> dict:
    return {"Title": "Saldo salah", "Application": "Web", "Description": "x", "RaisedBy": "Sari", **pMore}


def add_log(pClient, pProject, pCode="ISS", pType="UAT_EXT", pName=None):
    return data(pClient.post(f"/api/projects/{pProject}/logs", json={"name": pName or f"Log {pCode}", "code": pCode, "type": pType}))


def add_issue(pClient, pProject, pLog="ISS", **pMore) -> dict:
    return data(pClient.post(f"/api/projects/{pProject}/records/{pLog}", json={"values": iss(**pMore)}))["Row"]


def test_issue_rounds(vAdmin, fnProject):
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject)
    v = add_issue(vAdmin, iProject)
    assert (v["Id"], v["Status"], v["RaisedDate"], v["Rounds"]) == ("ONE-ISS-0001", "OPEN", today(), [])

    def step(**pChanges):
        nonlocal v
        v = data(edit(vAdmin, iProject, v, pKind="ISS", **pChanges))["Row"]

    step(Status="IN PROGRESS", RaisedDate="2026-12-10")
    assert code(edit(vAdmin, iProject, v, pKind="ISS", Status="DONE")) == "REC_REQUIRED"  # Solution wajib saat DONE
    step(Status="DONE", Solution="Diperbaiki", PicSolving="Budi, Asep ,budi", FixedDate="2026-12-12")
    assert (v["PicSolving"], v["FixedDate"], v["RetestDate"]) == ("Budi, Asep", "2026-12-12", "")
    assert code(edit(vAdmin, iProject, v, pKind="ISS", Status="REOPENED")) == "REC_REQUIRED"  # alasannya wajib
    step(Status="REOPENED", RetestNote="Masih salah", RetestBy="Client A", RetestDate="2026-12-13")
    assert v["Rounds"] == [] and v["EndDate"] == ""
    # Putaran baru: yang lama diarsipkan, isian putaran dikosongkan lalu terisi lagi
    step(Status="DONE")
    assert v["Rounds"] == [{"FixedBy": "Budi, Asep", "Result": "REOPENED", "FixedDate": "2026-12-12", "RetestBy": "Client A",
                            "RetestDate": "2026-12-13", "RetestNote": "Masih salah"}]
    assert (v["FixedDate"], v["RetestBy"], v["RetestNote"]) == (today(), "", "")
    step(Status="PASSED", RetestBy="Client B")
    assert (v["RetestBy"], v["RetestDate"], v["EndDate"], len(v["Rounds"])) == ("Client B", today(), today(), 1)
    # Salah klik: PASSED dibatalkan tanpa menambah putaran
    step(Status="DONE")
    assert (v["RetestBy"], v["RetestDate"], v["EndDate"], len(v["Rounds"])) == ("", "", "", 1)


def test_failed_scenario_keeps_first_result(vAdmin, fnProject, fnAdd):  # noqa: F811
    iProject = fnProject("ONE")
    v = fnAdd(iProject, Status="FAILED", Actual="Kosong", Pic="Client A", TestDate="2026-12-10")["Row"]
    assert v["RetestStatus"] == "IN PROGRESS"
    v = data(edit(vAdmin, iProject, v, RetestStatus="DONE", Solution="ok"))["Row"]
    v = data(edit(vAdmin, iProject, v, RetestStatus="PASSED", RetestBy="Client B"))["Row"]
    assert (v["Status"], v["Pic"], v["TestDate"], v["RetestStatus"], v["RetestBy"]) == ("FAILED", "Client A", "2026-12-10", "PASSED", "Client B")
    # Hasil akhirnya PASSED di ringkasan log
    assert data(vAdmin.get(f"/api/projects/{iProject}/logs"))[0]["Counts"] == {"PASSED": 1}


def test_member_can_close_with_reason(vAdmin, fnProject, fnMember):
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject)
    _, vSari = fnMember("sari", iProject)
    v = add_issue(vSari, iProject)
    assert vSari.put(f"/api/projects/{iProject}/records/ISS/{v['RowId']}", json={"changes": {"Status": "CLOSED"}, "base": {"Status": "OPEN"}}
                     ).json()["Data"]["Fields"] == ["Remarks"]
    v = data(edit(vSari, iProject, v, pKind="ISS", Status="CLOSED", Remarks="Tidak jadi"))["Row"]
    assert v["EndDate"] == today()
    assert code(edit(vSari, iProject, v, pKind="ISS", Remarks="")) == "REC_REQUIRED"


def test_links_only_point_backwards(vAdmin, fnProject, fnAdd):  # noqa: F811
    """SIT -> List Issue / Training -> UAT: Source ID hanya boleh dari tahap sebelumnya, di project yang sama."""
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    for i in (iOne, iTwo):
        add_log(vAdmin, i)
    add_log(vAdmin, iOne, "TRN", "OTHER")
    vSit = fnAdd(iOne)["Row"]
    vIssue = add_issue(vAdmin, iOne, "TRN", SourceId="one-sit-0001")
    assert vIssue["SourceId"] == "ONE-SIT-0001"
    vUat = fnAdd(iOne, "UAT", SourceId=vIssue["Id"])["Row"]
    assert vUat["SourceId"] == "ONE-TRN-0001"

    def sources(sLog):
        return [v["Id"] for v in data(vAdmin.get(f"/api/projects/{iOne}/logs/{sLog}/sources"))]
    assert (sources("SIT"), sources("TRN"), sources("UAT")) == ([], ["ONE-SIT-0001", "ONE-UAT-0001"], ["ONE-SIT-0001", "ONE-TRN-0001"])
    assert code(edit(vAdmin, iOne, vSit, SourceId=vUat["Id"])) == "SOURCE_LATER"
    assert code(edit(vAdmin, iTwo, add_issue(vAdmin, iTwo), pKind="ISS", SourceId=vSit["Id"])) == "ISS_UNKNOWN"
    # Issue yang masih ditunjuk tidak bisa dihapus
    assert code(vAdmin.delete(f"/api/projects/{iOne}/records/TRN/{vIssue['RowId']}")) == "ISS_LINKED"
    data(edit(vAdmin, iOne, vUat, pKind="UAT", SourceId=""))
    data(vAdmin.delete(f"/api/projects/{iOne}/records/TRN/{vIssue['RowId']}"))


def test_duplicate_of(vAdmin, fnProject):
    iOne = fnProject("ONE")
    add_log(vAdmin, iOne)
    vRow = [add_issue(vAdmin, iOne) for _ in range(2)][0]
    assert [o["Id"] for o in data(vAdmin.get(f"/api/projects/{iOne}/issue-options"))] == ["ONE-ISS-0002", "ONE-ISS-0001"]
    assert code(edit(vAdmin, iOne, vRow, pKind="ISS", DuplicateOf="ONE-ISS-0009")) == "ISS_UNKNOWN"
    assert code(edit(vAdmin, iOne, vRow, pKind="ISS", DuplicateOf="ONE-ISS-0001")) == "ISS_SELF"
    assert code(edit(vAdmin, iOne, vRow, pKind="ISS", Resolution="Duplicate")) == "REC_REQUIRED"
    data(edit(vAdmin, iOne, vRow, pKind="ISS", DuplicateOf="ONE-ISS-0002", Resolution="Duplicate"))


def test_issue_validation(vAdmin, fnProject):
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject)
    sUrl = f"/api/projects/{iProject}/records/ISS"
    for vBad, sCode in (({"TargetDate": "2026-02-30"}, "DATE_INVALID"), ({"Severity": "Parah"}, "REC_CHOICE"), ({"Hours": "dua"}, "NUMBER_INVALID"),
                        ({"Simulation": "javascript:alert(1)"}, "URL_INVALID"), ({"Tab": "Bulan"}, "REC_REQUIRED"), ({"TestType": "x"}, "INVALID_REQUEST")):
        assert code(vAdmin.post(sUrl, json={"values": iss(**vBad)})) == sCode, vBad
    assert add_issue(vAdmin, iProject, Hours="1,50", Simulation="https://contoh.id/x")["Hours"] == "1.5"


def test_master_covers_issues_and_several_pics(vAdmin, fnProject, fnAdd):  # noqa: F811
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject)
    sUrl = f"/api/projects/{iProject}/master"
    fnAdd(iProject, Pic="Sari, Budi")
    add_issue(vAdmin, iProject, PicSolving="Sari", Module="Account")
    vMaster = data(vAdmin.get(sUrl))
    vValue = {(v["List"], v["Value"]): v for v in vMaster["Values"]}
    assert vMaster["Used"] == [{"Application": "Web", "Section": "", "Module": "Account", "Tab": "", "Count": 2}]
    assert (vValue[("PIC", "Sari")]["Used"], vValue[("PIC", "Budi")]["Used"]) == (2, 1)
    assert code(vAdmin.put(f"{sUrl}/values/{vValue[('SOURCE', 'SIT')]['ValueId']}", json={"name": "Tes"})) == "VALUE_LOCKED"
    assert code(vAdmin.post(f"{sUrl}/values", json={"list": "PIC", "name": "A, B"})) == "PIC_COMMA"
    # Ganti nama hanya menyentuh nama itu, walaupun ada beberapa PIC di satu field
    data(vAdmin.put(f"{sUrl}/values/{vValue[('PIC', 'Sari')]['ValueId']}", json={"name": "Sari QA"}))
    assert data(vAdmin.get(f"/api/projects/{iProject}/records/SIT"))["Rows"][0]["Pic"] == "Sari QA, Budi"
    v = data(vAdmin.get(f"/api/projects/{iProject}/records/ISS"))["Rows"][0]
    assert (v["RaisedBy"], v["PicSolving"]) == ("Sari QA", "Sari QA")
