# =========================
# HUBUNGAN LOG DAN FASE. Disimpan di log (MSTLOGS.IPHASEID): satu log paling banyak di satu fase, satu fase boleh punya beberapa log.
# Hasil tes mengalir satu arah ke Timeline. Timeline tidak pernah mengubah isi log.
# Fase yang ditandai selesai menyimpan OCLOSE = {OLAST: {kode log: nomor data terakhir}, BFINAL: dikonfirmasi setelah tanggalnya lewat, VNAME, DAT}
# =========================
from datetime import date

from core.database import sCOL_LOGS, sCOL_PHASES
from core.errors import AppError
from core.timeutil import today
from services.plan import plan_calc
from services.plan.workdays import Calendar
from services.record.flow import final_status
from services.record.kinds import aTEST_TYPES, kind_of


def linked_logs(pDb, pProjectId: int) -> dict[int, list[dict]]:
    vOut: dict[int, list[dict]] = {}
    for v in pDb[sCOL_LOGS].find({"IPROJID": pProjectId}).sort("ILOGID", 1):
        vOut.setdefault(v.get("IPHASEID") or 0, []).append(v)
    return vOut


def _count(pDb, pLog: dict, pAfter: int = 0) -> dict:
    """nAll tidak memuat CLOSED (tidak akan dikerjakan), sama dengan pass rate di Overview. pAfter: hanya data bernomor lebih besar."""
    vKind = kind_of(pLog)
    nAll = nOk = nWait = 0
    for v in pDb[vKind.sCol].aggregate([
        {"$match": {"IPROJID": pLog["IPROJID"], "VKIND": pLog["VLOGCD"], "BACTIVE": "Y", **({"INUMBER": {"$gt": pAfter}} if pAfter else {})}},
        {"$group": {"_id": {"VSTATUS": "$VSTATUS", "VRETSTAT": "$VRETSTAT"}, "N": {"$sum": 1}}},
    ]):
        sStatus = final_status(v["_id"], vKind.bTest)
        nAll += v["N"] if sStatus != "CLOSED" else 0
        nOk += v["N"] if sStatus == "PASSED" else 0
        nWait += v["N"] if sStatus == "DONE" else 0
    return {"nAll": nAll, "nOk": nOk, "nWait": nWait}


def _from_counts(pCount: dict) -> dict:
    return {"nAll": sum(pCount.values()) - pCount.get("CLOSED", 0), "nOk": pCount.get("PASSED", 0), "nWait": pCount.get("DONE", 0)}


def _last(pDb, pLog: dict) -> int:
    vRow = next(iter(pDb[kind_of(pLog).sCol].find({"IPROJID": pLog["IPROJID"], "VKIND": pLog["VLOGCD"]}, {"INUMBER": 1}).sort("INUMBER", -1).limit(1)), None)
    return vRow["INUMBER"] if vRow else 0


def phase_logs(pDb, pPhase: dict, pLogs: list[dict], pCounts: dict | None = None) -> dict:
    """Bahan hitungan satu fase untuk plan_calc.build. pCounts = {kode log: Counter hasil akhir} bila sudah dihitung pemanggil."""
    aOut, vSum, vClose = [], {"nAll": 0, "nOk": 0, "nNew": 0}, pPhase.get("OCLOSE")
    for vLog in pLogs:
        bTest, v = vLog["VTYPE"] in aTEST_TYPES, _count(pDb, vLog) if pCounts is None else _from_counts(pCounts.get(vLog["VLOGCD"], {}))
        aOut.append({"Code": vLog["VLOGCD"], "Name": vLog["VLOGNM"], "Type": vLog["VTYPE"], "IsTest": bTest, "Total": v["nAll"], "Passed": v["nOk"], "Open": v["nAll"] - v["nOk"]})
        if not bTest:
            continue
        vSum["nAll"] += v["nAll"]
        vSum["nOk"] += v["nOk"]
        if vClose:
            nLast = vClose["OLAST"].get(vLog["VLOGCD"], 0)
            vSum["nNew"] += (_count(pDb, vLog, nLast) if nLast else v)["nAll"]
    return {"aLogs": aOut, **vSum}


def close_info(pDb, pName: str, pDate, pLogs: list[dict], pFinal: bool) -> dict:
    """Mencatat sampai data nomor berapa konfirmasinya berlaku."""
    return {"OLAST": {v["VLOGCD"]: _last(pDb, v) for v in pLogs if v["VTYPE"] in aTEST_TYPES}, "BFINAL": pFinal, "VNAME": pName, "DAT": pDate}


def locked_logs(pDb, pProject: dict, pOnly: str = "", pCounts: dict | None = None) -> set[str]:
    """pOnly = cukup periksa satu log. Log yang fasenya sudah 100% dan tanggal selesainya sudah lewat: tidak bisa ditambah sampai fasenya dibuka lagi."""
    vPlan = pProject.get("OPLAN")
    vLogs = linked_logs(pDb, pProject["IPROJID"]) if vPlan else {}
    vPast = {i: a for i, a in vLogs.items() if i and (not pOnly or any(v["VLOGCD"] == pOnly for v in a))}
    if not vPast:
        return set()
    vCal, dToday, aOut = Calendar(vPlan), date.fromisoformat(today()), set()
    for vPhase in pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"], "IPHASEID": {"$in": list(vPast)}, "DEND": {"$lt": today()}}):
        aLogs = vPast[vPhase["IPHASEID"]]
        if plan_calc.phase_res(vCal, vPhase, vPlan["VMETHOD"], dToday, phase_logs(pDb, vPhase, aLogs, pCounts))["Locked"]:
            aOut |= {v["VLOGCD"] for v in aLogs}
    return aOut


def check_open(pDb, pProject: dict, pLogCode: str) -> None:
    """Dipanggil sebelum menambah data ke log. Mengubah hasil dan retest data lama selalu boleh."""
    if pLogCode in locked_logs(pDb, pProject, pLogCode):
        raise AppError(409, "LOG_DONE")
