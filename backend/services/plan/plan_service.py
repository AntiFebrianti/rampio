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
from core.sequence import next_seq
from core.timeutil import now_utc, today
from services.auth.pic_service import pic_name, team_label
from services.log.log_service import create_log
from services.master.value_service import ensure_value
from services.plan import plan_calc, plan_logs
from services.plan.workdays import aWEEK, Calendar
from services.project import edit_log
from services.project.project_service import vFIRST_LOGS as vNEW_LOGS
from services.record.kinds import split_names, sRISK

sITEM = "Timeline"
nMAX_PHASES, nMAX_ACTS, nMAX_DAYS, nRETRY = 50, 200, 3660, 6
_reLABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,19}$")
_d = date.fromisoformat


# =========================
# MEMBACA
# =========================
def get_plan(pDb, pProject: dict, pDay: str = "") -> dict:
    """pDay: dihitung seolah-olah hari itu (untuk laporan). Kosong = hari ini."""
    vPlan = (pDb[sCOL_PROJECTS].find_one({"IPROJID": pProject["IPROJID"]}, {"OPLAN": 1}) or {}).get("OPLAN")
    if not vPlan:
        return {"Settings": None, "Today": today(), "Phases": [], "Groups": [], "Summary": None, "Team": "", "LooseLogs": []}
    aPhases = list(pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"]}))
    vLinks = plan_logs.linked_logs(pDb, pProject["IPROJID"])
    vStats = {v["IPHASEID"]: plan_logs.phase_logs(pDb, v, vLinks[v["IPHASEID"]]) for v in aPhases if v["IPHASEID"] in vLinks}
    return {"Settings": _settings_res(vPlan), "Today": today(), **plan_calc.build(Calendar(vPlan), vPlan, aPhases, _d(pDay or today()), vStats),
            "Team": team_label(pDb), "LooseLogs": [{"Code": v["VLOGCD"], "Name": v["VLOGNM"], "Type": v["VTYPE"]} for v in vLinks.get(0, []) if v["VTYPE"] != sRISK]}


def _settings_res(pPlan: dict) -> dict:
    return {
        "Client": pPlan["VCLIENT"], "ClientLabel": pPlan["VCLIENTLB"], "Start": pPlan["DSTART"], "End": pPlan["DEND"], "Workdays": pPlan["AWORKDAYS"],
        "Holidays": [{"From": v["DFROM"], "To": v["DTO"], "Name": v["VNAME"]} for v in pPlan["AHOLIDAYS"]], "Method": pPlan["VMETHOD"], "Ver": pPlan["IVER"],
    }


def _plan(pProject: dict) -> dict:
    if not pProject.get("OPLAN"):
        raise AppError(409, "PLAN_NONE")
    return pProject["OPLAN"]


# =========================
# MEMERIKSA ISIAN
# =========================
def _name(pText: str) -> str:
    sName = " ".join(pText.split())
    if not 1 <= len(sName) <= 100:
        raise AppError(422, "PLAN_NAME")
    return sName


def _dates(pFrom: date, pTo: date) -> tuple[str, str]:
    if pTo < pFrom:
        raise AppError(422, "PLAN_DATES")
    if (pTo - pFrom).days > nMAX_DAYS or not 2000 <= pFrom.year <= 2100:
        raise AppError(422, "PLAN_LONG")
    return pFrom.isoformat(), pTo.isoformat()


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


def _log(pDb, pUser: dict, pProject: dict, pEdits: list[tuple]) -> None:
    """pEdits = [(field, lama, baru)]. Yang tidak berubah dilewati."""
    edit_log.write_edits(pDb, pProject["IPROJID"], pUser, [(sITEM, sField, vOld, vNew) for sField, vOld, vNew in pEdits if vOld != vNew])


def _span(p: dict) -> str:
    if not p["DSTART"]:
        return "-"
    return f"{p['DSTART']} - {p['DEND']}" if p["DSTART"] != p["DEND"] else p["DSTART"]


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


def _clean_group(pText: str) -> str:
    return " ".join(pText.split())[:60]


def _new_phase(pName: str, pStart: str, pEnd: str, pWeight: int = 1, pGroup: str = "") -> dict:
    return {"VNAME": pName, "VGROUP": _clean_group(pGroup), "DSTART": pStart, "DEND": pEnd, "IWEIGHT": pWeight, "IPROGRESS": 0, "AACTS": [], "IACTSEQ": 0, "IVER": 1, "IREV": 1}


def _insert(pDb, pProject: dict, pRows: list[dict]) -> int:
    iFirst, dNow = next_seq(pDb, "SE_TXNPHASES", len(pRows)), now_utc()
    pDb[sCOL_PHASES].insert_many([{"IPHASEID": iFirst + n, "IPROJID": pProject["IPROJID"], **v, "DCREATED": dNow, "DUPDATED": dNow} for n, v in enumerate(pRows)])
    return iFirst


# =========================
# FASE (Manage)
# =========================
def _change(pDb, pProject: dict, pPhaseId: int, pWork) -> dict:
    """Baca, ubah lewat pWork(fase), simpan. Kalau fase itu berubah di tengahnya, diulang dari isi terbaru."""
    for _ in range(nRETRY):
        vPhase = pDb[sCOL_PHASES].find_one({"IPHASEID": pPhaseId, "IPROJID": pProject["IPROJID"]})
        if not vPhase:
            raise AppError(404, "PLAN_MISSING")
        iRev = vPhase["IREV"]
        pWork(vPhase)
        vPhase.update(IREV=iRev + 1, DUPDATED=now_utc())
        if pDb[sCOL_PHASES].replace_one({"_id": vPhase["_id"], "IREV": iRev}, vPhase).modified_count:
            return vPhase
    raise AppError(409, "PLAN_CHANGED")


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


def _state(pDb, pProject: dict, pPhase: dict, pLinks: dict | None = None) -> dict:
    """Keadaan satu fase saat ini: persen, Mode, dan Locked."""
    vPlan, vLinks = _plan(pProject), pLinks or plan_logs.linked_logs(pDb, pProject["IPROJID"])
    return plan_calc.phase_res(Calendar(vPlan), pPhase, vPlan["VMETHOD"], _d(today()), plan_logs.phase_logs(pDb, pPhase, vLinks.get(pPhase["IPHASEID"], [])))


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
# AKTIVITAS & KEMAJUAN (Edit)
# =========================
def _clean_act(pDb, pProject: dict, p: dict) -> dict:
    sStart = sEnd = ""  # tanggalnya belum pasti
    if p["start"] or p["end"]:
        dFrom = p["start"] or p["end"]
        sStart, sEnd = _dates(dFrom, dFrom if p["milestone"] else p["end"] or dFrom)
    aPics = [ensure_value(pDb, pProject["IPROJID"], "PIC", s[:80])[0]["VVALUE"] for s in split_names(p["pic"])]
    nDone = p["progress"] if not p["milestone"] else 100 if p["progress"] >= 100 else 0
    return {"VNAME": _name(p["name"]), "VPIC": ", ".join(aPics), "VNOTES": p["notes"].strip(), "DSTART": sStart, "DEND": sEnd, "BMILE": p["milestone"], "BDOC": p["doc"], "BSIGN": p["sign"], "IPROGRESS": nDone}


def save_activity(pDb, pUser: dict, pProject: dict, pPhaseId: int, pActId: int, pVer: int, pIn: dict) -> dict:
    """pActId 0 = aktivitas baru"""
    _plan(pProject)
    vNew, vWas = _clean_act(pDb, pProject, pIn), {}

    def work(v: dict) -> None:
        vWas.clear()
        if not pActId or vNew["IPROGRESS"] < _act(v, pActId)["IPROGRESS"]:
            _check_unlocked(pDb, pProject, v)
        if not pActId:
            if len(v["AACTS"]) >= nMAX_ACTS:
                raise AppError(409, "PLAN_FULL", n=nMAX_ACTS)
            v["IACTSEQ"] += 1
            v["AACTS"].append({"IACTID": v["IACTSEQ"], **vNew, "IVER": 1})
            return
        vAct = _act(v, pActId)
        if vAct["IVER"] != pVer:
            raise AppError(409, "PLAN_CHANGED")
        vWas.update(vAct)
        vAct.update(**vNew, IVER=pVer + 1)

    sPhase = _change(pDb, pProject, pPhaseId, work)["VNAME"]
    sAct = f"{sPhase} / {vNew['VNAME']}"
    if not vWas:
        _log(pDb, pUser, pProject, [("Activity", "", f"{sAct}: {_span(vNew)}")])
    else:
        fnLine = lambda sField, fnText: (sField, f"{sAct}: {fnText(vWas)}", f"{sAct}: {fnText(vNew)}")
        _log(pDb, pUser, pProject, [
            ("Activity", f"{sPhase} / {vWas['VNAME']}", sAct), fnLine("Activity Dates", _span), fnLine("Activity PIC", lambda v: v["VPIC"] or "-"),
            fnLine("Activity Progress", lambda v: f"{v['IPROGRESS']}%"), fnLine("Activity Notes", lambda v: v["VNOTES"] or "-"), fnLine("Milestone", lambda v: "Yes" if v["BMILE"] else "No"),
            fnLine("Deliverable", lambda v: ", ".join(s for s, b in (("Document", v.get("BDOC")), ("Sign-off", v.get("BSIGN"))) if b) or "-")])
    return get_plan(pDb, pProject)


def _act(pPhase: dict, pActId: int) -> dict:
    vAct = next((a for a in pPhase["AACTS"] if a["IACTID"] == pActId), None)
    if not vAct:
        raise AppError(404, "PLAN_MISSING")
    return vAct


def _check_unlocked(pDb, pProject: dict, pPhase: dict) -> None:
    """Fase 100% yang tanggalnya sudah lewat: persennya hanya bisa diturunkan oleh Manage, supaya angka di laporan tidak berubah diam-diam."""
    if pProject["sAccess"] != "MANAGE" and _state(pDb, pProject, pPhase)["Locked"]:
        raise AppError(403, "PLAN_LOCKED")


def set_progress(pDb, pUser: dict, pProject: dict, pPhaseId: int, pActId: int, pProgress: int) -> dict:
    """Satu klik dari daftar. pActId 0 = fasenya sendiri. Yang terakhir menyimpan yang berlaku, dan keduanya tercatat di riwayat."""
    _plan(pProject)
    vWas = {}

    def work(v: dict) -> None:
        vRow = _act(v, pActId) if pActId else v
        vNow = _state(pDb, pProject, v)
        vWas.update(nOld=vRow["IPROGRESS"] if pActId else vNow["Progress"], sName=f"{v['VNAME']} / {vRow['VNAME']}" if pActId else v["VNAME"])
        if pProgress < vWas["nOld"]:
            _check_unlocked(pDb, pProject, v)
        if pActId:
            vRow["IPROGRESS"] = (100 if pProgress >= 100 else 0) if vRow["BMILE"] else pProgress
            return
        if vNow["Mode"] == "ACTS" and not (v.get("BREOPEN") and pProgress >= 100 and all(a["IPROGRESS"] >= 100 for a in v["AACTS"] if not a["BMILE"])):
            raise AppError(409, "PLAN_FROM_ACTS")
        if pProgress >= 100:
            nLeft, bPast = sum(x["Open"] for x in vNow["Logs"] if x["IsTest"]), v["DEND"] < today()
            if nLeft and not bPast:
                raise AppError(409, "PLAN_NOT_PASSED", n=nLeft)
            aLogs = plan_logs.linked_logs(pDb, pProject["IPROJID"]).get(pPhaseId, [])
            v.update(IPROGRESS=100, BREOPEN=False, OCLOSE=plan_logs.close_info(pDb, pic_name(pDb, pUser), now_utc(), aLogs, bPast))
        elif vNow["Mode"] == "LOG":
            if vNow["Progress"] < 100:
                raise AppError(409, "PLAN_FROM_LOGS")
            v.update(BREOPEN=True)  # tanda selesainya dicabut, persennya kembali mengikuti log
        else:
            v.update(IPROGRESS=pProgress, BREOPEN=False, OCLOSE=None)

    vPhase = _change(pDb, pProject, pPhaseId, work)
    nNew = _act(vPhase, pActId)["IPROGRESS"] if pActId else _state(pDb, pProject, vPhase)["Progress"]
    _log(pDb, pUser, pProject, [("Activity Progress" if pActId else "Phase Progress", f"{vWas['sName']}: {vWas['nOld']}%", f"{vWas['sName']}: {nNew}%")])
    return get_plan(pDb, pProject)


def reopen_phase(pDb, pUser: dict, pProject: dict, pPhaseId: int) -> dict:
    """Buka lagi fase yang sudah selesai. Log-nya bisa ditambah lagi, dan persennya mengikuti hasil tes sampai dikonfirmasi lagi."""
    _plan(pProject)
    vWas = {}

    def work(v: dict) -> None:
        vNow = _state(pDb, pProject, v)
        if vNow["Progress"] < 100:
            raise AppError(409, "PLAN_NOT_DONE")
        _check_unlocked(pDb, pProject, v)
        vWas.update(sName=v["VNAME"], nOld=vNow["Progress"])
        v.update(BREOPEN=True)

    vPhase = _change(pDb, pProject, pPhaseId, work)
    _log(pDb, pUser, pProject, [("Phase Reopened", f"{vWas['sName']}: {vWas['nOld']}%", f"{vWas['sName']}: {_state(pDb, pProject, vPhase)['Progress']}%")])
    return get_plan(pDb, pProject)


def delete_activity(pDb, pUser: dict, pProject: dict, pPhaseId: int, pActId: int) -> dict:
    vWas = {}

    def work(v: dict) -> None:
        vAct = _act(v, pActId)
        _check_unlocked(pDb, pProject, v)
        vWas.update(sText=f"{v['VNAME']} / {vAct['VNAME']}: {_span(vAct)}")
        v["AACTS"].remove(vAct)

    _change(pDb, pProject, pPhaseId, work)
    _log(pDb, pUser, pProject, [("Activity", vWas["sText"], "")])
    return get_plan(pDb, pProject)


# =========================
# TEMPEL DARI EXCEL (Manage). Hanya menambah: yang namanya sudah ada tidak diubah.
# =========================
def import_rows(pDb, pUser: dict, pProject: dict, pPhases: list[dict]) -> dict:
    """pPhases = [{name, start, end, progress, activities: [...]}], sudah diperiksa user di layar. Diperiksa semuanya dulu, baru disimpan."""
    _plan(pProject)
    vHave = {v["VNAME"].casefold(): v for v in pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"]})}
    aNew, aAdd, nActs, nSkip = [], [], 0, 0
    for p in pPhases:
        vPhase = vHave.get(_name(p["name"]).casefold())
        aTaken, aActs = {a["VNAME"].casefold() for a in vPhase["AACTS"]} if vPhase else set(), []
        for a in p["activities"]:
            if _name(a["name"]).casefold() in aTaken:
                nSkip += 1
                continue
            aTaken.add(_name(a["name"]).casefold())
            aActs.append(a)
        if len(aActs) + (len(vPhase["AACTS"]) if vPhase else 0) > nMAX_ACTS:
            raise AppError(409, "PLAN_FULL", n=nMAX_ACTS)
        nActs += len(aActs)
        aClean = [_clean_act(pDb, pProject, a) for a in aActs]
        if vPhase:
            aAdd.append((vPhase["IPHASEID"], aClean))
        elif any(v["VNAME"].casefold() == _name(p["name"]).casefold() for v in aNew):
            raise AppError(409, "NODE_EXISTS", s=_name(p["name"]))
        else:
            aNew.append({**_new_phase(_name(p["name"]), *_dates(p["start"], p["end"])), "IPROGRESS": p["progress"], "IACTSEQ": len(aClean),
                         "AACTS": [{"IACTID": n, **v, "IVER": 1} for n, v in enumerate(aClean, 1)]})
    if len(vHave) + len(aNew) > nMAX_PHASES:
        raise AppError(409, "PLAN_FULL", n=nMAX_PHASES)
    if aNew:
        _insert(pDb, pProject, aNew)
    for iPhase, aClean in aAdd:
        def work(v: dict, pActs=aClean) -> None:
            for vAct in pActs:
                v["IACTSEQ"] += 1
                v["AACTS"].append({"IACTID": v["IACTSEQ"], **vAct, "IVER": 1})
        if aClean:
            _change(pDb, pProject, iPhase, work)
    if aNew or nActs:
        _log(pDb, pUser, pProject, [("Pasted from Excel", "", f"{len(aNew)} phases, {nActs} activities: {', '.join(p['name'] for p in pPhases)}"[:500])])
    return {**get_plan(pDb, pProject), "Pasted": {"Phases": len(aNew), "Activities": nActs, "Skipped": nSkip}}
