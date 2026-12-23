# =========================
# TES EXCEL: export, export -> edit -> import, file dari luar, dan baris bermasalah
# =========================
import re
from io import BytesIO

from openpyxl import Workbook, load_workbook

from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, edit, fnAdd  # noqa: F401


def book(pRows, pMerge=(), pTitle="Sheet1") -> bytes:
    vBook = Workbook()
    vBook.active.title = pTitle
    for aRow in pRows:
        vBook.active.append(aRow)
    for s in pMerge:
        vBook.active.merge_cells(s)
    vOut = BytesIO()
    vBook.save(vOut)
    return vOut.getvalue()


def heads(pSheet) -> dict[str, int]:
    """Judul kolom ada di baris 4. Tanda * (wajib) dibuang."""
    return {c.value.removesuffix(" *"): c.column for c in pSheet[4] if c.value}


def rows_of(pSheet: dict, pMap=None) -> list[dict]:
    vMap = pMap or pSheet["Map"]
    return [{"No": v["No"], "Cells": {s: v["Cells"][i] for s, i in vMap.items() if v["Cells"][i]}} for v in pSheet["Rows"]]


def rows(pClient, pUrl) -> list[dict]:
    return data(pClient.get(pUrl))["Rows"]


def test_round_trip(vAdmin, fnProject, fnAdd, fnMember):  # noqa: F811
    iProject = fnProject("ONE")
    sUrl = f"/api/projects/{iProject}/records/SIT"
    vOne = fnAdd(iProject, Title="=1+1", Status="FAILED", Actual="Kosong", Pic="Budi, Sari", TestDate="2026-12-20")["Row"]
    vTwo = fnAdd(iProject, Title="Dua")["Row"]
    fnAdd(iProject, Title="Tiga")
    vResp = vAdmin.post(f"{sUrl}/export", json={})
    assert vResp.status_code == 200 and re.search(r"UTF-8''SIT-Project%20ONE-\d{8}\.xlsx$", vResp.headers["content-disposition"])
    vBook = load_workbook(BytesIO(vResp.content))
    vSheet = vBook["SIT"]
    vHead = heads(vSheet)
    assert vSheet.cell(5, vHead["Test Scenario"]).data_type == "s"  # bukan rumus
    assert vSheet.cell(5, vHead["Tested Date"]).value.year == 2026 and vSheet.cell(5, vHead["Final Status"]).value == "FAILED"
    # Hanya yang dipilih, dengan urutan layar
    vPart = load_workbook(BytesIO(vAdmin.post(f"{sUrl}/export", json={"rowIds": [vTwo["RowId"], vOne["RowId"]]}).content))["SIT"]
    assert [vPart.cell(n, 1).value for n in (5, 6)] == ["ONE-SIT-0002", "ONE-SIT-0001"] and vPart.max_row == 6

    # Tanpa perubahan: tidak ada yang disimpan
    vRead = data(vAdmin.post(f"{sUrl}/import/read", content=vResp.content))["Sheets"]
    assert [v["Name"] for v in vRead] == ["SIT"]
    assert {v["State"] for v in data(vAdmin.post(f"{sUrl}/import/check", json={"rows": rows_of(vRead[0])}))["Rows"]} == {"SAME"}

    # Diedit di Excel, sementara baris 2 diubah orang lain di website
    vSheet.cell(5, vHead["Remarks"]).value = "Dari Excel"
    vSheet.cell(6, vHead["Test Scenario"]).value = "Dua versi Excel"
    vSheet.cell(7, vHead["Expected Result"]).value = None  # sel kosong tidak mengosongkan isi
    vSheet.cell(8, vHead["Test Scenario"]).value = "Empat"
    for s, x in (("Test Steps", "1. Buka"), ("Application", "Web"), ("Module", "Account"), ("Priority", "HIGH"), ("Expected Result", "ok"), ("Status", "pass")):
        vSheet.cell(8, vHead[s]).value = x
    data(edit(vAdmin, iProject, vTwo, Title="Dua versi web"))
    vOut = BytesIO()
    vBook.save(vOut)
    aSend = rows_of(data(vAdmin.post(f"{sUrl}/import/read", content=vOut.getvalue()))["Sheets"][0])
    vCheck = data(vAdmin.post(f"{sUrl}/import/check", json={"rows": aSend}))
    assert [v["State"] for v in vCheck["Rows"]] == ["UPDATE", "CONFLICT", "SAME", "NEW"]
    assert vCheck["Rows"][0]["Changes"] == [{"Field": "Remarks", "Old": "", "New": "Dari Excel"}]
    vSave = data(vAdmin.post(f"{sUrl}/import/save", json={"rows": aSend}))
    assert (vSave["New"], vSave["Updated"], [v["State"] for v in vSave["Skipped"]]) == (1, 1, ["CONFLICT"])
    vNow = {v["Id"]: v for v in rows(vAdmin, sUrl)}
    assert (vNow["ONE-SIT-0001"]["Remarks"], vNow["ONE-SIT-0002"]["Title"]) == ("Dari Excel", "Dua versi web")
    # PIC dan tanggal tidak diisi dengan nama orang yang mengimport
    assert (vNow["ONE-SIT-0004"]["Status"], vNow["ONE-SIT-0004"]["Priority"], vNow["ONE-SIT-0004"]["Pic"], vNow["ONE-SIT-0004"]["TestDate"]) == ("PASSED", "High", "", "")
    # Dicentang: ditimpa dengan sadar
    assert data(vAdmin.post(f"{sUrl}/import/save", json={"rows": aSend, "force": [6]}))["Updated"] == 1
    assert {v["Id"]: v for v in rows(vAdmin, sUrl)}["ONE-SIT-0002"]["Title"] == "Dua versi Excel"
    aEdits = data(vAdmin.get(f"/api/projects/{iProject}/edits?item=ONE-SIT-0001"))["Rows"]
    assert any(e["Field"] == "Remarks" and e["NewValue"] == "Dari Excel" for e in aEdits)


def test_foreign_file(vAdmin, fnProject):
    """Judul kolom berbeda, baris judul tidak di atas, sel gabungan, status dan tanggal dengan gaya lain."""
    iProject = fnProject("ONE")
    sUrl = f"/api/projects/{iProject}/records/SIT"
    aHead = ["No", "Test Case ID", "Modul", "Test Case", "Langkah", "Expected Results", "Result", "Tester", "Tanggal Test", "Warna"]
    sBytes = book([["Laporan SIT"], [], aHead,
                   [1, "TC-1", "Login", "Masuk", "Buka", "Terbuka", "Pass", "Budi / Sari", "23/12/2026", "x"],
                   [2, "TC-2", None, "Keluar", "Klik", "Tertutup", "Ready for retest", "Budi", "23 Des 2026", ""],
                   [3, "TC-3", "Lap", "Cetak", "Klik", "Tercetak", "Bagus", "Budi", "12/1, 12/5", ""],
                   [4, "TC-4", "Lap", "Masuk ", "Klik", None, "Open", "", "", ""],
                   [5, "TC-5", "Login", "masuk", "buka", "terbuka", "Open", "", "", ""],
                   [6, "TC-6", "Login", "Masuk", "Langkah lain", "x", "Salah", "", "", ""]], ["C4:C5"])
    vSheet = data(vAdmin.post(f"{sUrl}/import/read", content=sBytes))["Sheets"][0]
    assert vSheet["Header"] == 3 and vSheet["Rows"][0]["No"] == 4
    assert {s: aHead[i] for s, i in vSheet["Map"].items()} == {
        "Id": "Test Case ID", "Module": "Modul", "Title": "Test Case", "Steps": "Langkah", "Expected": "Expected Results", "Status": "Result",
        "Pic": "Tester", "TestDate": "Tanggal Test"}
    vBody = {"rows": rows_of(vSheet), "defaults": {"Application": "Web", "Priority": "medium"}}
    vCheck = data(vAdmin.post(f"{sUrl}/import/check", json=vBody))
    a = vCheck["Rows"]
    assert [v["State"] for v in a] == ["NEW", "NEW", "ERROR", "ERROR", "DUPLICATE", "ERROR"]
    assert len(a[2]["Errors"]) == 2 and "Expected Result" in a[3]["Errors"][0]
    assert {(v["Label"], v["Value"]) for v in vCheck["Added"]} == {("Application", "Web"), ("Module", "Login"), ("PIC", "Budi"), ("PIC", "Sari")}
    # "Bagus" dipasangkan sekali oleh user, berlaku untuk semua baris
    assert [(v["Value"], v["Count"], v["To"]) for v in vCheck["Values"]] == [
        ("Bagus", 1, None), ("Salah", 1, None), ("Open", 2, "OPEN"), ("Pass", 1, "PASSED"), ("Ready for retest", 1, "DONE")]
    assert "DONE" in vCheck["Values"][0]["Choices"] and vCheck["Missing"] == [{"Key": "Expected", "Count": 1}]
    vPair = data(vAdmin.post(f"{sUrl}/import/check", json={**vBody, "pairs": {"Status": {"Bagus": "PASSED", "Salah": "OPEN"}}}))
    assert all(v["To"] for v in vPair["Values"]) and len(vPair["Rows"][2]["Errors"]) == 1  # tinggal tanggalnya
    assert vPair["Rows"][5]["State"] == "NEW"  # judul sama, isinya berbeda
    assert rows(vAdmin, sUrl) == []  # memeriksa tidak menulis apa pun
    vSave = data(vAdmin.post(f"{sUrl}/import/save", json=vBody))
    assert (vSave["New"], len(vSave["Skipped"])) == (2, 4)
    aNow = rows(vAdmin, sUrl)
    assert [(v["Module"], v["Status"], v["RetestStatus"], v["Pic"], v["TestDate"], v["Application"]) for v in aNow] == [
        ("Login", "PASSED", "", "Budi, Sari", "2026-12-23", "Web"), ("Login", "FAILED", "DONE", "Budi", "2026-12-23", "Web")]
    # File yang sama diimport lagi: tidak menjadi dobel
    assert data(vAdmin.post(f"{sUrl}/import/save", json=vBody))["New"] == 0
    assert data(vAdmin.post(f"{sUrl}/import/save", json={**vBody, "force": [4]}))["New"] == 1


def test_issue_import_and_links(vAdmin, fnProject, fnAdd):  # noqa: F811
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject)
    fnAdd(iProject)
    sUrl = f"/api/projects/{iProject}/records/ISS"
    vBase = {"Title": "A", "Description": "x", "Application": "Web", "RaisedBy": "Client"}
    aRows = [{"No": 2, "Cells": {**vBase, "SourceId": "one-sit-0001", "Hours": "1,5", "Status": "Fixed"}},
             {"No": 3, "Cells": {**vBase, "Title": "B", "SourceId": "ONE-SIT-0009"}},
             {"No": 4, "Cells": {**vBase, "Id": "ONE-ISS-0099"}}]
    a = data(vAdmin.post(f"{sUrl}/import/check", json={"rows": aRows}))["Rows"]
    assert [v["State"] for v in a] == ["NEW", "ERROR", "ERROR"] and "Solution" in a[0]["Notes"][0]
    data(vAdmin.post(f"{sUrl}/import/save", json={"rows": aRows}))
    v = rows(vAdmin, sUrl)[0]
    assert (v["SourceId"], v["Hours"], v["Status"], v["PicSolving"], v["FixedDate"]) == ("ONE-SIT-0001", "1.5", "DONE", "", "")


def test_files_that_are_refused_and_access(vAdmin, fnProject, fnMember, vDb):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    sUrl = f"/api/projects/{iOne}/records/SIT"
    assert code(vAdmin.post(f"{sUrl}/import/read", content=b"bukan excel")) == "XLS_BAD"
    assert code(vAdmin.post(f"{sUrl}/import/read", content=book([["Test Scenario", "Status"]]))) == "XLS_EMPTY"
    assert code(vAdmin.post(f"{sUrl}/import/read", content=b"x" * (4 * 1024 * 1024 + 1))) == "XLS_BIG"
    iUser, vSari = fnMember("sari", iOne)
    assert vSari.get(f"/api/projects/{iTwo}/export").status_code == 404
    assert vSari.post(f"/api/projects/{iTwo}/records/SIT/export", json={}).status_code == 404
    vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "VIEW"}})
    assert vSari.post(f"{sUrl}/export", json={}).status_code == 200
    for sPath in ("check", "save"):
        assert vSari.post(f"{sUrl}/import/{sPath}", json={"rows": []}).status_code == 403
    assert vSari.post(f"{sUrl}/import/read", content=b"x").status_code == 403


def test_template_and_project_export(vAdmin, fnProject, fnAdd):  # noqa: F811
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject, "TRN", "OTHER", "Log: Training/1")
    fnAdd(iProject)
    v = add_issue(vAdmin, iProject, "TRN", Channel="Email")  # Channel tersembunyi di log ini
    for vStep in ({"Status": "DONE", "Solution": "x"}, {"Status": "REOPENED", "RetestNote": "salah"}, {"Status": "IN PROGRESS"}):
        v = data(edit(vAdmin, iProject, v, pKind="TRN", **vStep))["Row"]
    vBook = load_workbook(BytesIO(vAdmin.get(f"/api/projects/{iProject}/export").content))
    assert vBook.sheetnames == ["Log Summary", "SIT", "Lists", "Log  Training 1", "Retest Rounds", "Field Guide"]
    assert "Channel" in heads(vBook["Log  Training 1"]) and vBook["Retest Rounds"].cell(4, 8).value == "salah"
    assert vBook["Log Summary"]["A8"].number_format.endswith("@")  # tanpa @, nama log tidak terlihat
    assert [[c.value for c in a] for a in vBook["Log Summary"]["A7:H9"]] == [
        ["Log", "Total", "Passed", "Waiting Retest", "To Fix", "Not Tested", "Closed", "Pass Rate"], ["SIT", 1, 0, 0, 0, 1, 0, 0], ["Log  Training 1", 1, 0, 0, 1, 0, 0, 0]]
    vBook = load_workbook(BytesIO(vAdmin.get(f"/api/projects/{iProject}/records/SIT/template").content))
    assert vBook["SIT"].max_row == 4 and "SIT" in vBook.sheetnames
    assert code(vAdmin.post(f"/api/projects/{iProject}/records/SIT/import/read", content=vAdmin.get(f"/api/projects/{iProject}/records/SIT/template").content)) == "XLS_EMPTY"


def test_defect_log(vAdmin, fnProject):
    """Log defect: ID skenario berulang, judul di Test Scenario, penjelasan di Remarks, dan CLOSED yang berarti selesai."""
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject, "DEF", "OTHER")
    sUrl = f"/api/projects/{iProject}/records/DEF"
    sBytes = book([["No", "Test Scenario ID", "Test Scenario", "Remarks", "Req/Issue", "Aplikasi", "Analyst", "Status"],
                   [1, "login1", "Login", "Tidak bisa masuk", "Issue", "Web", "Sari", "CLOSED"],
                   [2, "login1", "Login", "Tambah tombol", "Request", "Web", None, "CLOSED"]])
    vSheet = data(vAdmin.post(f"{sUrl}/import/read", content=sBytes))["Sheets"][0]
    vMap = {s: vSheet["Headers"][i] for s, i in vSheet["Map"].items()}
    assert (vMap["Title"], vMap["Description"], vMap["Category"], vMap["RaisedBy"]) == ("Test Scenario", "Remarks", "Req/Issue", "Analyst")
    vBody = {"rows": rows_of(vSheet, {s: i for s, i in vSheet["Map"].items() if s != "Id"})}
    vCheck = data(vAdmin.post(f"{sUrl}/import/check", json=vBody))
    assert [v["State"] for v in vCheck["Rows"]] == ["NEW", "ERROR"] and vCheck["Missing"] == [{"Key": "RaisedBy", "Count": 1}]
    assert [(v["Value"], v["To"], v["Count"]) for v in vCheck["Values"]] == [("CLOSED", "CLOSED", 2)]
    data(vAdmin.post(f"{sUrl}/import/save", json={**vBody, "defaults": {"RaisedBy": "Budi"}, "pairs": {"Status": {"CLOSED": "PASSED"}}}))
    assert [(v["Id"], v["Status"], v["RaisedBy"]) for v in rows(vAdmin, sUrl)] == [("ONE-DEF-0001", "PASSED", "Sari"), ("ONE-DEF-0002", "PASSED", "Budi")]
