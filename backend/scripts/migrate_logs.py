# =========================
# PINDAH KE SISTEM LOG (dijalankan otomatis oleh scripts/init_db.py, sekali per project)
# - SIT, UAT, dan List Issue lama menjadi log. ID datanya tidak berubah.
# - Status lama disesuaikan: issue READY FOR RETEST -> DONE, DONE -> PASSED. SIT CLOSED -> OPEN (SIT tidak punya CLOSED).
# - Versi 2: Linked Issue ID di skenario dihapus. Hubungannya dipindah ke Source ID milik issue, jadi arahnya selalu ke belakang.
# =========================
from core.database import sCOL_FILES, sCOL_ISSUES, sCOL_LOGS, sCOL_PROJECTS, sCOL_REPIMGS, sCOL_REPORTS, sCOL_SCENARIOS
from core.timeutil import to_wib
from services.log.log_service import add_log, nLOG_VERSION
from services.record.kinds import sRISK, vDEFAULT_HIDDEN


def _day(pValue) -> str:
    return to_wib(pValue).date().isoformat() if pValue else ""


def _test(v: dict) -> dict:
    sStatus = "OPEN" if v["VKIND"] == "SIT" and v["VSTATUS"] == "CLOSED" else v["VSTATUS"]
    sTested = _day(v.get("DTESTED"))
    return {"VSTATUS": sStatus, "VTESTDT": sTested, "VRETSTAT": "IN PROGRESS" if sStatus == "FAILED" else "",
            "VENDDT": sTested if sStatus == "PASSED" else _day(v["DUPDATED"]) if sStatus == "CLOSED" else ""}


def _issue(v: dict) -> dict:
    sStatus = {"READY FOR RETEST": "DONE", "DONE": "PASSED"}.get(v["VSTATUS"], v["VSTATUS"])
    sEnd = _day(v.get("DENDED"))
    return {"VSTATUS": sStatus, "VRAISEDDT": _day(v["DCREATED"]), "VFIXEDDT": _day(v.get("DSOLVED")),
            "VRETESTDT": sEnd if sStatus == "PASSED" else "", "VENDDT": sEnd}


def _to_logs(pDb, iProject: int) -> None:
    for sCol, fnFix in ((sCOL_SCENARIOS, _test), (sCOL_ISSUES, _issue)):
        sPk = "ISCENID" if sCol == sCOL_SCENARIOS else "IISSUEID"
        for v in pDb[sCol].find({"IPROJID": iProject, "AROUNDS": {"$exists": False}}):
            pDb[sCol].update_one({sPk: v[sPk]}, {"$set": {**fnFix(v), "AROUNDS": []}})
    aCodes = {v["VLOGCD"] for v in pDb[sCOL_LOGS].find({"IPROJID": iProject})}
    for sCode, sName, sType, sCol in (("SIT", "SIT", "SIT", None), ("UAT", "UAT", "UAT_INT", sCOL_SCENARIOS), ("ISS", "List Issue", "UAT_EXT", sCOL_ISSUES)):
        if sCode not in aCodes and (not sCol or pDb[sCol].find_one({"IPROJID": iProject, "VKIND": sCode})):
            add_log(pDb, iProject, sName, sCode, sType)


def _move_links(pDb, iProject: int) -> None:
    for v in list(pDb[sCOL_SCENARIOS].find({"IPROJID": iProject, "VISSUEID": {"$exists": True}})):
        aIds = [s.strip() for s in (v["VISSUEID"] or "").split(",") if s.strip()]
        if aIds and v["BACTIVE"] == "Y":
            pDb[sCOL_ISSUES].update_many({"IPROJID": iProject, "VISSUECD": {"$in": aIds}, "VSRCCD": {"$in": ["", None]}}, {"$set": {"VSRCCD": v["VSCENCD"]}})
        pDb[sCOL_SCENARIOS].update_one({"ISCENID": v["ISCENID"]}, {"$unset": {"VISSUEID": ""}})
    pDb[sCOL_LOGS].update_many({"IPROJID": iProject}, {"$pull": {"AHIDDEN": "IssueId"}, "$unset": {"OLABELS.IssueId": ""}})


def _risk_fields(pDb) -> None:
    """Tahap 21: Raised By ditampilkan di Risk & Issue. Hanya log yang pengaturannya masih bawaan."""
    aNew = list(vDEFAULT_HIDDEN[sRISK])
    for v in list(pDb[sCOL_LOGS].find({"VTYPE": sRISK})):
        if set(v.get("AHIDDEN") or []) == {*aNew, "RaisedParty"}:
            pDb[sCOL_LOGS].update_one({"ILOGID": v["ILOGID"]}, {"$set": {"AHIDDEN": aNew}})


def _old_pictures(pDb) -> None:
    """Tahap 23: foto sampul dan latar tidak lagi per project. Yang lama dibuang, kecuali dipakai report yang sudah terkirim."""
    for v in list(pDb[sCOL_REPIMGS].find({"VUSE": {"$in": ["COVER", "PAGE"]}}, {"IIMGID": 1})):
        if not pDb[sCOL_REPORTS].find_one({"AIMAGES": v["IIMGID"]}, {"_id": 1}):
            pDb[sCOL_REPIMGS].delete_one({"IIMGID": v["IIMGID"]})


def migrate(pDb) -> list[str]:
    aDone = []
    _risk_fields(pDb)
    _old_pictures(pDb)
    for v in list(pDb[sCOL_FILES].find({"IDBSIZE": {"$exists": False}}, {"IFILEID": 1, "ISIZE": 1})):  # gambar dari tahap 6
        pDb[sCOL_FILES].update_one({"IFILEID": v["IFILEID"]}, {"$set": {"IDBSIZE": v["ISIZE"]}})
    for vProject in list(pDb[sCOL_PROJECTS].find({"ILOGVER": {"$ne": nLOG_VERSION}})):
        iProject = vProject["IPROJID"]
        if not vProject.get("ILOGVER"):
            _to_logs(pDb, iProject)
        _move_links(pDb, iProject)
        pDb[sCOL_PROJECTS].update_one({"IPROJID": iProject}, {"$set": {"ILOGVER": nLOG_VERSION}})
        aDone.append(vProject["VPROJNM"])
    return aDone
