# =========================
# DASAR TIMELINE yang dipakai bersama oleh plan_service.py (pengaturan, fase, log) dan plan_acts.py (aktivitas, kemajuan, tempel dari Excel)
# =========================
from datetime import date

from core.database import sCOL_PHASES, sCOL_PROJECTS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc, today
from services.auth.pic_service import team_label
from services.plan import plan_calc, plan_logs
from services.plan.workdays import Calendar
from services.project import edit_log
from services.record.kinds import sRISK

sITEM = "Timeline"
nMAX_PHASES, nMAX_ACTS, nMAX_DAYS, nRETRY = 50, 200, 3660, 6
_d = date.fromisoformat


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
# MEMERIKSA ISIAN & MENCATAT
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


def _clean_group(pText: str) -> str:
    return " ".join(pText.split())[:60]


def _log(pDb, pUser: dict, pProject: dict, pEdits: list[tuple]) -> None:
    """pEdits = [(field, lama, baru)]. Yang tidak berubah dilewati."""
    edit_log.write_edits(pDb, pProject["IPROJID"], pUser, [(sITEM, sField, vOld, vNew) for sField, vOld, vNew in pEdits if vOld != vNew])


def _span(p: dict) -> str:
    if not p["DSTART"]:
        return "-"
    return f"{p['DSTART']} - {p['DEND']}" if p["DSTART"] != p["DEND"] else p["DSTART"]

# =========================
# FASE
# =========================
def _new_phase(pName: str, pStart: str, pEnd: str, pWeight: int = 1, pGroup: str = "") -> dict:
    return {"VNAME": pName, "VGROUP": _clean_group(pGroup), "DSTART": pStart, "DEND": pEnd, "IWEIGHT": pWeight, "IPROGRESS": 0, "AACTS": [], "IACTSEQ": 0, "IVER": 1, "IREV": 1}


def _insert(pDb, pProject: dict, pRows: list[dict]) -> int:
    iFirst, dNow = next_seq(pDb, "SE_TXNPHASES", len(pRows)), now_utc()
    pDb[sCOL_PHASES].insert_many([{"IPHASEID": iFirst + n, "IPROJID": pProject["IPROJID"], **v, "DCREATED": dNow, "DUPDATED": dNow} for n, v in enumerate(pRows)])
    return iFirst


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


def _state(pDb, pProject: dict, pPhase: dict, pLinks: dict | None = None) -> dict:
    """Keadaan satu fase saat ini: persen, Mode, dan Locked."""
    vPlan, vLinks = _plan(pProject), pLinks or plan_logs.linked_logs(pDb, pProject["IPROJID"])
    return plan_calc.phase_res(Calendar(vPlan), pPhase, vPlan["VMETHOD"], _d(today()), plan_logs.phase_logs(pDb, pPhase, vLinks.get(pPhase["IPHASEID"], [])))
