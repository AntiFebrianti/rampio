# =========================
# TAMPILAN FILE EXCEL: warna, huruf, judul berwarna, dan warna status. Warnanya sama dengan di website.
# =========================
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

sFONT = "Calibri"
sNAVY, sMUTED, sLINE = "14213D", "64748B", "E2E8F0"
nTITLE_ROW, nNOTE_ROW, nBAND_ROW, nHEAD_ROW = 1, 2, 3, 4  # susunan atas setiap lembar log; datanya mulai di bawahnya
nSPARE = 5  # ruang tombol filter di judul kolom

# Kelompok kolom: (warna pita, latar judul)
vBANDS = {
    "Details": ("1D4ED8", "E4ECFF"),
    "Result": ("0F766E", "DDF3F0"),
    "Fix & Retest": ("6D28D9", "EDE6FD"),
    "Custom Fields": ("B45309", "FCEFD9"),
    "Automatic": ("475569", "EBEEF2"),
}
_CHIPS = {
    "green": ("DCF5E6", "0C6B3C"), "yellow": ("FDF3C4", "755800"), "orange": ("FFE8D6", "9A3F06"), "red": ("FDE5E5", "A31515"),
    "blue": ("DFEAFF", "1C4FBD"), "purple": ("EEE6FD", "5B34AD"), "gray": ("E8EAEE", "454D5A"),
}
_RETEST = {"IN PROGRESS": "yellow", "DONE": "blue", "PASSED": "green", "REOPENED": "purple"}
_PRIORITY = {"Critical": "red", "High": "orange", "Medium": "yellow", "Low": "green"}
vSHARED_COLORS = {"RetestStatus": _RETEST, "Priority": _PRIORITY, "Severity": {**_PRIORITY, "Major": "orange", "Minor": "yellow", "N/A": "gray"},
                  "TestType": {"Positive": "green", "Negative": "red", "Edge": "purple"}}
vTEST_COLORS = {"OPEN": "blue", "PASSED": "green", "FAILED": "red", "CLOSED": "gray"}
vISSUE_COLORS = {"OPEN": "red", **_RETEST, "CLOSED": "gray"}
vFINAL_COLORS = {**_RETEST, "OPEN": "gray", "PASSED": "green", "FAILED": "red", "CLOSED": "gray"}
vNEED_COLORS = {"Mandatory": "red", "Conditional": "yellow", "Optional": "gray", "Automatic": "blue"}


def fill(pColor: str) -> PatternFill:
    return PatternFill("solid", fgColor=pColor)


vTEXT = Font(name=sFONT, size=10.5, color="1E293B")
vBOLD = Font(name=sFONT, size=10.5, color="1E293B", bold=True)
vID = Font(name=sFONT, size=10.5, color="1D4ED8", bold=True)
vLINK = Font(name=sFONT, size=10.5, color="1D4ED8", underline="single")
vSOFT = Font(name=sFONT, size=10.5, color=sMUTED)
vBORDER = Border(bottom=Side("thin", color=sLINE), right=Side("thin", color=sLINE))
vTOP = Alignment(horizontal="left", vertical="top", wrap_text=True, indent=1)
vCENTER = Alignment(horizontal="center", vertical="top", wrap_text=True)
vMIDDLE = Alignment(horizontal="left", vertical="center", indent=1)


def banner(pSheet, pCols: int, pTitle: str, pNote: str) -> None:
    """Dua baris biru tua di atas lembar. Tidak memakai sel gabungan, supaya aman saat digeser dan diimport lagi."""
    for nRow, nHeight in ((nTITLE_ROW, 34), (nNOTE_ROW, 22)):
        pSheet.row_dimensions[nRow].height = nHeight
        for i in range(1, pCols + 1):
            pSheet.cell(nRow, i).fill = fill(sNAVY)
    for nRow, sText, vFont in ((nTITLE_ROW, pTitle, Font(name=sFONT, size=18, bold=True, color="FFFFFF")), (nNOTE_ROW, pNote, Font(name=sFONT, size=10.5, color="C7D2E5"))):
        vCell = pSheet.cell(nRow, 1)
        vCell.value, vCell.data_type = sText, "s"  # nama log yang diawali '=' tetap teks
        vCell.font, vCell.alignment = vFont, vMIDDLE
    pSheet.sheet_view.showGridLines = False


def head_cell(pCell, pBand: str) -> None:
    sDark, sLight = vBANDS[pBand]
    pCell.font, pCell.fill = Font(name=sFONT, size=10.5, bold=True, color=sDark), fill(sLight)
    pCell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    pCell.border = Border(bottom=Side("medium", color=sDark), right=Side("thin", color="FFFFFF"))


def band_cell(pCell, pBand: str, pText: str = "") -> None:
    pCell.fill = fill(vBANDS[pBand][0])
    if pText:
        pCell.value, pCell.font, pCell.alignment = pText, Font(name=sFONT, size=10, bold=True, color="FFFFFF"), vMIDDLE


def color_rules(pSheet, pRange: str, pColors: dict[str, str]) -> None:
    """Warna ikut berubah saat nilainya diganti di Excel."""
    for sValue, sName in pColors.items():
        sBack, sInk = _CHIPS[sName]
        pSheet.conditional_formatting.add(pRange, CellIsRule(operator="equal", formula=[f'"{sValue}"'], fill=PatternFill("solid", bgColor=sBack), font=Font(color=sInk, bold=True)))


def print_setup(pSheet, pHeadRow: int) -> None:
    pSheet.page_setup.orientation, pSheet.page_setup.paperSize = "landscape", 9
    pSheet.page_setup.fitToWidth, pSheet.page_setup.fitToHeight = 1, 0
    pSheet.sheet_properties.pageSetUpPr.fitToPage = True
    pSheet.print_title_rows = f"{pHeadRow}:{pHeadRow}"
    pSheet.oddFooter.center.text = "&P / &N"
