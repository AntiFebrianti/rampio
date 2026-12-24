# =========================
# FIELD & ATURAN DATA. Setiap menu data adalah sebuah LOG (MSTLOGS) dengan salah satu dari dua bentuk:
# - TEST  (UT, SIT, UAT Internal): skenario dibuat tim sendiri, perbaikan & retest muncul setelah FAILED
# - ISSUE (UAT External, Support, log lain): setiap baris adalah laporan masalah
# Risk & Issue (RISK) memakai tabel yang sama dengan ISSUE, dengan nama field dan aturan sendiri. Satu per project: risk, issue, dan open item untuk laporan.
# Nama JSON harus sama dengan frontend/src/features/records/ (testFields.js & issueFields.js).
# =========================
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import NamedTuple

from core.database import sCOL_ISSUES, sCOL_SCENARIOS

aLEVELS = ("Application", "Section", "Module", "Tab")  # urutan hierarki Master
aTEST_TYPES = ("UT", "SIT", "UAT_INT")
aISSUE_TYPES = ("UAT_EXT", "SUPPORT", "OTHER")
sRISK = "RISK"  # tidak bisa dipilih di Log baru, tidak masuk Overview, dan tidak bisa dibagikan lewat link client


# =========================
# ARAH ALUR: UT -> SIT -> List Issue / Training / ... -> UAT -> Hypercare. Data hanya menunjuk ke tahap SEBELUMNYA.
# =========================
vCOPY_FROM = {"SIT": ("UT",), "UAT_INT": ("SIT",)}  # jenis log yang skenarionya boleh disalin
vSOURCES = {                                        # jenis log yang boleh dipilih di Source ID
    "SIT": ("UT",),
    "OTHER": ("UT", "SIT", "UAT_INT"),
    "UAT_EXT": ("UT", "SIT", "UAT_INT"),
    "UAT_INT": ("UT", "SIT", "OTHER", "UAT_EXT"),
    "SUPPORT": ("UT", "SIT", "UAT_INT", "OTHER", "UAT_EXT"),
}


class Field(NamedTuple):
    sDb: str
    sLabel: str
    nMax: int
    sType: str = "TEXT"  # LINE, TEXT, DATE, NUMBER, URL, MULTI (beberapa nama, dipisah koma)


@dataclass(frozen=True)
class Kind:
    sKind: str                     # kode log (SIT, UAT, ISS, TRN), sekaligus VKIND di database
    sType: str
    sCol: str
    sIdDb: str                     # field PK
    sCodeDb: str                   # field ID yang terlihat user (MYF-SIT-0001)
    sSeq: str                      # sequence PK
    vFields: dict[str, Field]
    aRequired: tuple[str, ...]
    vNeeds: dict[str, Callable]    # wajib pada kondisi tertentu
    vChoices: dict[str, tuple]     # nilai tetap
    vLists: dict[str, str]         # field -> daftar di Master (MSTVALUES)
    sFlow: str                     # field yang menjalankan alur perbaikan & retest
    aHidden: tuple[str, ...] = ()
    bGuest: bool = False           # dibuka client: field yang disembunyikan tidak ikut dikirim

    @property
    def bTest(self) -> bool:
        return self.sType in aTEST_TYPES


vLEVEL_FIELDS = {
    "Application": Field("VAPPNM", "Application", 80, "LINE"),
    "Section": Field("VSECTNM", "Section", 80, "LINE"),
    "Module": Field("VMODNM", "Module", 80, "LINE"),
    "Tab": Field("VTABNM", "Tab", 80, "LINE"),
}
# Perbaikan & retest putaran yang sedang berjalan. Putaran sebelumnya disimpan di AROUNDS (flow.py).
vFIX_FIELDS = {
    "PicSolving": Field("VPICSOLV", "PIC Solving", 300, "MULTI"),
    "TargetDate": Field("VTARGETDT", "Target Date", 10, "DATE"),
    "RootCauseCategory": Field("VRCCATGRY", "Root Cause Category", 80, "LINE"),
    "RootCause": Field("VRCAUSE", "Root Cause", 5000),
    "Solution": Field("VSOLUTION", "Solution", 5000),
    "FixedDate": Field("VFIXEDDT", "Fixed Date", 10, "DATE"),
    "RetestBy": Field("VRETESTBY", "Retest By", 300, "MULTI"),
    "RetestDate": Field("VRETESTDT", "Retest Date", 10, "DATE"),
    "RetestNote": Field("VRETNOTE", "Retest Note", 2000),
}
aPRIORITY = ("Critical", "High", "Medium", "Low")
vCOMMON_LISTS = {"PicSolving": "PIC", "RetestBy": "PIC", "RootCauseCategory": "ROOTCAUSE"}

# =========================
# TEST
# =========================
vTEST_FIELDS = {
    "Title": Field("VTITLE", "Test Scenario", 500, "LINE"),
    "Steps": Field("VSTEPS", "Test Steps", 5000),
    **vLEVEL_FIELDS,
    "TestType": Field("VTESTTYP", "Test Type", 20),
    "Priority": Field("VPRIORTY", "Priority", 20),
    "PreCondition": Field("VPRECOND", "Pre-condition", 2000),
    "TestData": Field("VTESTDATA", "Test Data", 2000),
    "Simulation": Field("VSIMUL", "Simulation Link", 1000, "URL"),
    "Expected": Field("VEXPECT", "Expected Result", 5000),
    "Actual": Field("VACTUAL", "Actual Result", 5000),
    "Status": Field("VSTATUS", "Status", 20),
    "Pic": Field("VPICNM", "PIC Testing", 300, "MULTI"),
    "Party": Field("VPARTY", "Tester Party", 80, "LINE"),
    "TestDate": Field("VTESTDT", "Tested Date", 10, "DATE"),
    "RetestStatus": Field("VRETSTAT", "Retest Status", 20),
    **vFIX_FIELDS,
    "SourceId": Field("VSRCCD", "Source ID", 20, "LINE"),
    "Remarks": Field("VREMARKS", "Remarks", 2000),
}
aRETEST = ("IN PROGRESS", "DONE", "PASSED", "REOPENED")
vTEST_LISTS = {"Pic": "PIC", "Party": "PARTY", **vCOMMON_LISTS}
# Hasil tes, dikosongkan saat skenario disalin ke log lain
aRESULT = ("Actual", "Pic", "Party", "TestDate", "RetestStatus", *vFIX_FIELDS, "SourceId", "Remarks")

# =========================
# ISSUE
# =========================
vISSUE_FIELDS = {
    "Title": Field("VTITLE", "Issue Title", 500, "LINE"),
    "Scenario": Field("VSCENARIO", "Test Scenario", 500, "LINE"),
    "Steps": Field("VSTEPS", "Test Steps", 5000),
    "Expected": Field("VEXPECT", "Expected Result", 5000),
    **vLEVEL_FIELDS,
    "Source": Field("VSOURCE", "Source", 80, "LINE"),
    "SourceId": Field("VSRCCD", "Source ID", 20, "LINE"),
    "Category": Field("VCATEGORY", "Issue Category", 80, "LINE"),
    "Channel": Field("VCHANNEL", "Channel", 80, "LINE"),
    "Description": Field("VDESCR", "Description", 5000),
    "Simulation": Field("VSIMUL", "Simulation Link", 1000, "URL"),
    "Severity": Field("VSEVERTY", "Severity", 20),
    "Priority": Field("VPRIORTY", "Priority", 20),
    "RaisedBy": Field("VRAISEDBY", "Raised By", 300, "MULTI"),
    "RaisedParty": Field("VRAISEPTY", "Raised Party", 80, "LINE"),
    "RaisedDate": Field("VRAISEDDT", "Raised Date", 10, "DATE"),
    "Status": Field("VSTATUS", "Status", 20),
    "AssignedParty": Field("VASSGNPTY", "Assigned Party", 80, "LINE"),
    **vFIX_FIELDS,
    "Activity": Field("VACTIVITY", "Activity", 5000),
    "Hours": Field("VHOURS", "Hours", 8, "NUMBER"),
    "Resolution": Field("VRESOLUTN", "Resolution", 80, "LINE"),
    "DuplicateOf": Field("VDUPOF", "Duplicate Of", 20, "LINE"),
    "Remarks": Field("VREMARKS", "Remarks", 2000),
}
aISSUE_STATUS = ("OPEN", "IN PROGRESS", "DONE", "PASSED", "REOPENED", "CLOSED")
vISSUE_LISTS = {"Source": "SOURCE", "Category": "CATEGORY", "Channel": "CHANNEL", "RaisedBy": "PIC", "RaisedParty": "PARTY",
                "AssignedParty": "PARTY", "Resolution": "RESOLUTION", **vCOMMON_LISTS}


# =========================
# RISK & ISSUE
# =========================
sOPEN_ITEM = "Open Item"  # tidak memakai Impact dan How to Resolve (disembunyikan di form, lihat riskFields.js)
vRISK_LABELS = {"Title": "Description", "Description": "Detail", "AssignedParty": "Owner", "RaisedParty": "Raised By", "RaisedDate": "Raised At", "TargetDate": "Due Date",
                "Solution": "How to Resolve", "PicSolving": "PIC", "RaisedBy": "Raised By (Name)"}
_aRISK_SHOWN = ("RiskType", "Title", "Description", "AssignedParty", "RaisedParty", "RaisedDate", "TargetDate", "Impact", "Solution", "Priority", "Status", "PicSolving", "Remarks")
_vRISK_ALL = {**{s: f._replace(sLabel=vRISK_LABELS.get(s, f.sLabel)) for s, f in vISSUE_FIELDS.items()},
              "RiskType": Field("VRISKTYP", "Type", 20), "Impact": Field("VIMPACT", "Impact", 5000)}
vRISK_FIELDS = {s: _vRISK_ALL[s] for s in (*_aRISK_SHOWN, *(s for s in _vRISK_ALL if s not in _aRISK_SHOWN))}


class Table(NamedTuple):
    """Satu collection beserta semua field-nya, untuk pekerjaan yang menyentuh semua data (Master)."""
    sCol: str
    vFields: dict[str, Field]
    vLists: dict[str, str]


aTABLES = (Table(sCOL_SCENARIOS, vTEST_FIELDS, vTEST_LISTS), Table(sCOL_ISSUES, vISSUE_FIELDS, vISSUE_LISTS))

# =========================
# BENTUK DASAR TIAP JENIS LOG
# =========================
vCUSTOM_TYPES = {"LINE": 500, "TEXT": 5000, "DATE": 10, "NUMBER": 20, "CHOICE": 80}  # jenis field buatan sendiri & panjangnya
vDEFAULT_HIDDEN = {
    # UT jauh lebih ringkas. Yang lain bisa dinyalakan lewat Atur field.
    "UT": ("Section", "Tab", "TestType", "PreCondition", "TestData", "Simulation", "TargetDate", "RootCauseCategory", "RootCause"),
    "UAT_EXT": ("Channel", "Activity", "Hours"),
    "OTHER": ("Channel", "Activity", "Hours"),
    sRISK: tuple(s for s in vRISK_FIELDS if s not in _aRISK_SHOWN),
}


def _test_kind(pCode: str, pType: str) -> Kind:
    aSkip = {"UT": ("Party", "SourceId"), "SIT": ("Party",)}.get(pType, ())
    vFields = {s: v for s, v in vTEST_FIELDS.items() if s not in aSkip}
    return Kind(
        sKind=pCode, sType=pType, sCol=sCOL_SCENARIOS, sIdDb="ISCENID", sCodeDb="VSCENCD", sSeq="SE_TXNSCENARIOS",
        vFields=vFields, vLists={s: v for s, v in vTEST_LISTS.items() if s in vFields}, sFlow="RetestStatus",
        aRequired=("Title", *(() if pType == "UT" else ("Steps",)), "Application", "Module", "Priority", "Expected", "Status"),
        vNeeds={
            "Actual": lambda v: v["Status"] == "FAILED",
            "Solution": lambda v: v["RetestStatus"] in ("DONE", "PASSED"),
            "RetestNote": lambda v: v["RetestStatus"] == "REOPENED",
            "Remarks": lambda v: v["Status"] == "CLOSED",
        },
        vChoices={"TestType": ("Positive", "Negative", "Edge"), "Priority": aPRIORITY, "RetestStatus": aRETEST,
                  "Status": ("OPEN", "PASSED", "FAILED", *(("CLOSED",) if pType == "UAT_INT" else ()))})


def _issue_kind(pCode: str, pType: str) -> Kind:
    return Kind(
        sKind=pCode, sType=pType, sCol=sCOL_ISSUES, sIdDb="IISSUEID", sCodeDb="VISSUECD", sSeq="SE_TXNISSUES",
        vFields=vISSUE_FIELDS, vLists=vISSUE_LISTS, sFlow="Status",
        aRequired=("Title", "Application", "Description", "RaisedBy", "Status"),
        vNeeds={
            "Solution": lambda v: v["Status"] in ("DONE", "PASSED"),
            "RetestNote": lambda v: v["Status"] == "REOPENED",
            "DuplicateOf": lambda v: v["Resolution"] == "Duplicate",
            "Remarks": lambda v: v["Status"] == "CLOSED",
        },
        vChoices={"Severity": ("Critical", "Major", "Minor", "Low", "N/A"), "Priority": aPRIORITY, "Status": aISSUE_STATUS})


def _risk_kind(pCode: str) -> Kind:
    return replace(_issue_kind(pCode, sRISK), vFields=vRISK_FIELDS, aRequired=("RiskType", "Title", "Status"), vNeeds={}, vChoices={
        "RiskType": ("Risk", "Issue", sOPEN_ITEM), "Severity": ("Critical", "Major", "Minor", "Low", "N/A"), "Priority": aPRIORITY, "Status": ("OPEN", "IN PROGRESS", "MONITORED", "CLOSED")})


def base_kind(pCode: str, pType: str) -> Kind:
    if pType == sRISK:
        return _risk_kind(pCode)
    return _test_kind(pCode, pType) if pType in aTEST_TYPES else _issue_kind(pCode, pType)


def kind_of(pLog: dict) -> Kind:
    """Bentuk dasar + pengaturan log: nama field, field yang disembunyikan, dan field buatan sendiri."""
    vKind = base_kind(pLog["VLOGCD"], pLog["VTYPE"])
    vLabels, aHidden = pLog.get("OLABELS") or {}, tuple(pLog.get("AHIDDEN") or ())
    vFields = {s: v._replace(sLabel=vLabels.get(s) or v.sLabel) for s, v in vKind.vFields.items()}
    vChoices = dict(vKind.vChoices)
    for v in pLog.get("ACUSTOM") or []:
        sType = "LINE" if v["Type"] == "CHOICE" else v["Type"]
        vFields[v["Key"]] = Field(f"VCUS_{v['Key']}", v["Label"], vCUSTOM_TYPES[v["Type"]], sType)
        if v["Type"] == "CHOICE":
            vChoices[v["Key"]] = tuple(v["Options"])
    return replace(vKind, vFields=vFields, vChoices=vChoices, aHidden=aHidden,
                   vNeeds={s: fn for s, fn in vKind.vNeeds.items() if s not in aHidden})


def values_of(pKind: Kind, pRow: dict) -> dict:
    return {sKey: pRow.get(vField.sDb) or "" for sKey, vField in pKind.vFields.items()}


def split_names(pText: str) -> list[str]:
    """'Budi, Sari' -> ['Budi', 'Sari'], tanpa kembar."""
    vOut = {}
    for sName in pText.split(","):
        sName = " ".join(sName.split())
        if sName:
            vOut.setdefault(sName.casefold(), sName)
    return list(vOut.values())


def record_code(pProjectCode: str, pLogCode: str, pNumber: int) -> str:
    return f"{pProjectCode}-{pLogCode}-{pNumber:04d}"


def row_res(pKind: Kind, pRow: dict) -> dict:
    """Baris yang sudah dihapus tetap dikirim sebagai penanda, supaya hilang juga di layar user lain."""
    if pRow["BACTIVE"] != "Y":
        return {"RowId": pRow[pKind.sIdDb], "Deleted": True}
    return {
        "RowId": pRow[pKind.sIdDb],
        "Id": pRow[pKind.sCodeDb],
        **{s: v for s, v in values_of(pKind, pRow).items() if not (pKind.bGuest and s in pKind.aHidden)},
        "SourceId": "" if pKind.bGuest and "SourceId" in pKind.aHidden else pRow.get("VSRCCD") or "",  # UT tidak punya field ini, tetapi bentuk JSON-nya sama
        "Rounds": pRow.get("AROUNDS") or [],
        "Files": pRow.get("IFILES") or 0,
        "EndDate": pRow.get("VENDDT") or "",
        "CreatedBy": pRow["VCREATOR"],
        "CreatedById": pRow["ICREATOR"],
        "CreatedAt": pRow["DCREATED"],
        "UpdatedAt": pRow["DUPDATED"],
    }
