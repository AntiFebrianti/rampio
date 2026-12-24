# =========================
# KOLOM EXCEL: urutan saat export, dan pengenalan judul kolom saat import
# =========================
import re

from services.record.kinds import Kind, sRISK

sID, sSTAMP = "Id", "Stamp"  # bukan field biasa: ID data, dan waktu terakhir diubah (penjaga supaya tidak menimpa perubahan orang lain)
sSTAMP_LABEL = "Last Updated (do not edit)"
aOWN_SHEETS = ("Log Summary", "Field Guide", "Retest Rounds", "Lists")  # lembar pelengkap dari export, dilewati saat import
aAUTO = ("Evidence (link)", "Retest Round", "Final Status", "Mandays", "End Date", "Created By", "Created Date")  # dihitung website, tidak pernah diimport

aTEST_ORDER = ("Title", "Steps", "Application", "Section", "Module", "Tab", "SourceId", "TestType", "Priority", "PreCondition", "TestData", "Expected",
               "Simulation", "Status", "Pic", "TestDate", "Party", "Actual", "Remarks", "RetestStatus", "PicSolving", "TargetDate",
               "RootCauseCategory", "RootCause", "Solution", "FixedDate", "RetestBy", "RetestDate", "RetestNote")
aISSUE_ORDER = ("Title", "Description", "Application", "Section", "Module", "Tab", "RaisedBy", "RaisedParty", "RaisedDate", "Source", "SourceId", "Channel",
                "Category", "Severity", "Priority", "Simulation", "Scenario", "Steps", "Expected", "Status", "AssignedParty", "PicSolving", "TargetDate",
                "Activity", "Hours", "RootCauseCategory", "Resolution", "DuplicateOf", "RootCause", "Solution", "Remarks", "FixedDate", "RetestBy",
                "RetestDate", "RetestNote")

# Judul kolom yang umum dipakai di Excel lain. Hanya huruf & angka, huruf kecil.
vALIASES = {
    sID: ("id", "scenarioid", "issueid", "riskid", "testcaseid", "testid", "caseid", "testscenarioid"),
    "Title": ("title", "judul", "scenario", "skenario", "testscenario", "testcase", "testcasename", "issue", "issuetitle", "issuename", "summary", "problem"),
    "Steps": ("steps", "step", "teststep", "teststeps", "stepstoreproduce", "langkah", "langkahtes"),
    "Expected": ("expected", "expectedresult", "expectedresults", "expectation", "expectedbehaviour", "expectedbehavior", "hasilyangdiharapkan"),
    "Actual": ("actual", "actualresult", "actualresults", "hasilaktual"),
    "Application": ("application", "app", "apps", "aplication", "aplikasi", "system", "sistem"),
    "Section": ("section", "group", "submodule"),
    "Module": ("module", "modul", "menu", "feature", "fitur"),
    "Tab": ("tab",),
    "Status": ("status", "result", "testresult", "teststatus", "issuestatus", "hasil"),
    "Priority": ("priority", "prioritas"),
    "Severity": ("severity",),
    "TestType": ("testtype",),
    "PreCondition": ("precondition", "preconditions", "prerequisite"),
    "TestData": ("testdata", "datatest"),
    "Pic": ("pic", "pictest", "pictester", "pictesting", "tester", "testedby"),
    "TestDate": ("testdate", "testeddate", "testingdate", "datetesting", "datetested", "tanggaltes", "tanggaltest"),
    "Party": ("testerparty",),
    "RetestStatus": ("reteststatus", "retestresult"),
    "PicSolving": ("picsolving", "picsolver", "picdev", "picdeveloper", "picfix", "assignedto", "assigned", "assignee", "assignees", "developer"),
    "TargetDate": ("targetdate", "duedate", "deadline", "eta"),
    "RootCauseCategory": ("rootcausecategory",),
    "RootCause": ("rootcause", "cause", "penyebab"),
    "Solution": ("solution", "solusi", "solving", "fix", "actiontaken"),
    "FixedDate": ("fixeddate", "solveddate", "donedate", "datesolving", "datesolved", "resolvedat"),
    "RetestBy": ("retestby", "picretest", "validatedby"),
    "RetestDate": ("retestdate", "validatedat"),
    "RetestNote": ("retestnote", "retestnotes"),
    "Description": ("description", "issuedescription", "deskripsi", "detail", "details", "itemdescription", "reportedbehaviour", "reportedbehavior", "keterangan", "actual", "actualresult", "actualresults"),
    "RaisedBy": ("raisedby", "reportedby", "reporter", "createdby", "analyst", "pelapor"),
    "RaisedDate": ("raiseddate", "reporteddate", "reportdate", "reportedat", "issuedate", "date", "tanggal"),
    "Category": ("category", "issuecategory", "issuetype", "reqissue", "requestissue", "kategori"),
    "Source": ("source",), "Channel": ("channel",), "Activity": ("activity", "aktivitas"),
    "Hours": ("hours", "hour", "jam"), "Resolution": ("resolution",),
    "Remarks": ("remarks", "remark", "note", "notes", "catatan", "comment", "comments"),
}


def squash(pText: str) -> str:
    return re.sub(r"[^a-z0-9]", "", pText.casefold())


def ordered_fields(pKind: Kind) -> list[str]:
    aOrder = aTEST_ORDER if pKind.bTest else () if pKind.sType == sRISK else aISSUE_ORDER  # urutan risk sudah ada di kinds.py
    return [s for s in aOrder if s in pKind.vFields] + [s for s in pKind.vFields if s not in aOrder]


def id_label(pKind: Kind) -> str:
    return "Scenario ID" if pKind.bTest else "Risk ID" if pKind.sType == sRISK else "Issue ID"


def match_headers(pKind: Kind, pHeaders: list[str]) -> dict[str, int]:
    """{field: nomor kolom}. Nama field di website dicocokkan dulu, baru nama umum. Satu kolom hanya untuk satu field."""
    aCells = [squash(s) for s in pHeaders]
    aSkip = {squash(s) for s in aAUTO}
    vOut: dict[str, int] = {}

    def take(pKey: str, pNames: tuple[str, ...] | list[str]) -> None:
        for sName in pNames:
            for i, sCell in enumerate(aCells):
                if sCell and sCell == sName and i not in vOut.values():
                    vOut.setdefault(pKey, i)
                    return

    take(sID, [squash(id_label(pKind))])
    take(sSTAMP, [squash(sSTAMP_LABEL)])
    # Field tersembunyi dicocokkan terakhir. Dipakai saat migrasi, ketika log menyesuaikan diri dengan Excel.
    aKeys = sorted(ordered_fields(pKind), key=lambda s: s in pKind.aHidden)
    for sKey in aKeys:
        take(sKey, [squash(pKind.vFields[sKey].sLabel)])
    for sKey in (sID, *aKeys):
        if sKey not in vOut:
            take(sKey, [s for s in vALIASES.get(sKey, ()) if s not in aSkip or sKey == "RaisedBy"])
    # Log defect sering memakai "Test Scenario" sebagai judul dan "Remarks" sebagai penjelasannya
    for sNeed, sFrom in (("Title", "Scenario"), ("Description", "Remarks")):
        if sNeed in pKind.vFields and sNeed not in vOut and sFrom in vOut:
            vOut[sNeed] = vOut.pop(sFrom)
    return vOut
