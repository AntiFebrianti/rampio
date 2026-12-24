# =========================
# URUTAN TANGGAL. Mencatat kejadian kemarin boleh, tetapi urutannya harus masuk akal dan yang sudah terjadi tidak boleh di masa depan.
# Hanya tanggal yang sedang diubah yang diperiksa, jadi data lama tetap bisa diedit. Sama dengan frontend/src/features/records/dateRules.js
# =========================
from datetime import date

from core.i18n import tr
from core.timeutil import today
from services.record.kinds import Kind

aHAPPENED = ("RaisedDate", "TestDate", "FixedDate", "RetestDate")
# (lebih dulu, sesudahnya). Hari yang sama selalu boleh
aORDER = (("RaisedDate", "TargetDate"), ("RaisedDate", "FixedDate"), ("RaisedDate", "RetestDate"), ("TestDate", "TargetDate"), ("TestDate", "FixedDate"),
          ("TestDate", "RetestDate"), ("FixedDate", "RetestDate"))


def _show(pDay: str) -> str:
    return date.fromisoformat(pDay).strftime("%d-%m-%Y")


def problems(pKind: Kind, pNow: dict, pAll: dict, pRounds: list[dict] = ()) -> list[tuple[list[str], str]]:
    """[(field yang salah, pesannya)]. pRounds = putaran perbaikan sebelumnya, termasuk yang baru saja diarsipkan."""
    fnOn = lambda s: s in pKind.vFields and s not in pKind.aHidden and pAll.get(s)
    fnNew = lambda s: pAll.get(s) != pNow.get(s)
    fnLabel = lambda s: pKind.vFields[s].sLabel
    aOut = [([s], tr("DATE_FUTURE", s=fnLabel(s))) for s in aHAPPENED if fnOn(s) and fnNew(s) and pAll[s] > today()]
    for sFirst, sNext in aORDER:
        if fnOn(sFirst) and fnOn(sNext) and (fnNew(sFirst) or fnNew(sNext)) and pAll[sNext] < pAll[sFirst]:
            aOut.append(([sNext] if fnNew(sNext) else [sFirst], tr("DATE_ORDER", b=fnLabel(sNext), a=fnLabel(sFirst), d=_show(pAll[sFirst]))))
    sLast = max((v.get("RetestDate") or "" for v in pRounds), default="")
    if sLast and fnOn("FixedDate") and fnNew("FixedDate") and pAll["FixedDate"] < sLast:
        aOut.append((["FixedDate"], tr("DATE_ROUND", b=fnLabel("FixedDate"), d=_show(sLast))))
    return aOut
