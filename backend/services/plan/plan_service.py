# =========================
# TIMELINE PROJECT. Pengaturannya di project (OPLAN), fasenya di MYDFMESH_TXNPHASES dengan aktivitas di dalamnya (AACTS).
# Dua nomor versi: IVER  = dilihat user, supaya perubahan orang lain tidak tertimpa diam-diam
#                  IREV  = naik di setiap perubahan, supaya dua penyimpanan yang bersamaan tidak saling menghapus
# Setiap perubahan membalas seluruh Timeline terbaru.
# =========================
import re
from datetime import date

from core.database import sCOL_LOGS, sCOL_PHASES, sCOL_PROJECTS
from core.errors import AppError
from core.timeutil import now_utc, today
from services.auth.pic_service import pic_name
from services.log.log_service import create_log
from services.plan import plan_logs
from services.plan.plan_acts import delete_activity, import_rows, reopen_phase, save_activity, set_progress  # noqa: F401  dipakai pemanggil lewat file ini
from services.plan.plan_common import _change, _clean_group, _d, _dates, _insert, _log, _name, _new_phase, _plan, _span, _state, get_plan, nMAX_ACTS, nMAX_PHASES  # noqa: F401
from services.plan.workdays import aWEEK, Calendar
from services.project.project_service import vFIRST_LOGS as vNEW_LOGS
from services.record.kinds import sRISK

_reLABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,19}$")


def _clean_settings(p: dict) -> dict:
    sStart, sEnd = _dates(p["start"], p["end"])
    sLabel = " ".join(p["clientLabel"].split())
    if sLabel and not _reLABEL.match(sLabel):
        raise AppError(422, "PLAN_LABEL")
    aDays = sorted(set(p["workdays"]))
    if not aDays or not set(aDays) <= set(range(7)):
        raise AppError(422, "PLAN_WORKDAYS")
    aOff = []
    for v in sorted(p["holidays"], key=lambda v: v["from_"]):
        sFrom, sTo = _dates(v["from_"], v["to"])
        if (v["to"] - v["from_"]).days > 60:
            raise AppError(422, "PLAN_HOLIDAY")
        aOff.append({"DFROM": sFrom, "DTO": sTo, "VNAME": " ".join(v["name"].split())[:60]})
    return {"VCLIENT": " ".join(p["client"].split())[:80], "VCLIENTLB": sLabel, "DSTART": sStart, "DEND": sEnd, "AWORKDAYS": aDays, "AHOLIDAYS": aOff, "VMETHOD": p["method"]}

# =========================
# PENGATURAN & RENCANA AWAL (Manage)
# =========================
def save_settings(pDb, pUser: dict, pProject: dict, pIn: dict, pVer: int) -> dict:
    """pVer 0 = pertama kali. pIn["phases"] = [{name, days, log}] disusun berurutan mulai tanggal mulai project.
    log = kode log yang sudah ada, atau +SIT / +UAT_INT / +UAT_EXT untuk membuat yang baru."""
    vOld, vNew = pProject.get("OPLAN"), _clean_settings(pIn)
    vNew["IVER"] = pVer + 1
    vWhere = {"IPROJID": pProject["IPROJID"], "OPLAN.IVER": pVer} if pVer else {"IPROJID": pProject["IPROJID"], "OPLAN": {"$exists": False}}
    aFirst = _first_phases(vNew, pIn["phases"]) if not pVer else []
    aLinks = _first_logs(pDb, pProject, pIn["phases"]) if aFirst else []
    if not pDb[sCOL_PROJECTS].update_one(vWhere, {"$set": {"OPLAN": vNew, "DUPDATED": now_utc()}}).matched_count:
        raise AppError(409, "PLAN_CHANGED")
    pProject = {**pProject, "OPLAN": vNew}
    if aFirst:
        iFirst = _insert(pDb, pProject, aFirst)
        for n, sLog in aLinks:
            if sLog.startswith("+"):
                sName, sCode = vNEW_LOGS[sLog[1:]]
                create_log(pDb, pUser, pProject, sName, sCode, sLog[1:])
                sLog = sCode
            _link(pDb, pUser, pProject, sLog, iFirst + n)
    fnOff = lambda p: ", ".join(f"{v['DFROM']}{'' if v['DTO'] == v['DFROM'] else ' - ' + v['DTO']} {v['VNAME']}".strip() for v in p["AHOLIDAYS"])
    vWas = vOld or {"VCLIENT": "", "VCLIENTLB": "", "AWORKDAYS": aWEEK, "AHOLIDAYS": [], "VMETHOD": vNew["VMETHOD"]}
    fnDays = lambda p: ", ".join(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[n] for n in p["AWORKDAYS"])
    _log(pDb, pUser, pProject, [
        ("Project Dates", _span(vOld) if vOld else "", _span(vNew)), ("Client", vWas["VCLIENT"], vNew["VCLIENT"]), ("Client Label", vWas["VCLIENTLB"], vNew["VCLIENTLB"]),
        ("Working Days", fnDays(vWas), fnDays(vNew)), ("Holidays", fnOff(vWas), fnOff(vNew)), ("Progress Method", vWas["VMETHOD"], vNew["VMETHOD"]),
        *(("Phase", "", f"{v['VNAME']}: {_span(v)}") for v in aFirst)])
    return get_plan(pDb, pProject)


def _first_phases(pPlan: dict, pRows: list[dict]) -> list[dict]:
    vCal, dNext, aOut = Calendar(pPlan), _d(pPlan["DSTART"]), []
    for v in pRows:
        dFrom = vCal.snap(dNext)
        dTo = vCal.finish(dFrom, v["days"])
        aOut.append(_new_phase(_name(v["name"]), dFrom.isoformat(), dTo.isoformat(), pGroup=v["group"]))
        dNext = date.fromordinal(dTo.toordinal() + 1)
    return aOut


def _first_logs(pDb, pProject: dict, pRows: list[dict]) -> list[tuple[int, str]]:
    """Diperiksa sebelum apa pun disimpan."""
    aHave, aUsed, aOut = {v["VLOGCD"] for v in pDb[sCOL_LOGS].find({"IPROJID": pProject["IPROJID"]})}, set(), []
    for n, v in enumerate(pRows):
        if not v["log"]:
            continue
        sCode = vNEW_LOGS[v["log"][1:]][1] if v["log"][1:] in vNEW_LOGS and v["log"][0] == "+" else v["log"]
        if (sCode in aHave) == v["log"].startswith("+") or sCode in aUsed:
            raise AppError(409, "PLAN_LOG_TWICE", s=sCode)
        aUsed.add(sCode)
        aOut.append((n, v["log"]))
    return aOut

# =========================
# FASE (Manage)
# =========================
def add_phase(pDb, pUser: dict, pProject: dict, pName: str, pStart: date, pEnd: date, pWeight: int, pMoveNext: bool = False, pLogs: list[str] | None = None, pNewLog: dict | None = None, pGroup: str | None = None) -> dict:
    """pMoveNext: disisipkan, jadi fase yang dimulai pada atau setelah tanggal mulainya mundur sebanyak lama fase ini. Tanpa itu, berjalan barengan."""
    vCal = Calendar(_plan(pProject))
    if pDb[sCOL_PHASES].count_documents({"IPROJID": pProject["IPROJID"]}) >= nMAX_PHASES:
        raise AppError(409, "PLAN_FULL", n=nMAX_PHASES)
    vNew = _new_phase(_name(pName), *_dates(pStart, pEnd), pWeight, pGroup or "")
    if pNewLog:  # paling mungkin ditolak (nama atau kode sudah dipakai), jadi didahulukan
        create_log(pDb, pUser, pProject, pNewLog["name"], pNewLog["code"], pNewLog["type"])
    aMoved = _shift(pDb, pProject, vCal, vCal.count(pStart, pEnd), {"DSTART": {"$gte": vNew["DSTART"]}}) if pMoveNext else []
    iPhase = _insert(pDb, pProject, [vNew])
    _log(pDb, pUser, pProject, [("Phase", "", f"{vNew['VNAME']}: {_span(vNew)}"), *aMoved])
    for sLog in [*(pLogs or []), *([pNewLog["code"].strip().upper()] if pNewLog else [])]:
        _link(pDb, pUser, pProject, sLog, iPhase)
    return get_plan(pDb, pProject)


def update_phase(pDb, pUser: dict, pProject: dict, pPhaseId: int, pVer: int, pName: str, pStart: date, pEnd: date, pWeight: int, pMoveNext: bool, pLogs: list[str] | None = None, pNewLog: dict | None = None, pGroup: str | None = None) -> dict:
    """Tanggal mulai bergeser: aktivitas yang belum selesai ikut bergeser sebanyak hari kerja yang sama.
    pMoveNext: fase yang dimulai setelah fase ini juga ikut, sebanyak pergeseran tanggal selesainya."""
    vCal, sName, (sStart, sEnd) = Calendar(_plan(pProject)), _name(pName), _dates(pStart, pEnd)
    vWas, aEdits = {}, []
    if pNewLog:
        create_log(pDb, pUser, pProject, pNewLog["name"], pNewLog["code"], pNewLog["type"])

    def work(v: dict) -> None:
        if v["IVER"] != pVer:
            raise AppError(409, "PLAN_CHANGED")
        vWas.update(v)
        nMove = _gap(vCal, v["DSTART"], sStart)
        v.update(VNAME=sName, DSTART=sStart, DEND=sEnd, IWEIGHT=pWeight, IVER=pVer + 1, AACTS=_move_acts(vCal, v["AACTS"], nMove))
        if pGroup is not None:
            v["VGROUP"] = _clean_group(pGroup)
        _unfinal(v)

    _change(pDb, pProject, pPhaseId, work)
    aEdits += [("Phase", vWas["VNAME"], sName), ("Phase Dates", f"{vWas['VNAME']}: {_span(vWas)}", f"{vWas['VNAME']}: {sStart} - {sEnd}" if sStart != sEnd else f"{vWas['VNAME']}: {sStart}"),
               ("Phase Group", f"{sName}: {vWas.get('VGROUP') or '-'}", f"{sName}: {(vWas.get('VGROUP') if pGroup is None else _clean_group(pGroup)) or '-'}"),
               ("Phase Weight", f"{sName}: {vWas['IWEIGHT']}", f"{sName}: {pWeight}")]
    nGap = _gap(vCal, vWas["DEND"], sEnd)
    if pMoveNext and nGap:
        aEdits += _shift(pDb, pProject, vCal, nGap, {"IPHASEID": {"$ne": pPhaseId}, "DSTART": {"$gt": vWas["DEND"]}})
    _log(pDb, pUser, pProject, aEdits)
    if pLogs is not None:
        aWant = {*pLogs, *([pNewLog["code"].strip().upper()] if pNewLog else [])}
        aNow = {v["VLOGCD"] for v in plan_logs.linked_logs(pDb, pProject["IPROJID"]).get(pPhaseId, [])}
        for sLog in aNow - aWant:
            _link(pDb, pUser, pProject, sLog, 0)
        for sLog in aWant - aNow:
            _link(pDb, pUser, pProject, sLog, pPhaseId)
    return get_plan(pDb, pProject)


def _shift(pDb, pProject: dict, pCal: Calendar, pDays: int, pWhere: dict) -> list[tuple]:
    """Menggeser fase yang cocok. Yang sudah selesai tidak diubah. Hasil: catatan untuk riwayat."""
    aEdits, vLinks = [], plan_logs.linked_logs(pDb, pProject["IPROJID"])
    for vNext in list(pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"], **pWhere}).sort("DSTART", 1)):
        if _state(pDb, pProject, vNext, vLinks)["Progress"] >= 100:
            continue
        vNew = _change(pDb, pProject, vNext["IPHASEID"], lambda v: _move_phase(pCal, v, pDays))
        aEdits.append(("Phase Dates", f"{vNext['VNAME']}: {_span(vNext)}", f"{vNext['VNAME']}: {_span(vNew)}"))
    return aEdits


def _gap(pCal: Calendar, pOld: str, pNew: str) -> int:
    """Pergeseran dalam hari kerja. Positif = mundur."""
    dOld, dNew = _d(pOld), _d(pNew)
    if dNew >= dOld:
        return pCal.count(dOld, dNew) - pCal.is_work(dOld)
    return -(pCal.count(dNew, dOld) - pCal.is_work(dOld))


def _move(pCal: Calendar, pRow: dict, pDays: int) -> dict:
    dFrom, dTo = pCal.move_range(_d(pRow["DSTART"]), _d(pRow["DEND"]), pDays)
    return {"DSTART": dFrom.isoformat(), "DEND": dTo.isoformat()}


def _move_acts(pCal: Calendar, pActs: list[dict], pDays: int) -> list[dict]:
    return [{**a, **_move(pCal, a, pDays), "IVER": a["IVER"] + 1} if pDays and a["DSTART"] and a["IPROGRESS"] < 100 else a for a in pActs]


def _unfinal(pPhase: dict) -> None:
    """Tanggal selesai dimundurkan sampai belum lewat lagi: konfirmasinya tidak berlaku, persennya kembali mengikuti log."""
    if pPhase.get("OCLOSE") and pPhase["DEND"] >= today():
        pPhase["OCLOSE"] = {**pPhase["OCLOSE"], "BFINAL": False}


def _move_phase(pCal: Calendar, pPhase: dict, pDays: int) -> None:
    pPhase.update(**_move(pCal, pPhase, pDays), IVER=pPhase["IVER"] + 1, AACTS=_move_acts(pCal, pPhase["AACTS"], pDays))
    _unfinal(pPhase)


def delete_phase(pDb, pUser: dict, pProject: dict, pPhaseId: int) -> dict:
    vOld = pDb[sCOL_PHASES].find_one_and_delete({"IPHASEID": pPhaseId, "IPROJID": pProject["IPROJID"]})
    if not vOld:
        raise AppError(404, "PLAN_MISSING")
    pDb[sCOL_LOGS].update_many({"IPROJID": pProject["IPROJID"], "IPHASEID": pPhaseId}, {"$set": {"IPHASEID": 0}})  # log dan isinya tetap ada
    _log(pDb, pUser, pProject, [("Phase", f"{vOld['VNAME']}: {_span(vOld)}", ""), *(("Activity", f"{vOld['VNAME']} / {a['VNAME']}: {_span(a)}", "") for a in vOld["AACTS"])])
    return get_plan(pDb, pProject)

# =========================
# LOG YANG TERHUBUNG (Manage)
# =========================
def _link(pDb, pUser: dict, pProject: dict, pLogCode: str, pPhaseId: int) -> None:
    """pPhaseId 0 = lepas. Fase yang sudah lewat dan selesai tetap 100%: isi log yang baru dihubungkan ikut terkonfirmasi."""
    iProject = pProject["IPROJID"]
    vLog = pDb[sCOL_LOGS].find_one({"IPROJID": iProject, "VLOGCD": pLogCode})
    if not vLog or vLog["VTYPE"] == sRISK:
        raise AppError(404, "LOG_MISSING")
    iOld = vLog.get("IPHASEID") or 0
    if iOld == pPhaseId:
        return
    vNames = {v["IPHASEID"]: v["VNAME"] for v in pDb[sCOL_PHASES].find({"IPROJID": iProject}, {"IPHASEID": 1, "VNAME": 1})}
    if pPhaseId and pPhaseId not in vNames:
        raise AppError(404, "PLAN_MISSING")
    vPhase = pDb[sCOL_PHASES].find_one({"IPHASEID": pPhaseId}) if pPhaseId else None
    vNow = _state(pDb, pProject, vPhase) if vPhase else None
    pDb[sCOL_LOGS].update_one({"ILOGID": vLog["ILOGID"]}, {"$set": {"IPHASEID": pPhaseId, "DUPDATED": now_utc()}})
    if vNow and (vNow["Progress"] >= 100 or vPhase.get("OCLOSE")):
        vClose, aLogs = vPhase.get("OCLOSE") or {}, plan_logs.linked_logs(pDb, iProject)[pPhaseId]
        vNew = plan_logs.close_info(pDb, vClose.get("VNAME") or pic_name(pDb, pUser), vClose.get("DAT") or now_utc(), aLogs, vPhase["DEND"] < today())
        _change(pDb, pProject, pPhaseId, lambda v: v.update(OCLOSE=vNew))
    _log(pDb, pUser, pProject, [("Phase Log", f"{vLog['VLOGNM']}: {vNames.get(iOld, '-')}", f"{vLog['VLOGNM']}: {vNames.get(pPhaseId, '-')}")])


def link_logs(pDb, pUser: dict, pProject: dict, pLinks: dict[str, int]) -> dict:
    _plan(pProject)
    for sLog, iPhase in pLinks.items():
        _link(pDb, pUser, pProject, sLog, iPhase)
    return get_plan(pDb, pProject)
