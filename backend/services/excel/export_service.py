# =========================
# EXPORT KE EXCEL. File hasilnya bisa diedit lalu diimport lagi: ID dan waktu terakhir diubah ikut disimpan.
# =========================
import math
import re
from collections.abc import Iterable
from datetime import date
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from core.audit import write_audit
from core.database import sCOL_LOGS, sCOL_VALUES
from core.settings import get_settings, sNAME
from core.timeutil import now_utc, to_wib
from services.excel import style as st
from services.excel.columns import id_label, ordered_fields, sSTAMP_LABEL
from services.excel.summary_sheet import split, sSUMMARY, write_summary
from services.record.flow import final_status
from services.record.kinds import base_kind, Kind, kind_of, sRISK, values_of

nHOURS_PER_DAY = 8
nEMPTY_ROWS = 300  # baris kosong di bawah data yang sudah memiliki dropdown
nMIN_WIDTH = 12
vWIDTHS = {"TEXT": 48, "LINE": 34, "DATE": 14, "NUMBER": 12, "URL": 30, "MULTI": 24}  # paling lebar; kolom yang isinya pendek dibuat lebih sempit
# Field pertama setiap kelompok kolom
vSTARTS = {"Status": "Result", "RetestStatus": "Fix & Retest", "FixedDate": "Fix & Retest"}


def _put(pCell, pType: str, pValue: str) -> None:
    """Teks selalu disimpan sebagai teks, jadi isian yang diawali '=' tidak pernah menjadi rumus."""
    if not pValue:
        return
    if pType == "DATE":
        pCell.value, pCell.number_format = date.fromisoformat(pValue), "yyyy-mm-dd"
    elif pType == "LINK":
        pCell.value, pCell.hyperlink = pValue
    elif pType == "NUMBER":
        pCell.value = float(pValue)
    else:
        pCell.value = ILLEGAL_CHARACTERS_RE.sub("", pValue)
        pCell.data_type = "s"
        if pType == "URL":
            pCell.hyperlink = pValue


def mandays(pHours: str | None) -> str:
    """Tiga angka di belakang koma, setengah dibulatkan ke atas. Rumusnya harus sama persis dengan mandays() di frontend (issueFields.js)."""
    return str(math.floor(float(pHours) * 1000 / nHOURS_PER_DAY + 0.5) / 1000).removesuffix(".0") if pHours else ""


def auto_columns(pKind: Kind, pProject: dict) -> list[tuple[str, str, object]]:
    """Kolom yang dihitung website: (judul, jenis, isi)."""
    def rounds(v: dict) -> str:
        bUsed = v["VSTATUS"] == "FAILED" if pKind.bTest else v["VSTATUS"] not in ("OPEN", "CLOSED")
        return str(len(v.get("AROUNDS") or []) + 1) if bUsed else ""

    aOut = [("Retest Round", "NUMBER", rounds)] if pKind.sType != sRISK else []
    if pKind.bTest:
        aOut.append(("Final Status", "LINE", lambda v: final_status(v, True)))
    elif "Hours" not in pKind.aHidden:
        aOut.append(("Mandays", "NUMBER", lambda v: mandays(v.get("VHOURS"))))
    # Gambar tetap di website; Excel berisi link ke datanya, yang hanya bisa dibuka user dengan akses
    sSite = f"{get_settings().FRONTEND_ORIGIN.split(',')[0].rstrip('/')}/p/{pProject['VPROJCD']}/log/{pKind.sKind}?open="
    aOut.append(("Evidence (link)", "LINK", lambda v: (f"View {v['IFILES']} picture{'s' if v['IFILES'] > 1 else ''}", sSite + v[pKind.sCodeDb]) if v.get("IFILES") else ""))
    return [*aOut, ("End Date", "DATE", lambda v: v.get("VENDDT") or ""), ("Created By", "LINE", lambda v: v["VCREATOR"]),
            ("Created Date", "DATE", lambda v: to_wib(v["DCREATED"]).date().isoformat())]


# =========================
# DROPDOWN: pilihannya ditaruh di lembar tersembunyi, jadi tidak dibatasi 255 huruf
# =========================
class _Lists:
    def __init__(self, pBook: Workbook):
        self.vBook, self.vSheet, self.vRefs = pBook, None, {}

    def ref(self, pValues: Iterable[str]) -> str:
        aValues = tuple(pValues)
        if aValues not in self.vRefs:
            if self.vSheet is None:
                self.vSheet = self.vBook.create_sheet("Lists")
                self.vSheet.sheet_state = "hidden"
            iCol = len(self.vRefs) + 1
            for n, s in enumerate(aValues, 1):
                _put(self.vSheet.cell(n, iCol), "LINE", s)
            sCol = get_column_letter(iCol)
            self.vRefs[aValues] = f"Lists!${sCol}$1:${sCol}${len(aValues)}"
        return self.vRefs[aValues]


def _dropdown(pSheet, pLists: _Lists, pCol: str, pLast: int, pValues: Iterable[str], pStrict: bool) -> None:
    vRule = DataValidation(type="list", formula1=pLists.ref(pValues), allow_blank=True, showErrorMessage=pStrict,
                           errorTitle=sNAME, error="Choose a value from the list")
    pSheet.add_data_validation(vRule)
    vRule.add(f"{pCol}{st.nHEAD_ROW + 1}:{pCol}{pLast}")


# =========================
# LEMBAR DATA & PANDUAN
# =========================
def _bands(pKind: Kind, pKeys: list[str]) -> list[str]:
    aOut, sNow = [], "Details"
    for s in pKeys:
        sNow = "Custom Fields" if s not in base_kind(pKind.sKind, pKind.sType).vFields else vSTARTS.get(s, sNow)
        aOut.append(sNow)
    return aOut


def _width(pHead: str, pType: str, pValues: list) -> float:
    if not pValues:  # template: lebarnya mengikuti jenis isian, supaya langsung nyaman diisi
        return max(len(pHead) + st.nSPARE + 1, vWIDTHS[pType] if pType == "TEXT" else 18)
    nText = max((max(map(len, s.split("\n"))) for s in pValues if isinstance(s, str) and s), default=0)
    return max(nMIN_WIDTH, len(pHead) + st.nSPARE + 1, min(nText * 1.1 + 4, vWIDTHS.get(pType, 16)))


def _data_sheet(pBook: Workbook, pLists: _Lists, pName: str, pTitle: str, pNote: str, pKind: Kind, pRows: list[dict], pMaster: dict[str, list[str]],
                pProject: dict, pAll: bool) -> None:
    vSheet = pBook.create_sheet(pName)
    aKeys = [s for s in ordered_fields(pKind)
             if s not in pKind.aHidden or (pAll and any(v.get(pKind.vFields[s].sDb) for v in pRows))]  # cadangan: field tersembunyi yang berisi tetap ikut
    aAuto = auto_columns(pKind, pProject) if pRows else []
    aHeads = [id_label(pKind), *(pKind.vFields[s].sLabel + (" *" if s in pKind.aRequired else "") for s in aKeys), *(a[0] for a in aAuto), sSTAMP_LABEL]
    aBands = ["Details", *_bands(pKind, aKeys), *["Automatic"] * (len(aAuto) + 1)]
    aTypes = ["LINE", *(pKind.vFields[s].sType for s in aKeys), *(a[1] for a in aAuto), "LINE"]
    aColors = [None, *((st.vTEST_COLORS if pKind.bTest else st.vISSUE_COLORS) if s == "Status" else st.vSHARED_COLORS.get(s) for s in aKeys),
               *(st.vFINAL_COLORS if a[0] == "Final Status" else None for a in aAuto), None]
    aData = []
    for v in pRows:
        vValues = values_of(pKind, v)
        aData.append([v[pKind.sCodeDb], *(vValues[s] for s in aKeys), *(a[2](v) for a in aAuto), v["DUPDATED"].isoformat()])

    st.banner(vSheet, len(aHeads), pTitle, pNote)
    vSheet.row_dimensions[st.nBAND_ROW].height, vSheet.row_dimensions[st.nHEAD_ROW].height = 18, 32
    for i, (sHead, sBand) in enumerate(zip(aHeads, aBands), 1):
        st.band_cell(vSheet.cell(st.nBAND_ROW, i), sBand, sBand if i == 1 or aBands[i - 2] != sBand else "")
        vCell = vSheet.cell(st.nHEAD_ROW, i)
        _put(vCell, "LINE", sHead)
        st.head_cell(vCell, sBand)

    nFirst, nAutoFrom = st.nHEAD_ROW + 1, len(aKeys) + 2
    for nRow, aCells in enumerate(aData, nFirst):
        for i, (sType, vValue) in enumerate(zip(aTypes, aCells), 1):
            vCell = vSheet.cell(nRow, i)
            _put(vCell, sType, vValue)
            vCell.font = st.vID if i == 1 else st.vLINK if vCell.hyperlink else st.vSOFT if i >= nAutoFrom else st.vTEXT
            vCell.alignment = st.vCENTER if aColors[i - 1] or sType in ("DATE", "NUMBER") else st.vTOP
            vCell.border = st.vBORDER

    nLast = len(pRows) + st.nHEAD_ROW + nEMPTY_ROWS
    for i, sHead in enumerate(aHeads, 1):
        sCol = get_column_letter(i)
        vSheet.column_dimensions[sCol].width = _width(sHead, "LINE" if aColors[i - 1] else aTypes[i - 1], [a[i - 1] for a in aData])
        if aColors[i - 1]:
            st.color_rules(vSheet, f"{sCol}{nFirst}:{sCol}{nLast}", aColors[i - 1])
        if not 1 < i < nAutoFrom:
            continue
        sKey = aKeys[i - 2]
        if aFixed := pKind.vChoices.get(sKey):
            _dropdown(vSheet, pLists, sCol, nLast, aFixed, True)
        elif aTypes[i - 1] != "MULTI" and (aValues := pMaster.get(pKind.vLists.get(sKey, ""))):
            _dropdown(vSheet, pLists, sCol, nLast, aValues, False)  # boleh diisi nilai baru, sama seperti di website
    vSheet.column_dimensions["A"].width = 18
    vSheet.column_dimensions["B"].width = max(vSheet.column_dimensions["B"].width, 30)
    vSheet.column_dimensions[get_column_letter(len(aHeads))].hidden = True
    vSheet.freeze_panes = f"C{nFirst}"
    vSheet.auto_filter.ref = f"A{st.nHEAD_ROW}:{get_column_letter(len(aHeads))}{len(pRows) + st.nHEAD_ROW}"
    vSheet.sheet_properties.tabColor = "0F766E" if pKind.bTest else "EA580C"
    st.print_setup(vSheet, st.nHEAD_ROW)


def _table(pBook: Workbook, pName: str, pNote: str, pHeads: list[tuple[str, int]], pRows: Iterable[Iterable[str]], pColors: dict[int, dict]) -> None:
    """pColors = {nomor kolom: warna nilainya}"""
    vSheet = pBook.create_sheet(pName)
    st.banner(vSheet, len(pHeads), pName, pNote)
    for i, (sHead, nWidth) in enumerate(pHeads, 1):
        st.head_cell(vSheet.cell(3, i, sHead), "Details")
        vSheet.column_dimensions[get_column_letter(i)].width = nWidth
    vSheet.row_dimensions[3].height = 24
    nRow = 3
    for nRow, aRow in enumerate(pRows, 4):
        for i, sValue in enumerate(aRow, 1):
            vCell = vSheet.cell(nRow, i)
            _put(vCell, "LINE", sValue)
            vCell.font, vCell.border = st.vBOLD if i == 2 else st.vTEXT, st.vBORDER
            vCell.alignment = st.vCENTER if i in pColors else st.vTOP
    for i, vColors in pColors.items():
        st.color_rules(vSheet, f"{get_column_letter(i)}4:{get_column_letter(i)}{nRow}", vColors)
    vSheet.freeze_panes = "A4"
    vSheet.auto_filter.ref = f"A3:{get_column_letter(len(pHeads))}{nRow}"
    st.print_setup(vSheet, 3)


def _guide_rows(pLog: str, pKind: Kind):
    vNote = {"DATE": "yyyy-mm-dd", "NUMBER": "Number", "URL": "https://...", "MULTI": "Several names, separated by commas"}
    yield (pLog, id_label(pKind), "Automatic", "Leave empty for new rows. Do not change existing IDs.")
    for sKey in ordered_fields(pKind):
        if sKey in pKind.aHidden:
            continue
        vField = pKind.vFields[sKey]
        sNeed = "Mandatory" if sKey in pKind.aRequired else "Conditional" if sKey in pKind.vNeeds else "Optional"
        yield (pLog, vField.sLabel, sNeed, ", ".join(pKind.vChoices.get(sKey, ())) or vNote.get(vField.sType, f"Text, up to {vField.nMax} characters"))


def _round_rows(pKind: Kind, pRows: list[dict]):
    for v in pRows:
        for n, r in enumerate(v.get("AROUNDS") or [], 1):
            yield (v[pKind.sCodeDb], str(n), r["FixedBy"], r["FixedDate"], r["RetestBy"], r["RetestDate"], r["Result"], r["RetestNote"])


def _sheet_name(pName: str, pUsed: set[str]) -> str:
    """Excel: paling banyak 31 huruf, tanpa []:*?/\\, dan tidak boleh kembar."""
    sClean = "".join(" " if c in "[]:*?/\\" else c for c in pName).strip("' ")[:31] or "Log"
    sName, n = sClean, 2
    while sName.casefold() in pUsed:
        sName, n = f"{sClean[:27]} {n}", n + 1
    pUsed.add(sName.casefold())
    return sName


def _build(pDb, pProject: dict, pLogs: list[tuple[dict, list[dict]]], pAll: bool = False) -> bytes:
    vMaster: dict[str, list[str]] = {}
    for v in pDb[sCOL_VALUES].find({"IPROJID": pProject["IPROJID"]}).sort("VKEY", 1):
        vMaster.setdefault(v["VLIST"], []).append(v["VVALUE"])
    vBook = Workbook()
    vBook.remove(vBook.active)
    vLists, aUsed, aGuide, aRounds, aStats = _Lists(vBook), {"field guide", "retest rounds", "lists", sSUMMARY.casefold()}, [], [], []
    sWhen = f"Exported {to_wib(now_utc()):%Y-%m-%d %H:%M}"
    for vLog, aRows in pLogs:
        vKind = kind_of(vLog)
        sSheet, vParts = _sheet_name(vLog["VLOGNM"], aUsed), split(aRows, vKind.bTest)
        aFacts = [f"{len(aRows)} data", *(f"{s} {n}" for s, n in vParts.items() if n)] if aRows else ["Template"]
        _data_sheet(vBook, vLists, sSheet, vLog["VLOGNM"], f"{pProject['VPROJNM']}   |   {'   '.join(aFacts)}   |   {sWhen}   |   * = mandatory", vKind, aRows, vMaster, pProject, pAll)
        if vKind.sType != sRISK:  # ringkasannya tentang testing
            aStats.append((sSheet, vParts))
        aGuide += _guide_rows(vLog["VLOGNM"], vKind)
        aRounds += _round_rows(vKind, aRows)
    if aRounds:
        _table(vBook, "Retest Rounds", f"{pProject['VPROJNM']}   |   Every finished fix and retest round", [("ID", 16), ("Round", 8), ("Fixed By", 22), ("Fixed Date", 13), ("Retest By", 22), ("Retest Date", 13), ("Result", 14), ("Retest Note", 60)], aRounds, {7: st.vFINAL_COLORS})
    _table(vBook, "Field Guide", "What each field needs, and the values it accepts", [("Log", 24), ("Field", 26), ("Need", 16), ("Value", 90)], aGuide, {3: st.vNEED_COLORS})
    if aStats and any(aRows for _, aRows in pLogs):
        write_summary(vBook, pProject["VPROJNM"], f"Test summary   |   {sWhen}", aStats)
        if pAll:  # cadangan project dibuka dari ringkasannya; satu log langsung ke datanya
            vBook.move_sheet(sSUMMARY, -(len(vBook.sheetnames) - 1))
    vBook.active = 0
    vOut = BytesIO()
    vBook.save(vOut)
    return vOut.getvalue()


# =========================
# TIGA MACAM FILE
# =========================
def rows_of(pDb, pProject: dict, pKind: Kind, pIds: list[int] | None = None) -> list[dict]:
    vFind = {"IPROJID": pProject["IPROJID"], "VKIND": pKind.sKind, "BACTIVE": "Y"}
    if pIds:
        vFind[pKind.sIdDb] = {"$in": pIds}
    aRows = list(pDb[pKind.sCol].find(vFind).sort("INUMBER", 1))
    if pIds:  # urutan mengikuti yang tampil di layar
        vPlace = {i: n for n, i in enumerate(pIds)}
        aRows.sort(key=lambda v: vPlace[v[pKind.sIdDb]])
    return aRows


def _file_name(pProject: dict, pLog: str) -> str:
    """Nama log-nama project-yyyymmdd. Tanda yang tidak boleh dipakai di nama file Windows diganti spasi."""
    aParts = [" ".join(re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", s).split()) for s in (pLog, pProject["VPROJNM"])]
    return f"{'-'.join(aParts)}-{to_wib(now_utc()):%Y%m%d}.xlsx"


def export_log(pDb, pUser: dict, pProject: dict, pLog: dict, pIds: list[int]) -> tuple[str, bytes]:
    aRows = rows_of(pDb, pProject, kind_of(pLog), pIds)
    write_audit(pDb, pUser["IUSERID"], "EXPORTED", "PROJECT", pProject["IPROJID"], {"Log": pLog["VLOGCD"], "Rows": len(aRows)})
    return _file_name(pProject, pLog["VLOGNM"]), _build(pDb, pProject, [(pLog, aRows)])


def export_project(pDb, pUser: dict, pProject: dict) -> tuple[str, bytes]:
    aLogs = [(v, rows_of(pDb, pProject, kind_of(v))) for v in pDb[sCOL_LOGS].find({"IPROJID": pProject["IPROJID"]}).sort("ILOGID", 1)]
    write_audit(pDb, pUser["IUSERID"], "EXPORTED", "PROJECT", pProject["IPROJID"], {"Log": "ALL", "Rows": sum(len(a) for _, a in aLogs)})
    return _file_name(pProject, "All Logs"), _build(pDb, pProject, aLogs, True)


def template(pDb, pProject: dict, pLog: dict) -> tuple[str, bytes]:
    return _file_name(pProject, f"Template {pLog['VLOGNM']}"), _build(pDb, pProject, [(pLog, [])])
