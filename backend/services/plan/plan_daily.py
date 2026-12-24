# =========================
# CATATAN PROGRESS HARIAN (MYDFMESH_TXNDAILY), supaya laporan bulan lalu memakai angka akhir bulan itu, bukan angka hari ini.
# Diisi Vercel setiap dini hari (routers/cron.py) untuk hari yang baru saja selesai. Satu baris kecil per project per hari.
# =========================
from datetime import date, timedelta

from core.database import sCOL_DAILY, sCOL_PHASES, sCOL_PROJECTS
from core.timeutil import now_utc, to_wib
from services.plan import plan_calc, plan_logs
from services.plan.workdays import Calendar

nLAST_HOUR = 6  # lewat jam ini, keadaan project mungkin sudah berubah untuk hari yang baru


def record_all(pDb) -> int:
    """Hasil: jumlah catatan baru. Yang sudah ada tidak ditimpa, jadi aman dipanggil berkali-kali."""
    dNow = to_wib(now_utc())
    if dNow.hour >= nLAST_HOUR:
        return 0
    dDay, nNew = dNow.date() - timedelta(days=1), 0
    for vProject in list(pDb[sCOL_PROJECTS].find({"BACTIVE": "Y", "OPLAN": {"$exists": True}}, {"IPROJID": 1, "OPLAN": 1})):
        nNew += _record(pDb, vProject, dDay)
    return nNew


def _record(pDb, pProject: dict, pDay: date) -> int:
    iProject, sDay = pProject["IPROJID"], pDay.isoformat()
    sCode = f"{iProject}-{sDay}"
    if pDb[sCOL_DAILY].find_one({"VDAYCD": sCode}, {"_id": 1}):
        return 0
    aPhases = list(pDb[sCOL_PHASES].find({"IPROJID": iProject}))
    if not aPhases:
        return 0
    vLinks = plan_logs.linked_logs(pDb, iProject)
    vStats = {v["IPHASEID"]: plan_logs.phase_logs(pDb, v, vLinks[v["IPHASEID"]]) for v in aPhases if v["IPHASEID"] in vLinks}
    vOut = plan_calc.build(Calendar(pProject["OPLAN"]), pProject["OPLAN"], aPhases, pDay + timedelta(days=1), vStats)  # +1: hari itu sudah selesai
    pDb[sCOL_DAILY].update_one({"VDAYCD": sCode}, {"$setOnInsert": {
        "IPROJID": iProject, "DDAY": sDay, "IDONE": vOut["Summary"]["Progress"], "IPLAN": vOut["Summary"]["Planned"],
        "OPHASES": {str(p["PhaseId"]): p["Progress"] for p in vOut["Phases"]}}}, upsert=True)
    return 1


def first_day(pDb, pProjectId: int) -> str:
    """Catatan paling awal project ini. '' = belum ada."""
    v = next(iter(pDb[sCOL_DAILY].find({"IPROJID": pProjectId}, {"DDAY": 1}).sort("DDAY", 1).limit(1)), None)
    return v["DDAY"] if v else ""


def progress_at(pDb, pProjectId: int, pDay: str) -> dict | None:
    """Catatan pada hari itu, atau yang terakhir sebelumnya (misalnya Vercel melewatkan satu malam)."""
    v = next(iter(pDb[sCOL_DAILY].find({"IPROJID": pProjectId, "DDAY": {"$lte": pDay}}).sort("DDAY", -1).limit(1)), None)
    return {"Day": v["DDAY"], "Progress": v["IDONE"], "Planned": v["IPLAN"], "Phases": {int(s): n for s, n in v["OPHASES"].items()}} if v else None
