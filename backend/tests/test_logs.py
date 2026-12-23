# =========================
# TES LOG & PENGATURAN FIELD, serta pemindahan data dari tahap sebelumnya
# =========================
from datetime import datetime, timezone

from scripts.migrate_logs import migrate
from tests.test_issues import add_issue, add_log, iss
from tests.test_records import code, data, edit, fnAdd, scn  # noqa: F401


def logs(pClient, pProject) -> dict:
    return {v["Code"]: v for v in data(pClient.get(f"/api/projects/{pProject}/logs"))}


def fields(pLabels=None, pHidden=(), pCustom=()):
    return {"labels": pLabels or {}, "hidden": list(pHidden), "custom": list(pCustom)}


def test_project_starts_with_sit_only(vAdmin, fnProject, fnMember):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    assert list(logs(vAdmin, iOne)) == ["SIT"]
    aLogs = add_log(vAdmin, iOne, "TRN", "OTHER", "Log Training")
    assert [(v["Code"], v["Name"], v["IsTest"]) for v in aLogs] == [("SIT", "SIT", True), ("TRN", "Log Training", False)]
    assert list(logs(vAdmin, iTwo)) == ["SIT"]
    sUrl = f"/api/projects/{iOne}/logs"
    assert code(vAdmin.post(sUrl, json={"name": "log training", "code": "TR2", "type": "OTHER"})) == "NODE_EXISTS"
    assert code(vAdmin.post(sUrl, json={"name": "Lain", "code": "TRN", "type": "OTHER"})) == "NODE_EXISTS"
    assert code(vAdmin.post(sUrl, json={"name": "Lain", "code": "1", "type": "OTHER"})) == "LOG_CODE"
    # Nomor ID berjalan sendiri di tiap log
    add_log(vAdmin, iOne)
    assert [add_issue(vAdmin, iOne, s)["Id"] for s in ("TRN", "ISS", "TRN")] == ["ONE-TRN-0001", "ONE-ISS-0001", "ONE-TRN-0002"]
    # Edit tidak boleh mengatur log, Manage boleh. Log project lain tidak terlihat.
    iUser, vSari = fnMember("sari", iOne)
    assert code(vSari.post(sUrl, json={"name": "Checkpoint", "code": "CHK", "type": "OTHER"})) == "MANAGE_ONLY"
    assert code(vSari.put(f"{sUrl}/SIT/fields", json=fields())) == "MANAGE_ONLY"
    assert vSari.get(f"/api/projects/{iTwo}/logs").status_code == 404 and vSari.get(f"/api/projects/{iTwo}/issue-options").status_code == 404
    data(vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "MANAGE"}}))
    add_log(vSari, iOne, "CHK", "OTHER")
    assert code(vSari.delete(f"{sUrl}/TRN")) == "LOG_USED"
    data(vSari.put(f"{sUrl}/CHK", json={"name": "Checkpoint 1"}))
    assert [v["Code"] for v in data(vSari.delete(f"{sUrl}/CHK"))] == ["SIT", "TRN", "ISS"]


def test_rules_per_log_type(vAdmin, fnProject):
    iProject = fnProject("ONE")
    for sCode, sType in (("UT", "UT"), ("UAT", "UAT_INT")):
        add_log(vAdmin, iProject, sCode, sType)
    v = logs(vAdmin, iProject)
    assert v["SIT"]["Choices"]["Status"] == ["OPEN", "PASSED", "FAILED"] and "CLOSED" in v["UAT"]["Choices"]["Status"]
    assert "Steps" in v["SIT"]["Required"] and "Steps" not in v["UT"]["Required"] and "Steps" in v["UAT"]["Required"]
    assert "TestType" not in v["SIT"]["Required"]
    vUnit = {s: x for s, x in scn(TestType="").items() if s != "Steps"}
    data(vAdmin.post(f"/api/projects/{iProject}/records/UT", json={"values": vUnit}))
    assert code(vAdmin.post(f"/api/projects/{iProject}/records/UAT", json={"values": vUnit})) == "REC_REQUIRED"


def test_field_settings(vAdmin, fnProject, fnAdd):  # noqa: F811
    iProject = fnProject("ONE")
    sUrl = f"/api/projects/{iProject}/logs/SIT/fields"
    aCustom = [{"Key": "", "Label": "Batch", "Type": "LINE"}, {"Key": "", "Label": "Hasil Review", "Type": "CHOICE", "Options": ["Ya", "Tidak"]}]
    v = {x["Code"]: x for x in data(vAdmin.put(sUrl, json=fields({"Title": "Skenario", "Actual": "Actual Result"}, ["TestType", "Actual"], aCustom)))}["SIT"]
    assert v["Labels"] == {"Title": "Skenario"} and v["Hidden"] == ["Actual", "TestType"]
    assert [(c["Key"], c["Type"]) for c in v["Custom"]] == [("C_1", "LINE"), ("C_2", "CHOICE")]
    # Field buatan sendiri tersimpan, divalidasi, dan masuk riwayat. Field yang disembunyikan tidak lagi diwajibkan.
    vRow = fnAdd(iProject, C_1="A-01", C_2="Ya", Status="FAILED")["Row"]
    assert code(edit(vAdmin, iProject, vRow, C_2="Mungkin")) == "REC_CHOICE"
    vRow = data(edit(vAdmin, iProject, vRow, C_1="A-02", Title="Baru"))["Row"]
    aEdits = data(vAdmin.get(f"/api/projects/{iProject}/edits?item={vRow['Id']}"))["Rows"]
    assert {(e["Field"], e["NewValue"]) for e in aEdits if e["OldValue"]} == {("Batch", "A-02"), ("Skenario", "Baru")}
    # Yang wajib tidak bisa disembunyikan, nama tidak boleh kembar, field yang masih terisi tidak bisa dihapus
    assert code(vAdmin.put(sUrl, json=fields(pHidden=["Title"]))) == "FIELD_LOCKED"
    assert code(vAdmin.put(sUrl, json=fields(pHidden=["RetestStatus"]))) == "FIELD_LOCKED"
    assert code(vAdmin.put(sUrl, json=fields({"Title": "Remarks"}, pCustom=v["Custom"]))) == "NODE_EXISTS"
    assert code(vAdmin.put(sUrl, json=fields(pCustom=v["Custom"][:1]))) == "FIELD_USED"
    assert code(vAdmin.put(sUrl, json=fields(pCustom=[{"Key": "", "Label": "X", "Type": "CHOICE", "Options": []}]))) == "FIELD_OPTIONS"
    vRow = data(edit(vAdmin, iProject, vRow, C_2=""))["Row"]
    aLeft = [*v["Custom"][:1], {"Key": "", "Label": "Baru", "Type": "DATE"}]
    v = {x["Code"]: x for x in data(vAdmin.put(sUrl, json=fields(pCustom=aLeft)))}["SIT"]
    assert [c["Key"] for c in v["Custom"]] == ["C_1", "C_3"]  # nomor C_2 tidak dipakai ulang


def test_migration_from_stage_three(vDb, vAdmin, fnProject):
    iProject = fnProject("OLD")
    dDay = datetime(2026, 12, 20, 3, tzinfo=timezone.utc)
    vBase = {"IPROJID": iProject, "VTITLE": "x", "VAPPNM": "Web", "VMODNM": "M", "ICREATOR": 1, "VCREATOR": "A", "BACTIVE": "Y", "DCREATED": dDay, "DUPDATED": dDay}
    for n, (sKind, sStatus) in enumerate((("SIT", "FAILED"), ("SIT", "CLOSED"), ("UAT", "PASSED")), 1):
        vDb["MYDFMESH_TXNSCENARIOS"].insert_one({**vBase, "ISCENID": 1000 + n, "VKIND": sKind, "INUMBER": 1000 + n, "VSCENCD": f"OLD-{sKind}-{n}", "VSTATUS": sStatus, "DTESTED": dDay})
    for n, sStatus in enumerate(("READY FOR RETEST", "DONE", "CLOSED"), 1):
        vDb["MYDFMESH_TXNISSUES"].insert_one({**vBase, "IISSUEID": 1000 + n, "VKIND": "ISS", "INUMBER": 1000 + n, "VISSUECD": f"OLD-ISS-{n}", "VSTATUS": sStatus,
                                              "DSOLVED": dDay, "DENDED": dDay, "VRETESTBY": "Sari"})
    vDb["MYDFMESH_MSTPROJECTS"].update_one({"IPROJID": iProject}, {"$unset": {"ILOGVER": ""}})
    vDb["MYDFMESH_MSTLOGS"].delete_many({"IPROJID": iProject})
    assert migrate(vDb) == ["Project OLD"] and migrate(vDb) == []
    assert [(v["Code"], v["Name"], v["Type"]) for v in logs(vAdmin, iProject).values()] == [
        ("SIT", "SIT", "SIT"), ("UAT", "UAT", "UAT_INT"), ("ISS", "List Issue", "UAT_EXT")]
    def rows(sLog):
        return {v["Id"]: v for v in data(vAdmin.get(f"/api/projects/{iProject}/records/{sLog}"))["Rows"]}
    vSit = rows("SIT")
    assert (vSit["OLD-SIT-1"]["RetestStatus"], vSit["OLD-SIT-1"]["TestDate"], vSit["OLD-SIT-2"]["Status"]) == ("IN PROGRESS", "2026-12-20", "OPEN")
    assert rows("UAT")["OLD-UAT-3"]["EndDate"] == "2026-12-20"
    vIss = rows("ISS")
    assert [vIss[f"OLD-ISS-{n}"]["Status"] for n in (1, 2, 3)] == ["DONE", "PASSED", "CLOSED"]
    assert (vIss["OLD-ISS-2"]["RetestDate"], vIss["OLD-ISS-2"]["RaisedDate"]) == ("2026-12-20", "2026-12-20")
    # Data lama yang belum lengkap tetap bisa diedit
    data(edit(vAdmin, iProject, vIss["OLD-ISS-1"], pKind="ISS", Title="y", Description="z", RaisedBy="Sari"))


def test_migration_moves_linked_issue_to_source(vDb, vAdmin, fnProject, fnAdd):  # noqa: F811
    """Tahap 4: Linked Issue ID di SIT pindah menjadi Source ID di issue. Source ID yang sudah terisi tidak ditimpa."""
    iProject = fnProject("OLD")
    vAdmin.post(f"/api/projects/{iProject}/logs", json={"name": "List Issue", "code": "ISS", "type": "UAT_EXT"})
    aSit = [fnAdd(iProject)["Row"] for _ in range(2)]
    sIss = f"/api/projects/{iProject}/records/ISS"
    for sFrom in ("", aSit[1]["Id"]):
        data(vAdmin.post(sIss, json={"values": {"Title": "x", "Application": "Web", "Description": "x", "RaisedBy": "Sari", "SourceId": sFrom}}))
    vDb["MYDFMESH_TXNSCENARIOS"].update_one({"ISCENID": aSit[0]["RowId"]}, {"$set": {"VISSUEID": "OLD-ISS-0001, OLD-ISS-0002"}})
    vDb["MYDFMESH_MSTLOGS"].update_one({"IPROJID": iProject, "VLOGCD": "SIT"}, {"$set": {"AHIDDEN": ["IssueId", "TestType"], "OLABELS": {"IssueId": "Issue"}}})
    vDb["MYDFMESH_MSTPROJECTS"].update_one({"IPROJID": iProject}, {"$set": {"ILOGVER": 1}})
    assert migrate(vDb) == ["Project OLD"]
    assert [v["SourceId"] for v in data(vAdmin.get(sIss))["Rows"]] == ["OLD-SIT-0001", "OLD-SIT-0002"]
    assert "VISSUEID" not in vDb["MYDFMESH_TXNSCENARIOS"].find_one({"ISCENID": aSit[0]["RowId"]})
    v = logs(vAdmin, iProject)["SIT"]
    assert v["Hidden"] == ["TestType"] and v["Labels"] == {}
