# =========================
# HITUNGAN TIMELINE: persen, rencana sampai hari ini, dan status. Satu tempat, dipakai halaman Timeline dan nanti laporan.
#   AVERAGE = rata-rata semua aktivitas   DAYS = fase (dan aktivitas di dalamnya) berbobot menurut hari kerjanya   MANUAL = bobot diisi per fase
# Milestone tidak ikut persen, karena hanya penanda tanggal.
# Persen satu fase (Mode): LOG = dari hasil tes log yang terhubung   ACTS = dari aktivitasnya   OWN = diisi sendiri
# Fase yang punya log SIT / UAT / UT tidak pernah dihitung dari aktivitasnya: aktivitasnya hanya jadwal. Log yang masih kosong = OWN.
# Dari hasil tes berhenti di 99% sampai fasenya dikonfirmasi selesai (OCLOSE), karena skenarionya mungkin belum semua ditulis.
# =========================
from datetime import date

aMETHODS = ("AVERAGE", "DAYS", "MANUAL")
vNO_LOGS = {"aLogs": [], "nAll": 0, "nOk": 0, "nNew": 0}
_d = date.fromisoformat


def _status(pProgress: int, pStart: str, pEnd: str, pToday: date) -> str:
    if pProgress >= 100:
        return "DONE"
    if not pStart:  # tanggalnya belum pasti
        return "PROGRESS" if pProgress else "UPCOMING"
    if _d(pEnd) < pToday:
        return "LATE"
    return "PROGRESS" if pProgress > 0 or _d(pStart) <= pToday else "UPCOMING"


def _unit(pCal, pRow: dict, pToday: date) -> dict:
    """Satu bagian yang ikut dihitung. Rencana = hari kerja yang sudah lewat, hari ini belum dihitung."""
    if not pRow["DSTART"]:
        return {"nDays": 1, "nPlan": 0, "nDone": pRow["IPROGRESS"]}  # belum bertanggal: belum bisa disebut terlambat
    dFrom, dTo = _d(pRow["DSTART"]), _d(pRow["DEND"])
    nDays = max(1, pCal.count(dFrom, dTo))
    if pToday > dTo:
        nGone = nDays
    elif pToday <= dFrom:
        nGone = 0
    else:
        nGone = pCal.count(dFrom, pToday) - pCal.is_work(pToday)
    return {"nDays": nDays, "nPlan": 100 * nGone / nDays, "nDone": pRow["IPROGRESS"]}


def _exact(pUnits: list[tuple[float, dict]], pKey: str) -> float:
    nWeight = sum(n for n, _ in pUnits)
    return sum(n * v[pKey] for n, v in pUnits) / nWeight if nWeight else 0


def _mean(pUnits: list[tuple[float, dict]], pKey: str) -> int:
    """Dibulatkan ke bawah: 100% hanya bila semuanya selesai."""
    return int(_exact(pUnits, pKey) + 1e-9)


def _from_logs(pPhase: dict, pLogs: dict, pToday: date) -> int:
    """Selama masa fase: selalu hasil tes, 100% hanya bila semuanya PASSED dan sudah dikonfirmasi.
    Sudah lewat dan dikonfirmasi setelahnya (BFINAL): 100%, walaupun log-nya tidak diperbarui lagi. Skenario baru setelah konfirmasi membatalkannya."""
    nDone, vClose = min(99, 100 * pLogs["nOk"] // pLogs["nAll"]), pPhase.get("OCLOSE")
    if not vClose or pPhase.get("BREOPEN") or pLogs["nNew"]:
        return nDone
    bFinal = vClose.get("BFINAL", vClose["DAT"].date().isoformat() > pPhase["DEND"]) and _d(pPhase["DEND"]) < pToday
    return 100 if bFinal or pLogs["nOk"] == pLogs["nAll"] else nDone


def phase_res(pCal, pPhase: dict, pMethod: str, pToday: date, pLogs: dict | None = None) -> dict:
    return _phase(pCal, pPhase, pMethod, pToday, pLogs or dict(vNO_LOGS))[0]


def _phase(pCal, pPhase: dict, pMethod: str, pToday: date, pLogs: dict) -> tuple[dict, list[tuple[float, dict]]]:
    """Hasil: (yang ditampilkan, [(bobot, bagian)] untuk persen project)"""
    aActs, aUnits = [], []
    for v in sorted(pPhase["AACTS"], key=lambda v: (v["DSTART"] or "9", v["DEND"], v["IACTID"])):
        if not v["BMILE"]:
            aUnits.append(_unit(pCal, v, pToday))
        aActs.append({
            "ActId": v["IACTID"], "Name": v["VNAME"], "Pic": v["VPIC"], "Notes": v["VNOTES"], "Start": v["DSTART"], "End": v["DEND"],
            "Days": pCal.count(_d(v["DSTART"]), _d(v["DEND"])) if v["DSTART"] else 0, "Doc": v.get("BDOC", False), "Sign": v.get("BSIGN", False), "Milestone": v["BMILE"], "Progress": v["IPROGRESS"], "Ver": v["IVER"],
            "Status": _status(v["IPROGRESS"], v["DSTART"], v["DEND"], pToday),
            "Outside": bool(v["DSTART"]) and (v["DSTART"] < pPhase["DSTART"] or v["DEND"] > pPhase["DEND"]),
        })
    bTests = any(v["IsTest"] for v in pLogs["aLogs"])
    sMode = "LOG" if pLogs["nAll"] else "ACTS" if aUnits and not bTests else "OWN"
    if sMode != "ACTS":
        aUnits = [{**_unit(pCal, pPhase, pToday), **({"nDone": _from_logs(pPhase, pLogs, pToday)} if sMode == "LOG" else {})}]
    bReopen, vClose = bool(pPhase.get("BREOPEN")), pPhase.get("OCLOSE")
    if bReopen and sMode != "ACTS":
        aUnits[0]["nDone"] = min(99, aUnits[0]["nDone"])
    aWeighted = [(v["nDays"] if pMethod == "DAYS" else 1, v) for v in aUnits]
    nDone = min(99 if bReopen else 100, _mean(aWeighted, "nDone"))
    if pMethod == "DAYS":  # di dalam fase menurut lama aktivitas, antarfase menurut lama fasenya
        nDays = max(1, pCal.count(_d(pPhase["DSTART"]), _d(pPhase["DEND"])))
        aParts = [(nDays, {"nDone": min(99 if bReopen else 100, _exact(aWeighted, "nDone")), "nPlan": _exact(aWeighted, "nPlan")})]
    elif pMethod == "MANUAL":
        aParts = [(pPhase["IWEIGHT"], {"nDone": nDone, "nPlan": _mean(aWeighted, "nPlan")})]
    else:
        aParts = aWeighted
    return {
        "PhaseId": pPhase["IPHASEID"], "Name": pPhase["VNAME"], "Group": pPhase.get("VGROUP") or "", "Start": pPhase["DSTART"], "End": pPhase["DEND"],
        "Days": pCal.count(_d(pPhase["DSTART"]), _d(pPhase["DEND"])), "Weight": pPhase["IWEIGHT"], "Progress": nDone, "Planned": _mean(aWeighted, "nPlan"),
        "Mode": sMode, "Logs": pLogs["aLogs"], "Reopened": bReopen, "Locked": nDone >= 100 and _d(pPhase["DEND"]) < pToday,
        "Closed": {"By": vClose["VNAME"], "At": vClose["DAT"]} if vClose and nDone >= 100 and sMode != "ACTS" else None, "Ver": pPhase["IVER"], "Status": _status(nDone, pPhase["DSTART"], pPhase["DEND"], pToday), "Activities": aActs,
    }, aParts


def _group(pPhase: dict) -> str:
    return pPhase.get("VGROUP") or f"#{pPhase['IPHASEID']}"


def _group_res(pName: str, pRows: list[tuple[dict, list]], pToday: date) -> dict:
    """Judul kelompok: tanggal dan persennya selalu dihitung dari fase di dalamnya."""
    aPhases, aParts = [v for v, _ in pRows], [x for _, a in pRows for x in a]
    sStart, sEnd = min(v["Start"] for v in aPhases), max(v["End"] for v in aPhases)
    nDone = min(99 if any(v["Progress"] < 100 for v in aPhases) else 100, _mean(aParts, "nDone"))
    return {"Name": pName, "Start": sStart, "End": sEnd, "Progress": nDone, "Status": "LATE" if any(v["Status"] == "LATE" for v in aPhases) else _status(nDone, sStart, sEnd, pToday)}


def build(pCal, pPlan: dict, pPhases: list[dict], pToday: date, pLogs: dict[int, dict]) -> dict:
    """pPhases = isi tabel apa adanya. pLogs = {nomor fase: hasil plan_logs.phase_logs}. Hasilnya langsung ditampilkan website."""
    sMethod, aOut, aAll, vParts = pPlan["VMETHOD"], [], [], {}
    # Urut tanggal mulai, tetapi fase satu kelompok selalu berdampingan
    vFirst: dict[str, tuple] = {}
    for v in sorted(pPhases, key=lambda v: (v["DSTART"], v["IPHASEID"])):
        vFirst.setdefault(_group(v), (v["DSTART"], v["IPHASEID"]))
    for vPhase in sorted(pPhases, key=lambda v: (vFirst[_group(v)], v["DSTART"], v["IPHASEID"])):
        vRes, aParts = _phase(pCal, vPhase, sMethod, pToday, pLogs.get(vPhase["IPHASEID"]) or dict(vNO_LOGS))
        aOut.append(vRes)
        aAll += aParts
        if vRes["Group"]:
            vParts.setdefault(vRes["Group"], []).append((vRes, aParts))
    aItems = [v for p in aOut for v in p["Activities"]] + [p for p in aOut if not p["Activities"]]
    aNext = sorted((v for v in aItems if v.get("Milestone") and v["End"] and v["Progress"] < 100), key=lambda v: v["End"])
    dEnd, sLast = _d(pPlan["DEND"]), max((v["End"] for p in aOut for v in (p, *p["Activities"])), default="")
    return {
        "Phases": aOut, "Groups": [_group_res(s, a, pToday) for s, a in vParts.items()],
        "Summary": {
            "Progress": min(99 if any(p["Progress"] < 100 for p in aOut) else 100, _mean(aAll, "nDone")), "Planned": _mean(aAll, "nPlan"),
            "Current": [p["Name"] for p in aOut if p["Status"] in ("PROGRESS", "LATE")],
            "DaysLeft": pCal.count(pToday, dEnd) if pToday <= dEnd else -pCal.count(dEnd, pToday) + pCal.is_work(dEnd),
            "Total": len(aItems), "Done": sum(v["Status"] == "DONE" for v in aItems), "Late": sum(v["Status"] == "LATE" for v in aItems),
            "Milestone": {"Name": aNext[0]["Name"], "Date": aNext[0]["End"], "Late": aNext[0]["Status"] == "LATE"} if aNext else None,
            "LastDate": sLast, "OverEnd": sLast > pPlan["DEND"],
        },
    }
