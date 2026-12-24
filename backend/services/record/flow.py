# =========================
# ALUR PERBAIKAN & RETEST:  IN PROGRESS -> DONE (menunggu retest) -> PASSED, atau REOPENED -> putaran berikutnya
# PIC dan tanggal terisi otomatis bila dikosongkan, tetapi bisa diubah (hasil tes client kadang dicatatkan tim).
# =========================
from core.timeutil import today
from services.record.kinds import Kind, sRISK

aROUND = ("FixedDate", "RetestBy", "RetestDate", "RetestNote")  # dikosongkan setiap putaran baru


def apply_flow(pKind: Kind, pNow: dict, pAll: dict, pName: str, pFill: bool = True) -> tuple[dict, dict | None]:
    """pNow = nilai sebelum disimpan, pAll = nilai yang akan disimpan (diubah langsung).
    pFill=False (import): PIC dan tanggal yang kosong dibiarkan kosong, karena yang mengimport bukan yang mengetes hari ini.
    Hasil: (field database tambahan, putaran yang selesai dan harus diarsipkan)."""
    sToday, vRound = today(), None
    if pKind.sType == sRISK:  # tidak ada perbaikan dan retest: hanya terbuka atau ditutup
        return ({} if pNow.get("Status") == pAll["Status"] else {"VENDDT": sToday if pAll["Status"] == "CLOSED" and pFill else ""}), None

    def fill(pKey: str, pValue: str) -> None:
        if pFill and not pAll.get(pKey):
            pAll[pKey] = pValue

    if pKind.bTest:
        if pAll["Status"] != pNow.get("Status"):
            if pAll["Status"] in ("PASSED", "FAILED"):
                fill("Pic", pName)
                fill("TestDate", sToday)
            elif pAll["Status"] == "OPEN" and pAll["TestDate"] == pNow.get("TestDate"):
                pAll["TestDate"] = ""
        if pAll["Status"] != "FAILED":
            pAll["RetestStatus"] = ""
        else:
            pAll["RetestStatus"] = pAll["RetestStatus"] or "IN PROGRESS"

    sNew, sOld = pAll[pKind.sFlow], pNow.get(pKind.sFlow) or ""
    if sNew != sOld:
        if sOld == "REOPENED" and sNew in ("IN PROGRESS", "DONE"):
            vRound = {"FixedBy": pNow["PicSolving"], "Result": "REOPENED", **{s: pNow[s] for s in aROUND}}
            for s in aROUND:  # yang baru saja diisi user untuk putaran baru tidak ikut dikosongkan
                pAll[s] = "" if pAll[s] == pNow[s] else pAll[s]
        if sNew in ("DONE", "PASSED", "REOPENED"):
            fill("PicSolving", pName)
            # Hasil retest kemarin baru dicatat hari ini: perbaikannya paling lambat kemarin juga
            fill("FixedDate", min(sToday, pAll["RetestDate"]) if pAll.get("RetestDate") and pAll["RetestDate"] != pNow.get("RetestDate") else sToday)
        if sNew in ("PASSED", "REOPENED"):
            fill("RetestBy", pName)
            fill("RetestDate", sToday)
        elif sOld in ("PASSED", "REOPENED") and not vRound:  # hasil retest dibatalkan
            for s in ("RetestBy", "RetestDate", "RetestNote"):
                pAll[s] = "" if pAll[s] == pNow[s] else pAll[s]
        if sNew in ("OPEN", "IN PROGRESS") and pAll["FixedDate"] == pNow.get("FixedDate"):
            pAll["FixedDate"] = ""

    sEnd = ""
    if pAll["Status"] == "CLOSED":
        sEnd = sToday if pFill else ""
    elif sNew == "PASSED":
        sEnd = pAll["RetestDate"]
    elif pKind.bTest and pAll["Status"] == "PASSED":
        sEnd = pAll["TestDate"]
    vExtra = {} if pNow.get("Status") == pAll["Status"] == "CLOSED" else {"VENDDT": sEnd}
    return vExtra, vRound


def final_status(pRow: dict, pTest: bool) -> str:
    """Hasil akhir. Tes yang FAILED lalu lulus retest = PASSED. pRow memakai nama field database."""
    if pTest and pRow["VSTATUS"] == "FAILED":
        sRetest = pRow.get("VRETSTAT") or ""
        return "FAILED" if sRetest in ("", "IN PROGRESS") else sRetest
    return pRow["VSTATUS"]
