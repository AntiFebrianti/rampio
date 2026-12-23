# =========================
# MERAPIKAN ISI SEL dari Excel orang lain ke bentuk yang dipakai website: tanggal, status, dan beberapa nama
# =========================
import re
from datetime import date, timedelta

from services.excel.columns import squash
from services.record.kinds import Kind

aMONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
vMONTHS = {**{s: n for n, s in enumerate(aMONTHS, 1)}, "mei": 5, "agu": 8, "ags": 8, "okt": 10, "des": 12}
vSAME = {  # tulisan lain -> nilai website, dicari setelah kecocokan persis
    "Status": {"pass": "PASSED", "ok": "PASSED", "passed": "PASSED", "fail": "FAILED", "failed": "FAILED", "notstarted": "OPEN", "notrun": "OPEN",
               "nottested": "OPEN", "new": "OPEN", "todo": "OPEN", "close": "CLOSED", "cancelled": "CLOSED", "canceled": "CLOSED", "wip": "IN PROGRESS",
               "onprogress": "IN PROGRESS", "ongoing": "IN PROGRESS", "readyforretest": "DONE", "fixed": "DONE", "reopen": "REOPENED"},
    "Priority": {"med": "Medium", "mid": "Medium", "normal": "Medium"},
}
vSAME["RetestStatus"] = vSAME["Status"]


def read_date(pText: str) -> str:
    """Hari ditulis sebelum bulan (23/12/2026). '' = tidak terbaca."""
    sText = re.split(r"[ T]\d{1,2}:\d{2}", pText.strip())[0].strip()
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", sText):
        nYear, nMonth, nDay = map(int, m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})", sText):
        nDay, nMonth, nYear = map(int, m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[-/ ]+([A-Za-z]{3,9})[-/, ]+(\d{4}|\d{2})", sText):
        nDay, nMonth, nYear = int(m[1]), vMONTHS.get(m[2][:3].lower(), 0), int(m[3])
    elif re.fullmatch(r"[34]\d{4}|5[0-5]\d{3}", sText):  # tanggal yang tersimpan sebagai angka Excel
        return (date(1899, 12, 30) + timedelta(days=int(sText))).isoformat()
    else:
        return ""
    try:
        return date(nYear + 2000 if nYear < 100 else nYear, nMonth, nDay).isoformat()
    except ValueError:
        return ""


def tidy(pKind: Kind, pKey: str, pText: str) -> str:
    """Nilai yang tidak dikenali dikembalikan apa adanya, supaya pemeriksaan berikutnya bisa menunjukkannya ke user."""
    vField = pKind.vFields[pKey]
    if not pText.strip():
        return ""
    if vField.sType == "DATE":
        return read_date(pText) or pText
    if vField.sType == "MULTI":
        return ", ".join(s.strip() for s in re.split(r"[,;\n]| / | & ", pText) if s.strip())
    if aChoices := pKind.vChoices.get(pKey):
        sFind = squash(pText)
        if sHit := next((s for s in aChoices if squash(s) == sFind), ""):
            return sHit
        return vSAME.get(pKey, {}).get(sFind, " ".join(pText.split()))
    return pText


def split_status(pKind: Kind, pValues: dict) -> bool:
    """Log tes di Excel lain sering hanya punya satu kolom status. DONE / REOPENED di sana berarti: pernah FAILED, sekarang di tahap perbaikan."""
    if pKind.bTest and pValues.get("Status") in ("IN PROGRESS", "DONE", "REOPENED") and not pValues.get("RetestStatus"):
        pValues["RetestStatus"], pValues["Status"] = pValues["Status"], "FAILED"
        return True
    return False
