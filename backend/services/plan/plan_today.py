# =========================
# FASE HARI INI untuk banyak project sekaligus (halaman Projects). Angkanya sama dengan halaman Timeline, tetapi semua datanya diambil dalam paling banyak empat permintaan.
# State: RUN = ada fase yang mencakup hari ini, LATE = tidak ada, tetapi fase sebelumnya belum 100%, NEXT = menunggu fase berikutnya, DONE = semua selesai
# =========================
from datetime import date

from core.database import sCOL_LOGS, sCOL_PHASES, sCOL_SCENARIOS
from core.parallel import together
from core.timeutil import today
from services.plan import plan_calc
from services.plan.workdays import Calendar
from services.record.flow import final_status
from services.record.kinds import aTEST_TYPES

_vGROUP = {s: f"${s}" for s in ("IPROJID", "VKIND", "VSTATUS", "VRETSTAT")}


def _counts(pDb, pIds: list[int]) -> dict[tuple[int, str], list[tuple[str, int]]]:
    """{(project, kode log): [(hasil akhir, jumlah)]}"""
    vOut: dict[tuple[int, str], list] = {}
    for v in pDb[sCOL_SCENARIOS].aggregate([
        {"$match": {"IPROJID": {"$in": pIds}, "BACTIVE": "Y"}},
        {"$group": {"_id": dict(_vGROUP), "N": {"$sum": 1}}},
    ]):
        sStatus = final_status(v["_id"], True)
        if sStatus != "CLOSED":
            vOut.setdefault((v["_id"]["IPROJID"], v["_id"]["VKIND"]), []).append((sStatus, v["N"]))
    return vOut


def _newer(pDb, pPhases: list[dict], pLinks: dict[int, list[dict]]) -> set[int]:
    """Fase yang sudah dikonfirmasi selesai, tetapi sesudahnya ada skenario baru."""
    vFrom = {(v["IPROJID"], v["VLOGCD"]): (p["OCLOSE"]["OLAST"].get(v["VLOGCD"], 0), p["IPHASEID"]) for p in pPhases if p.get("OCLOSE") for v in pLinks.get(p["IPHASEID"], [])}
    if not vFrom:
        return set()
    aRows = pDb[sCOL_SCENARIOS].aggregate([
        {"$match": {"BACTIVE": "Y", "$or": [{"IPROJID": i, "VKIND": s, "INUMBER": {"$gt": n}} for (i, s), (n, _) in vFrom.items()]}},
        {"$group": {"_id": dict(_vGROUP)}},
    ])
    return {vFrom[(v["_id"]["IPROJID"], v["_id"]["VKIND"])][1] for v in aRows if final_status(v["_id"], True) != "CLOSED"}


def _logs(pLogs: list[dict], pCounts: dict, pNew: bool) -> dict:
    """Bentuknya sama dengan plan_logs.phase_logs. nNew cukup 0 atau lebih, karena hanya itu yang dipakai."""
    vSum = {"nAll": 0, "nOk": 0, "nNew": int(pNew)}
    for v in pLogs:
        for sStatus, n in pCounts.get((v["IPROJID"], v["VLOGCD"]), []):
            vSum["nAll"] += n
            vSum["nOk"] += n if sStatus == "PASSED" else 0
    return {"aLogs": [{"IsTest": True} for _ in pLogs], **vSum}


def _pick(pPhases: list[dict], pDay: str) -> dict:
    aNow = sorted((v for v in pPhases if v["Start"] <= pDay <= v["End"]), key=lambda v: (v["Progress"] >= 100, v["End"], v["PhaseId"]))
    aLate = sorted((v for v in pPhases if v["End"] < pDay and v["Progress"] < 100), key=lambda v: (v["End"], v["PhaseId"]))
    aNext = sorted((v for v in pPhases if v["Start"] > pDay), key=lambda v: (v["Start"], v["PhaseId"]))
    sState, aRows = next((x for x in (("RUN", aNow), ("LATE", aLate), ("NEXT", aNext)) if x[1]), ("DONE", sorted(pPhases, key=lambda v: v["End"])[-1:]))
    fnRow = lambda v: {"Name": v["Name"], "Progress": v["Progress"], "Start": v["Start"], "End": v["End"]}
    return {"State": sState, **fnRow(aRows[0]), "Others": [fnRow(v) for v in (aRows[1:] if sState == "RUN" else [])], "Late": [fnRow(v) for v in aLate]}


def read(pDb, pProjects: list[dict]) -> dict[int, dict]:
    """Hanya project yang punya Timeline dan fase. Yang lain tidak ada di hasilnya."""
    vPlans = {v["IPROJID"]: v["OPLAN"] for v in pProjects if v.get("OPLAN")}
    if not vPlans:
        return {}
    vIn = {"IPROJID": {"$in": list(vPlans)}}
    aPhases, aLogs, vCounts = together(lambda: list(pDb[sCOL_PHASES].find(vIn)), lambda: list(pDb[sCOL_LOGS].find({**vIn, "VTYPE": {"$in": list(aTEST_TYPES)}}, {"IPROJID": 1, "IPHASEID": 1, "VLOGCD": 1})),
                                       lambda: _counts(pDb, list(vPlans)))
    dToday, vCals, vLinks, vOut = date.fromisoformat(today()), {i: Calendar(v) for i, v in vPlans.items()}, {}, {}
    for v in aLogs:
        vLinks.setdefault(v.get("IPHASEID") or 0, []).append(v)
    aNewer = _newer(pDb, aPhases, vLinks)
    for p in aPhases:
        i = p["IPROJID"]
        vOut.setdefault(i, []).append(plan_calc.phase_res(vCals[i], p, vPlans[i]["VMETHOD"], dToday, _logs(vLinks.get(p["IPHASEID"], []), vCounts, p["IPHASEID"] in aNewer)))
    return {i: _pick(a, dToday.isoformat()) for i, a in vOut.items()}
