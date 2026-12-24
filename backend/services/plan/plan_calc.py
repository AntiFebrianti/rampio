# =========================
# HITUNGAN TIMELINE: persen, rencana sampai hari ini, dan status. Satu tempat, dipakai halaman Timeline dan nanti laporan.
#   AVERAGE = rata-rata semua aktivitas   DAYS = aktivitas yang lebih lama lebih berbobot   MANUAL = bobot diisi per fase
# Milestone tidak ikut persen, karena hanya penanda tanggal. Fase tanpa aktivitas memakai persennya sendiri.
# =========================
from datetime import date

aMETHODS = ("AVERAGE", "DAYS", "MANUAL")
_d = date.fromisoformat


def _status(pProgress: int, pStart: date, pEnd: date, pToday: date) -> str:
    if pProgress >= 100:
        return "DONE"
    if pEnd < pToday:
        return "LATE"
    return "PROGRESS" if pProgress > 0 or pStart <= pToday else "UPCOMING"


def _unit(pCal, pRow: dict, pToday: date) -> dict:
    """Satu bagian yang ikut dihitung. Rencana = hari kerja yang sudah lewat, hari ini belum dihitung."""
    dFrom, dTo = _d(pRow["DSTART"]), _d(pRow["DEND"])
    nDays = max(1, pCal.count(dFrom, dTo))
    if pToday > dTo:
        nGone = nDays
    elif pToday <= dFrom:
        nGone = 0
    else:
        nGone = pCal.count(dFrom, pToday) - pCal.is_work(pToday)
    return {"nDays": nDays, "nPlan": 100 * nGone / nDays, "nDone": pRow["IPROGRESS"]}


def _mean(pUnits: list[tuple[float, dict]], pKey: str) -> int:
    """Dibulatkan ke bawah: 100% hanya bila semuanya selesai."""
    nWeight = sum(n for n, _ in pUnits)
    return int(sum(n * v[pKey] for n, v in pUnits) / nWeight + 1e-9) if nWeight else 0


def _phase(pCal, pPhase: dict, pMethod: str, pToday: date) -> tuple[dict, list[dict]]:
    aActs, aUnits = [], []
    for v in sorted(pPhase["AACTS"], key=lambda v: (v["DSTART"], v["DEND"], v["IACTID"])):
        if not v["BMILE"]:
            aUnits.append(_unit(pCal, v, pToday))
        aActs.append({
            "ActId": v["IACTID"], "Name": v["VNAME"], "Pic": v["VPIC"], "Notes": v["VNOTES"], "Start": v["DSTART"], "End": v["DEND"],
            "Days": pCal.count(_d(v["DSTART"]), _d(v["DEND"])), "Milestone": v["BMILE"], "Progress": v["IPROGRESS"], "Ver": v["IVER"],
            "Status": _status(v["IPROGRESS"], _d(v["DSTART"]), _d(v["DEND"]), pToday),
            "Outside": v["DSTART"] < pPhase["DSTART"] or v["DEND"] > pPhase["DEND"],
        })
    bOwn = not aUnits
    aUnits = aUnits or [_unit(pCal, pPhase, pToday)]
    aWeighted = [(v["nDays"] if pMethod == "DAYS" else 1, v) for v in aUnits]
    nDone = _mean(aWeighted, "nDone")
    return {
        "PhaseId": pPhase["IPHASEID"], "Name": pPhase["VNAME"], "Start": pPhase["DSTART"], "End": pPhase["DEND"],
        "Days": pCal.count(_d(pPhase["DSTART"]), _d(pPhase["DEND"])), "Weight": pPhase["IWEIGHT"], "Progress": nDone, "Planned": _mean(aWeighted, "nPlan"),
        "OwnProgress": bOwn, "Ver": pPhase["IVER"], "Status": _status(nDone, _d(pPhase["DSTART"]), _d(pPhase["DEND"]), pToday), "Activities": aActs,
    }, aUnits


def build(pCal, pPlan: dict, pPhases: list[dict], pToday: date) -> dict:
    """pPhases = isi tabel apa adanya. Hasilnya langsung ditampilkan website."""
    sMethod, aOut, aAll = pPlan["VMETHOD"], [], []
    for vPhase in sorted(pPhases, key=lambda v: (v["DSTART"], v["DEND"], v["IPHASEID"])):
        vRes, aUnits = _phase(pCal, vPhase, sMethod, pToday)
        aOut.append(vRes)
        if sMethod == "MANUAL":
            aAll.append((vRes["Weight"], {"nDone": vRes["Progress"], "nPlan": vRes["Planned"]}))
        else:
            aAll += [(v["nDays"] if sMethod == "DAYS" else 1, v) for v in aUnits]
    aItems = [v for p in aOut for v in p["Activities"]] + [p for p in aOut if not p["Activities"]]
    aNext = sorted((v for v in aItems if v.get("Milestone") and v["Progress"] < 100), key=lambda v: v["End"])
    dEnd, sLast = _d(pPlan["DEND"]), max((v["End"] for p in aOut for v in (p, *p["Activities"])), default="")
    return {
        "Phases": aOut,
        "Summary": {
            "Progress": _mean(aAll, "nDone"), "Planned": _mean(aAll, "nPlan"),
            "Current": [p["Name"] for p in aOut if p["Status"] in ("PROGRESS", "LATE")],
            "DaysLeft": pCal.count(pToday, dEnd) if pToday <= dEnd else -pCal.count(dEnd, pToday) + pCal.is_work(dEnd),
            "Total": len(aItems), "Done": sum(v["Status"] == "DONE" for v in aItems), "Late": sum(v["Status"] == "LATE" for v in aItems),
            "Milestone": {"Name": aNext[0]["Name"], "Date": aNext[0]["End"], "Late": aNext[0]["Status"] == "LATE"} if aNext else None,
            "LastDate": sLast, "OverEnd": sLast > pPlan["DEND"],
        },
    }
