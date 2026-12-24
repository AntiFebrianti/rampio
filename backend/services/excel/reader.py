# =========================
# MEMBACA FILE EXCEL menjadi teks polos. File tidak pernah disimpan di server.
# =========================
import zipfile
from datetime import date, datetime, time
from io import BytesIO

from openpyxl import load_workbook

from core.errors import AppError
from services.excel.columns import aOWN_SHEETS, match_headers
from services.record.kinds import Kind

nMAX_BYTES = 4 * 1024 * 1024       # batas Vercel 4,5 MB per permintaan
nMAX_UNPACKED = 80 * 1024 * 1024   # xlsx adalah zip: file kecil bisa mengembang sangat besar
nMAX_TEXT = 3_500_000
nMAX_ROWS, nMAX_COLS, nHEAD_ROWS = 2000, 80, 20


def _text(pValue) -> str:
    if pValue is None:
        return ""
    if isinstance(pValue, bool):
        return "Yes" if pValue else "No"
    if isinstance(pValue, datetime):
        return pValue.date().isoformat() if pValue.time() == time() else pValue.isoformat(sep=" ", timespec="minutes")
    if isinstance(pValue, date):
        return pValue.isoformat()
    if isinstance(pValue, float):
        return f"{pValue:.10f}".rstrip("0").rstrip(".")  # 0.1 + 0.2 di Excel = 0.30000000000000004
    return str(pValue).strip()


def _open(pData: bytes):
    if len(pData) > nMAX_BYTES:
        raise AppError(422, "XLS_BIG", n=nMAX_BYTES // 1024 // 1024)
    try:
        with zipfile.ZipFile(BytesIO(pData)) as vZip:
            if sum(v.file_size for v in vZip.infolist()) > nMAX_UNPACKED:
                raise AppError(422, "XLS_BIG", n=nMAX_BYTES // 1024 // 1024)
        return load_workbook(BytesIO(pData), data_only=True, keep_links=False)
    except AppError:
        raise
    except Exception as vError:  # file rusak, berpassword, atau .xls lama: openpyxl melempar banyak jenis error
        raise AppError(422, "XLS_BAD") from vError


def _grid(pSheet) -> list[tuple[int, list[str]]]:
    """[(nomor baris Excel, isi)] tanpa baris kosong. Sel gabungan diisi ke semua barisnya (umum untuk kolom Module)."""
    aRows = {}
    for n, aCells in enumerate(pSheet.iter_rows(max_col=min(pSheet.max_column or 1, nMAX_COLS), max_row=min(pSheet.max_row or 1, 50_000), values_only=True), 1):
        aRows[n] = [_text(v) for v in aCells]
    for vRange in pSheet.merged_cells.ranges:
        if vRange.min_row in aRows and vRange.min_col <= len(aRows[vRange.min_row]):
            sText = aRows[vRange.min_row][vRange.min_col - 1]
            for n in range(vRange.min_row + 1, vRange.max_row + 1):
                if n in aRows:
                    aRows[n][vRange.min_col - 1] = sText
    return [(n, a) for n, a in aRows.items() if any(a)]


def _find_header(pKind: Kind, pRows: list[tuple[int, list[str]]]) -> int:
    """Baris judul = yang paling banyak dikenali di antara baris-baris awal."""
    aTop = pRows[:nHEAD_ROWS]
    nBest, aBest = max(((len(match_headers(pKind, a)), a) for _, a in aTop), key=lambda x: x[0], default=(0, []))
    if nBest >= 2:
        return next(n for n, a in aTop if a is aBest)
    return next((n for n, a in aTop if sum(map(bool, a)) >= 2), aTop[0][0] if aTop else 0)


def read_file(pKind: Kind, pData: bytes, pSheet: str = "", pHeader: int = 0) -> dict:
    """Semua lembar + usulan pasangan kolom. pSheet & pHeader: baris judul yang dipilih user untuk satu lembar."""
    vBook = _open(pData)
    aSheets, nText = [], 0
    for vSheet in vBook.worksheets:
        if vSheet.title in aOWN_SHEETS or vSheet.sheet_state != "visible":
            continue
        aRows = _grid(vSheet)
        nHeader = pHeader if pSheet == vSheet.title and pHeader else _find_header(pKind, aRows)
        aHead = next((a for n, a in aRows if n == nHeader), [])
        aData = [(n, a) for n, a in aRows if n > nHeader]
        if len(aData) > nMAX_ROWS and (pSheet in ("", vSheet.title)):
            aData, bCut = aData[:nMAX_ROWS], True
        else:
            bCut = False
        nText += sum(len(s) for _, a in aData for s in a)
        aSheets.append({
            "Name": vSheet.title, "Header": nHeader, "Headers": aHead, "Map": match_headers(pKind, aHead), "Cut": bCut,
            "Top": [{"No": n, "Text": " | ".join(s for s in a if s)[:90]} for n, a in aRows[:nHEAD_ROWS]],
            "Rows": [{"No": n, "Cells": a} for n, a in aData],
        })
    if nText > nMAX_TEXT:
        raise AppError(422, "XLS_BIG", n=nMAX_BYTES // 1024 // 1024)
    if not any(v["Rows"] for v in aSheets):
        raise AppError(422, "XLS_EMPTY")
    return {"Sheets": aSheets, "MaxRows": nMAX_ROWS}
