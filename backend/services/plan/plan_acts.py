# =========================
# TIMELINE: AKTIVITAS & KEMAJUAN (Edit), dan TEMPEL DARI EXCEL (Manage)
# =========================
from core.database import sCOL_PHASES
from core.errors import AppError
from core.timeutil import now_utc, today
from services.auth.pic_service import pic_name
from services.master.value_service import ensure_value
from services.plan import plan_logs
from services.plan.plan_common import _change, _dates, _insert, _log, _name, _new_phase, _plan, _span, _state, get_plan, nMAX_ACTS, nMAX_PHASES
from services.record.kinds import split_names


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
