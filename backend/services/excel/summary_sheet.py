# =========================
# LEMBAR RINGKASAN: angka besar, tabel per log, dan grafik. Cara menghitungnya sama dengan Overview di website.
# Angkanya sengaja bukan rumus, supaya tetap terbaca di Protected View dan pratinjau HP.
# =========================
from collections import Counter

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.text import RichText
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.styles import Alignment, Border, Font, Side

from services.excel import style as st
from services.record.flow import final_status

sSUMMARY = "Log Summary"
aPARTS = (("Passed", "16A34A"), ("Waiting Retest", "3B82F6"), ("To Fix", "EA580C"), ("Not Tested", "94A3B8"), ("Closed", "CBD5E1"))
_HEADS = ("Log", "Total", *(s for s, _ in aPARTS), "Pass Rate")


def split(pRows: list[dict], pTest: bool) -> dict[str, int]:
    vCount = Counter(final_status(v, pTest) for v in pRows)
    vOut = {"Passed": vCount["PASSED"], "Waiting Retest": vCount["DONE"], "Not Tested": vCount["OPEN"] if pTest else 0, "Closed": vCount["CLOSED"]}
    return {**vOut, "To Fix": len(pRows) - sum(vOut.values())}


def pass_rate(pParts: dict[str, int]) -> float | None:
    """CLOSED tidak ikut dihitung. Dibulatkan ke bawah, jadi 99,6% tidak tampil sebagai 100%."""
    nWorked = sum(pParts.values()) - pParts["Closed"]
    return pParts["Passed"] * 100 // nWorked / 100 if nWorked else None


def _tile(pSheet, pCol: int, pLabel: str, pValue, pColor: str, pFormat: str = "#,##0") -> None:
    vNumber, vLabel = pSheet.cell(4, pCol, pValue), pSheet.cell(5, pCol, pLabel)
    vNumber.font, vNumber.number_format = Font(name=st.sFONT, size=22, bold=True, color=pColor), pFormat
    vLabel.font = Font(name=st.sFONT, size=10, color=st.sMUTED)
    for vCell in (vNumber, vLabel):
        vCell.fill, vCell.alignment = st.fill("F6F8FB"), Alignment(horizontal="center", vertical="center")
        vCell.border = Border(left=Side("medium", color="FFFFFF"), right=Side("medium", color="FFFFFF"))
    vNumber.border = Border(top=Side("thick", color=pColor), left=Side("medium", color="FFFFFF"), right=Side("medium", color="FFFFFF"))


def _labels(pColor: str) -> DataLabelList:
    """Angka di dalam batang, memakai format selnya: nol tidak ditulis."""
    vText = CharacterProperties(sz=1000, b=True, solidFill=pColor)
    vOut = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False)
    vOut.txPr = RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=vText), endParaRPr=vText)])
    return vOut


def write_summary(pBook, pTitle: str, pNote: str, pLogs: list[tuple[str, dict[str, int]]]) -> None:
    """pLogs = [(nama lembar, hasil split)]"""
    vSheet = pBook.create_sheet(sSUMMARY)
    st.banner(vSheet, len(_HEADS), pTitle, pNote)
    vAll = {s: sum(v[s] for _, v in pLogs) for s, _ in aPARTS}
    vSheet.row_dimensions[3].height, vSheet.row_dimensions[4].height, vSheet.row_dimensions[5].height = 10, 38, 22
    for i, nWidth in enumerate((28, *[16] * (len(_HEADS) - 1)), 1):
        vSheet.column_dimensions[chr(64 + i)].width = nWidth
    # Urutannya sama dengan kolom tabel di bawahnya
    _tile(vSheet, 1, "Log" if len(pLogs) == 1 else "Logs", len(pLogs), st.sNAVY)
    _tile(vSheet, 2, "Total", sum(vAll.values()), st.sNAVY)
    nRate = pass_rate(vAll)
    _tile(vSheet, len(_HEADS), "Pass Rate", "-" if nRate is None else nRate, "16A34A", "0%")
    for i, (sPart, sColor) in enumerate(aPARTS, 3):
        _tile(vSheet, i, sPart, vAll[sPart], "64748B" if sPart in ("Not Tested", "Closed") else sColor)

    for i, sHead in enumerate(_HEADS, 1):
        vCell = vSheet.cell(7, i, sHead)
        st.head_cell(vCell, "Details")
        vCell.alignment = st.vMIDDLE if i == 1 else Alignment(horizontal="center", vertical="center")
    vSheet.row_dimensions[7].height = 24
    for nRow, (sName, vParts) in enumerate(pLogs, 8):
        nRate = pass_rate(vParts)
        for i, vValue in enumerate((sName, sum(vParts.values()), *(vParts[s] for s, _ in aPARTS), "-" if nRate is None else nRate), 1):
            vCell = vSheet.cell(nRow, i)
            vCell.value = vValue
            vCell.font, vCell.border, vCell.number_format = st.vTEXT, st.vBORDER, "0;;;@"
            vCell.alignment = st.vMIDDLE if i == 1 else Alignment(horizontal="center", vertical="center")
        vSheet.cell(nRow, 1).data_type, vSheet.cell(nRow, len(_HEADS)).number_format = "s", "0%"
        vSheet.cell(nRow, 1).hyperlink = f"#'{sName.replace(chr(39), chr(39) * 2)}'!A1"
        vSheet.cell(nRow, 1).font = st.vLINK
        vSheet.row_dimensions[nRow].height = 21

    nLast = 7 + len(pLogs)
    vChart = BarChart()
    vChart.type, vChart.grouping, vChart.overlap, vChart.gapWidth = "bar", "stacked", 100, 55
    vChart.add_data(Reference(vSheet, min_col=3, max_col=2 + len(aPARTS), min_row=7, max_row=nLast), titles_from_data=True)
    vChart.set_categories(Reference(vSheet, min_col=1, min_row=8, max_row=nLast))
    for vSeries, (sPart, sColor) in zip(vChart.series, aPARTS):
        vSeries.graphicalProperties.solidFill = sColor
        vSeries.graphicalProperties.line.solidFill = "FFFFFF"
        vSeries.dLbls = _labels("1E293B" if sPart in ("Not Tested", "Closed") else "FFFFFF")
    vChart.x_axis.scaling.orientation = "maxMin"  # urutan log sama dengan tabelnya
    vChart.x_axis.delete, vChart.y_axis.delete = False, True  # angkanya sudah tertulis di batangnya
    vChart.y_axis.majorGridlines = None
    vChart.legend.position, vChart.legend.overlay, vChart.roundedCorners = "b", False, False
    vChart.width, vChart.height = 26, max(6.5, 3.4 + len(pLogs) * 1.15)
    vSheet.add_chart(vChart, f"A{nLast + 2}")
    vSheet.sheet_properties.tabColor = st.sNAVY
    st.print_setup(vSheet, 7)
    vSheet.page_setup.fitToHeight = 1
