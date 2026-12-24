# =========================
# TEMPLATE FASE untuk project baru. Yang bawaan ada di sini, yang disimpan user ada di MSTCONFIGS (kode PLANTPL_...), jadi tidak perlu tabel baru.
# Isinya hanya nama fase, kelompok, lama hari kerja, dan jenis log. Aktivitas, tanggal, PIC, dan nama client tidak pernah ikut.
# =========================
import re
import secrets

from core.database import sCOL_CONFIGS, sCOL_PHASES
from core.errors import AppError
from core.timeutil import now_utc
from services.plan.plan_calc import _d as day
from services.plan.plan_logs import linked_logs
from services.plan.workdays import Calendar

sPREFIX = "PLANTPL_"
nMAX = 30
# (kelompok, nama, hari kerja, jenis log). Lamanya perkiraan awal, selalu bisa diubah sebelum disimpan
aSTANDARD = [
    ("", "Initiation", 3, ""), ("Foundation", "Requirement Gathering", 5, ""), ("Foundation", "Analysis and Design", 5, ""), ("", "Development", 20, ""),
    ("Testing", "SIT", 10, "SIT"), ("Testing", "UAT", 10, "UAT_INT"), ("", "Knowledge Transfer", 2, ""), ("", "Go-Live", 2, ""), ("", "Support", 20, "SUPPORT")]


def list_templates(pDb, pUser: dict) -> list[dict]:
    aOut = [{"Id": "", "Name": "Standard", "Mine": False, "Phases": [{"Group": g, "Name": s, "Days": n, "LogType": t} for g, s, n, t in aSTANDARD]}]
    for v in pDb[sCOL_CONFIGS].find({"VCONFCD": {"$regex": f"^{sPREFIX}"}}).sort("VNAME", 1):
        aOut.append({"Id": v["VCONFCD"][len(sPREFIX):], "Name": v["VNAME"], "Mine": _mine(pUser, v),
                     "Phases": [{"Group": p["VGROUP"], "Name": p["VNAME"], "Days": p["IDAYS"], "LogType": p["VTYPE"]} for p in v["APHASES"]]})
    return aOut


def _mine(pUser: dict, pRow: dict) -> bool:
    return pUser["VROLE"] == "ADMIN" or pRow["ICREATOR"] == pUser["IUSERID"]


def save_template(pDb, pUser: dict, pProject: dict, pName: str) -> list[dict]:
    """Disalin dari fase project ini, berurutan menurut tanggal mulainya."""
    sName = " ".join(pName.split())
    if not 1 <= len(sName) <= 60:
        raise AppError(422, "PLAN_NAME")
    aPhases = list(pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"]}).sort([("DSTART", 1), ("IPHASEID", 1)]))
    if not pProject.get("OPLAN") or not aPhases:
        raise AppError(409, "PLAN_NONE")
    aHave = list(pDb[sCOL_CONFIGS].find({"VCONFCD": {"$regex": f"^{sPREFIX}"}}, {"VNAME": 1}))
    if any(re.fullmatch(re.escape(v["VNAME"]), sName, re.I) for v in aHave) or sName.casefold() == "standard":
        raise AppError(409, "NODE_EXISTS", s=sName)
    if len(aHave) >= nMAX:
        raise AppError(409, "PLAN_FULL", n=nMAX)
    vCal, vLogs = Calendar(pProject["OPLAN"]), linked_logs(pDb, pProject["IPROJID"])
    pDb[sCOL_CONFIGS].insert_one({
        "VCONFCD": sPREFIX + secrets.token_hex(6), "VNAME": sName, "ICREATOR": pUser["IUSERID"], "DUPDATED": now_utc(),
        "APHASES": [{"VNAME": v["VNAME"], "VGROUP": v.get("VGROUP") or "", "IDAYS": max(1, vCal.count(day(v["DSTART"]), day(v["DEND"]))),
                     "VTYPE": next((x["VTYPE"] for x in vLogs.get(v["IPHASEID"], []) if x["VTYPE"] != "OTHER"), "")} for v in aPhases]})
    return list_templates(pDb, pUser)


def delete_template(pDb, pUser: dict, pId: str) -> list[dict]:
    """Hanya pembuatnya atau Admin. Project yang sudah memakainya tidak berubah."""
    vRow = pDb[sCOL_CONFIGS].find_one({"VCONFCD": sPREFIX + pId})
    if not vRow:
        raise AppError(404, "PLAN_MISSING")
    if not _mine(pUser, vRow):
        raise AppError(403, "FORBIDDEN")
    pDb[sCOL_CONFIGS].delete_one({"_id": vRow["_id"]})
    return list_templates(pDb, pUser)
