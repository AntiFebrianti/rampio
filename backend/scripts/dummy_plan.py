# =========================
# TIMELINE DUMMY (dipakai scripts/dummy_data.py). Tanggalnya dihitung dari hari ini, dan isi log mengikuti tanggal fasenya:
# yang di masa SIT dites di masa SIT, yang belum mulai belum dites. Jadi persen di Timeline selalu cocok dengan log-nya.
# Isinya karangan, tanpa nama client.
# =========================
from datetime import date, timedelta

from core.database import sCOL_LOGS, sCOL_PHASES, sCOL_PROJECTS
from core.timeutil import now_utc, today
from services.plan import plan_logs, plan_service
from services.plan.workdays import aWEEK, Calendar

# (kelompok, nama, hari kerja, kode log)
_aFULL = [("", "Initiation", 3, ()), ("Foundation", "Requirement Gathering", 5, ()), ("Foundation", "Analysis and Design", 5, ()), ("", "Development", 20, ()),
          ("Testing", "SIT", 10, ("SIT",)), ("Testing", "UAT", 10, ("UAT", "ISS")), ("", "Knowledge Transfer", 3, ("TRN",)), ("", "Go-Live", 2, ()), ("", "Support", 20, ("HYP",))]
_aSMALL = [(g, s, {"Development": 10, "SIT": 5, "UAT": 8, "Support": 10}.get(s, 3 if n > 3 else n), a) for g, s, n, a in _aFULL]

# at = fase yang sedang berjalan dan sudah berapa hari kerja. confirm = fase tes yang sudah lewat dan dikonfirmasi.
# left = nomor SIT yang sengaja tidak pernah PASSED, walaupun fasenya sudah lewat
vSTAGES = {
    "MYF": {"phases": _aFULL, "at": ("Support", 5), "confirm": ("SIT", "UAT"), "left": (19, 25, 29)},  # sudah live, 3 skenario SIT tidak jadi diuji
    "MYV": {"phases": _aFULL, "at": ("SIT", 6), "confirm": (), "left": ()},                             # SIT sedang berjalan
    "ASE": {"phases": _aSMALL, "at": ("UAT", 4), "confirm": (), "left": (1,)},                          # SIT lewat tetapi belum dikonfirmasi
    "WED": {"phases": _aFULL, "at": ("UAT", 6), "confirm": ("SIT",), "left": ()},                       # UAT sedang berjalan
    "MSC": {"phases": _aFULL, "at": ("Development", 12), "confirm": (), "left": ()},                    # belum masuk testing
}

# Aktivitas per fase: (nama, dari, sampai, tanda). dari dan sampai = bagian dari lama fase. M = milestone, D = dokumen, S = sign-off, ? = belum bertanggal
_vACTS = {
    "Initiation": [("Kick-off meeting", 0, 0, "M"), ("Project charter", 0, 1, "DS")],
    "Requirement Gathering": [("Interview the users", 0, .6, ""), ("Business requirement document", .4, 1, "DS")],
    "Analysis and Design": [("Screen design", 0, .7, ""), ("Technical design", .5, 1, "D")],
    "SIT": [("Prepare test data", 0, .2, ""), ("Run the SIT scenarios", .1, 1, ""), ("SIT report", .9, 1, "D")],
    "UAT": [("UAT session with the users", 0, .8, ""), ("Fix the UAT findings", .3, 1, ""), ("UAT sign-off", 1, 1, "MS")],
    "Knowledge Transfer": [("User training", 0, .5, ""), ("User manual", .3, 1, "D")],
    "Go-Live": [("Deploy to production", 0, .5, ""), ("Go-live", 1, 1, "M")],
    "Support": [("Monitor and fix issues", 0, 1, ""), ("Handover document", .8, 1, "DS"), ("Closing meeting", 0, 0, "?")],
}


class Plan:
    """Tanggal semua fase, dan jendela waktu setiap log."""

    def __init__(self, pStage: dict):
        dToday = date.fromisoformat(today())
        self.vStage, self.dToday = pStage, dToday
        aYears = range(dToday.year - 1, dToday.year + 2)
        self.vPlan = {"VCLIENT": "PT Contoh Sejahtera", "VCLIENTLB": "CTH", "AWORKDAYS": aWEEK, "VMETHOD": "DAYS", "IVER": 1, "BDEMO": "Y", "AHOLIDAYS": [
            {"DFROM": f"{n}-{s}", "DTO": f"{n}-{s}", "VNAME": sName} for n in aYears for s, sName in (("01-01", "Tahun Baru"), ("12-25", "Natal"))]}
        self.vCal = Calendar(self.vPlan)
        aRows, (sAt, nGone) = pStage["phases"], pStage["at"]
        nBefore = sum(n for _, s, n, _ in aRows[:next(i for i, v in enumerate(aRows) if v[1] == sAt)])
        dNext = self.vCal.move(self.vCal.snap(dToday), -(nBefore + nGone))
        self.aPhases = []
        for sGroup, sName, nDays, aLogs in aRows:
            dFrom = self.vCal.snap(dNext)
            dTo = self.vCal.finish(dFrom, nDays)
            self.aPhases.append((sGroup, sName, dFrom, dTo, aLogs))
            dNext = dTo + timedelta(days=1)
        self.vPlan.update(DSTART=self.aPhases[0][2].isoformat(), DEND=self.aPhases[-1][3].isoformat())

    def _phase(self, pName: str) -> tuple:
        return next(v for v in self.aPhases if v[1] == pName)

    def state(self, pName: str) -> str:
        _, _, dFrom, dTo, _ = self._phase(pName)
        return "DONE" if dTo < self.dToday else "RUN" if dFrom < self.dToday else "NEXT"

    def pick(self, pName: str, pTurn: int, pMargin: int = 0) -> date:
        """Satu hari kerja di dalam fase yang sudah lewat. pMargin: sisa hari di belakangnya untuk perbaikan dan retest."""
        _, _, dFrom, dTo, _ = self._phase(pName)
        dLast = min(dTo, self.dToday - timedelta(days=1)) - timedelta(days=pMargin)
        aDays = [d for n in range((dLast - dFrom).days + 1) if self.vCal.is_work(d := dFrom + timedelta(days=n))] or [dFrom]
        return aDays[pTurn % len(aDays)]

    def start(self, pName: str) -> date:
        return self._phase(pName)[2]


def _acts(pPlan: Plan, pName: str, pFrom: date, pTo: date, pContent: dict) -> list[dict]:
    vCal, (sTester, sDeveloper, sClient) = pPlan.vCal, pContent["People"]
    nDays = vCal.count(pFrom, pTo)
    aRows = _vACTS.get(pName)
    if pName == "Development":  # satu aktivitas per modul yang dites, supaya Timeline dan log membicarakan hal yang sama
        aModules = list(dict.fromkeys(v[2] for v in pContent["Sit"]))[:6]
        nStep = 1 / (len(aModules) + 1)
        aRows = [(f"Build {s}", n * nStep, min(1, (n + 2) * nStep), "") for n, s in enumerate(aModules)] + [("Unit test", .8, 1, "")]
    aOut = []
    for n, (sName, nFrom, nTo, sMarks) in enumerate(aRows, 1):
        bMile, bNone = "M" in sMarks, "?" in sMarks
        fnDay = lambda nAt: vCal.finish(pFrom, max(1, round(nAt * nDays)))
        dFrom = pFrom if not nFrom else fnDay(nFrom)
        dTo = dFrom if bMile else max(dFrom, fnDay(nTo))
        if bNone or dFrom >= pPlan.dToday:
            nDone = 0
        elif dTo < pPlan.dToday:
            nDone = 100
        else:
            nDone = min(90, 10 * round(10 * vCal.count(dFrom, pPlan.dToday) / vCal.count(dFrom, dTo)))
        if pName == "Development" and dTo >= pPlan.dToday and n == 2:
            nDone = max(10, nDone - 40)  # ada yang tertinggal
        sPic = sTester if pName == "SIT" or sName == "Unit test" else f"{sClient}, {sTester}" if pName == "UAT" and n == 1 else sDeveloper
        aOut.append({"IACTID": n, "VNAME": sName[:100], "VPIC": sPic, "VNOTES": "", "DSTART": "" if bNone else dFrom.isoformat(), "DEND": "" if bNone else dTo.isoformat(),
                     "BMILE": bMile, "BDOC": "D" in sMarks, "BSIGN": "S" in sMarks, "IPROGRESS": (100 if nDone >= 100 else 0) if bMile else nDone, "IVER": 1})
    return aOut


def drop_plan(pDb, pProject: dict, pOnlyDemo: bool = False) -> None:
    """Log dan isinya tidak disentuh, hanya hubungannya ke fase yang dilepas."""
    iProject = pProject["IPROJID"]
    vPlan = (pDb[sCOL_PROJECTS].find_one({"IPROJID": iProject}) or {}).get("OPLAN")
    if not vPlan or (pOnlyDemo and vPlan.get("BDEMO") != "Y"):
        return
    pDb[sCOL_PHASES].delete_many({"IPROJID": iProject})
    pDb[sCOL_LOGS].update_many({"IPROJID": iProject}, {"$set": {"IPHASEID": 0}})
    pDb[sCOL_PROJECTS].update_one({"IPROJID": iProject}, {"$unset": {"OPLAN": ""}})


def make_plan(pDb, pProject: dict, pContent: dict, pPlan: Plan) -> list[dict]:
    """Dijalankan setelah log terisi, karena konfirmasi mencatat nomor data terakhirnya. Hasil: fase yang dibuat."""
    iProject = pProject["IPROJID"]
    drop_plan(pDb, pProject)
    pDb[sCOL_PROJECTS].update_one({"IPROJID": iProject}, {"$set": {"OPLAN": pPlan.vPlan}})
    aRows = []
    for sGroup, sName, dFrom, dTo, _ in pPlan.aPhases:
        aActs = _acts(pPlan, sName, dFrom, dTo, pContent)
        aRows.append({**plan_service._new_phase(sName, dFrom.isoformat(), dTo.isoformat(), pGroup=sGroup), "AACTS": aActs, "IACTSEQ": len(aActs)})
    iFirst = plan_service._insert(pDb, pProject, aRows)
    for n, (_, sName, _, dTo, aCodes) in enumerate(pPlan.aPhases):
        pDb[sCOL_LOGS].update_many({"IPROJID": iProject, "VLOGCD": {"$in": list(aCodes)}}, {"$set": {"IPHASEID": iFirst + n}})
        if sName in pPlan.vStage["confirm"]:
            aLogs = list(pDb[sCOL_LOGS].find({"IPROJID": iProject, "IPHASEID": iFirst + n}))
            dWhen = now_utc() - timedelta(days=(pPlan.dToday - dTo).days - 1)
            pDb[sCOL_PHASES].update_one({"IPHASEID": iFirst + n}, {"$set": {"IPROGRESS": 100, "OCLOSE": plan_logs.close_info(pDb, pContent["People"][0], dWhen, aLogs, True)}})
    return aRows
