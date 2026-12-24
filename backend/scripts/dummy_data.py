# =========================
# DATA DUMMY: log (SIT, UAT, List Issue, Training, Hypercare), Master, dan Timeline yang tanggal serta persennya cocok dengan log.
# Dari folder backend:  python -m scripts.dummy_data            mengisi project yang belum punya data dummy
#                       python -m scripts.dummy_data --baru     mengganti data dummy lama dengan versi terbaru
#                       python -m scripts.dummy_data --hapus    menghapus data dummy saja; data buatan Anda tetap ada
# Tambahkan --online untuk website yang sudah live: dicadangkan dulu, lalu ditanya per project.
# Project dikenali dari KODE-nya (ANT, ASE, MYF, MYV, WED, MSC) dan tidak dibuat otomatis. ANT tanpa Timeline.
# =========================
import sys
from datetime import timedelta
from pathlib import Path

from pymongo.errors import PyMongoError

from core.database import (get_db, sCOL_LINKS, sCOL_EDITS, sCOL_ISSUES, sCOL_LOGS, sCOL_NODES, sCOL_PROJECTS, sCOL_SCENARIOS, sCOL_SEQS, sCOL_USERS,
                           sCOL_VALUES)
from core.sequence import next_seq
from core.settings import get_settings, pick_database
from core.timeutil import now_utc, to_wib
from scripts.dummy_content import vLOGS, vPROJECTS, vRISKS
from scripts.dummy_plan import drop_plan, make_plan, Plan, vSTAGES
from services.file.file_service import drop_files
from services.log.log_service import add_log
from services.master.node_service import rows_under
from services.master.value_service import count_used, is_locked, learn, seed_defaults, vDEFAULTS
from services.record.kinds import aLEVELS, aRESULT, kind_of, sRISK, values_of
from services.record.record_service import build_docs

vSTATUS = {"P": "PASSED", "F": "FAILED", "O": "OPEN", "C": "OPEN"}
vTYPE = {"P": "Positive", "N": "Negative", "E": "Edge"}
vISSUE_STATUS = {"READY FOR RETEST": "DONE", "DONE": "PASSED"}  # nama lama di dummy_content
aCOLS = (sCOL_SCENARIOS, sCOL_ISSUES)


def _day(pDate) -> str:
    return to_wib(pDate).date().isoformat()


def _retest(pTurn: int, pContent: dict, pTested, pNow) -> tuple[dict, dict]:
    """Contoh perbaikan untuk tes yang FAILED, bergantian: dikerjakan, menunggu retest, di-reopen, lulus setelah dua putaran."""
    sTester, sDeveloper, _ = pContent["People"]
    def day(n: int) -> str:
        return _day(pTested + timedelta(days=n))
    vFirst = {"FixedBy": sDeveloper, "Result": "REOPENED", "FixedDate": day(1), "RetestBy": sTester, "RetestDate": day(1),
              "RetestNote": "Still wrong for one case"}
    vBase = {"PicSolving": sDeveloper, "RootCause": "One condition was not checked"}
    vDone = {**vBase, "Solution": "Added the missing check"}
    return [
        ({**vBase, "RetestStatus": "IN PROGRESS", "TargetDate": _day(pNow + timedelta(days=3))}, {}),
        ({**vDone, "RetestStatus": "DONE", "FixedDate": day(1)}, {}),
        ({**vDone, "RetestStatus": "REOPENED", **{s: vFirst[s] for s in ("FixedDate", "RetestBy", "RetestDate", "RetestNote")}}, {}),
        ({**vDone, "RetestStatus": "PASSED", "PicSolving": f"{sDeveloper}, {sTester}", "FixedDate": day(2), "RetestBy": sTester,
          "RetestDate": day(2)}, {"AROUNDS": [vFirst], "VENDDT": day(2)}),
    ][pTurn % 4]


def _at(pNow, pDay):
    """Siang hari pada hari itu, supaya dikurangi beberapa menit tetap di hari yang sama"""
    return pNow - timedelta(days=(to_wib(pNow).date() - pDay).days, hours=to_wib(pNow).hour - 12)


def _sit_rows(pContent: dict, pNow, pPlan: Plan | None) -> list[tuple[dict, dict]]:
    aRows, nFailed, sState = [], 0, pPlan.state("SIT") if pPlan else "RUN"
    for n, aItem in enumerate(pContent["Sit"], 1):
        sApp, sSection, sModule, sTab, sTitle, sType, sPriority, sSteps, sExpected, sResult, sActual = (*aItem, "")[:11]
        bLeft = bool(pPlan) and n in pPlan.vStage["left"]
        if sState == "NEXT" and sResult != "C":
            sResult, sActual = "O", ""  # belum masa SIT
        elif sState == "DONE" and sResult == "O":
            sResult = "P"
        dTested = _at(pNow, pPlan.pick("SIT", n * 5, 2)) - timedelta(minutes=n) if pPlan else pNow - timedelta(days=3 + n * 5 % 9, minutes=n)
        bRun = sResult in "PF"
        vValues = {
            "Title": sTitle, "Steps": "\n".join(f"{i}. {s}" for i, s in enumerate(sSteps.split("|"), 1)),
            "Application": sApp, "Section": sSection, "Module": sModule, "Tab": sTab,
            "TestType": vTYPE[sType], "Priority": sPriority, "Expected": sExpected, "Status": vSTATUS[sResult],
            "Actual": sActual or ("As expected" if bRun else ""), "Pic": pContent["People"][0] if bRun else "",
            "TestDate": _day(dTested) if bRun else "", "Remarks": "Moved to the next release" if sResult == "C" else "",
        }
        vExtra = {"DCREATED": (min(_at(pNow, pPlan.start("SIT")), pNow) if pPlan else pNow - timedelta(days=17)) - timedelta(days=4, minutes=-n), "VENDDT": _day(dTested) if sResult == "P" else ""}
        if sResult == "F":
            vFix, vMore = _retest(3 if sState == "DONE" and not bLeft else 0 if bLeft else nFailed, pContent, dTested, pNow)
            vValues.update(vFix)
            vExtra.update(vMore)
            nFailed += 1
        aRows.append((vValues, vExtra))
    return aRows


def _issue_rows(pContent: dict, pKind, pSitKind, pSit: list[dict], pNow, pPlan: Plan | None) -> list[tuple[dict, dict]]:
    sTester, sDeveloper, sClient = pContent["People"]
    aRows = []
    for n, aItem in enumerate(pContent["Issues"], 1):
        iSit, sTitle, sCategory, sSeverity, sPriority, sOld, sCause, sRoot, sSolution, sRemarks = (*aItem, *[""] * 4)[:10]
        sStatus = vISSUE_STATUS.get(sOld, sOld)
        if iSit and values_of(pSitKind, pSit[iSit - 1])["RetestStatus"] == "PASSED":  # sudah lulus di SIT, jadi issue-nya juga selesai
            sStatus, sCause, sRoot, sSolution = "PASSED", sCause or "Code / Logic Defect", sRoot or "One condition was not checked", sSolution or "Added the missing check"
        vSit = values_of(pSitKind, pSit[(iSit - 1) if iSit else n * 3 % len(pSit)])
        dRaised = _at(pNow, pPlan.pick("SIT" if iSit or pPlan.state("UAT") == "NEXT" else "UAT", n, 2)) - timedelta(minutes=n) if pPlan else pNow - timedelta(days=9 - n % 5, minutes=n)
        bFixed, bTested = sStatus in ("DONE", "PASSED", "REOPENED"), sStatus in ("PASSED", "REOPENED")
        sEnd = _day(dRaised + timedelta(days=2))
        aRows.append(({
            "Title": sTitle, **{s: vSit[s] for s in aLEVELS}, "Source": "SIT" if iSit else "Client Scenario", "Category": sCategory,
            "Scenario": vSit["Title"] if iSit else "", "Steps": vSit["Steps"] if iSit else "", "Expected": vSit["Expected"] if iSit else "",
            "Description": vSit["Actual"] if iSit else f"{sTitle}.", "Severity": sSeverity, "Priority": sPriority, "Status": sStatus,
            "RaisedBy": sTester if iSit else sClient, "RaisedParty": "Internal" if iSit else "Client", "RaisedDate": _day(dRaised),
            "AssignedParty": "Internal", "PicSolving": sDeveloper if sStatus not in ("OPEN", "CLOSED") else "",
            "TargetDate": _day(pNow + timedelta(days=3)) if sStatus == "IN PROGRESS" else "",
            "RootCauseCategory": sCause, "RootCause": sRoot, "Solution": sSolution,
            "FixedDate": _day(dRaised + timedelta(days=1)) if bFixed else "",
            "RetestBy": (sTester if iSit else sClient) if bTested else "", "RetestDate": sEnd if bTested else "",
            "RetestNote": "Still happens on a second try" if sStatus == "REOPENED" else "",
            "Resolution": "Fixed" if sStatus in ("DONE", "PASSED") else ("Not a Bug" if sCategory == "Not an issue" else "Won't Fix") if sStatus == "CLOSED" else "",
            "Remarks": sRemarks,
        }, {"DCREATED": dRaised, "VSRCCD": pSit[iSit - 1]["VSCENCD"] if iSit else "", "VENDDT": sEnd if sStatus in ("PASSED", "CLOSED") else ""}))
    return aRows


def _uat_rows(pContent: dict, pSitKind, pSit: list[dict], pNow, pPlan: Plan | None) -> list[tuple[dict, dict]]:
    aRows, sClient, sState = [], pContent["People"][2], pPlan.state("UAT") if pPlan else "RUN"
    nPass = {"NEXT": 0, "DONE": len(pContent["Uat"])}.get(sState, len(pContent["Uat"]) // 2 if pPlan else 1)
    nRun = nPass + (sState == "RUN")  # selama UAT: satu gagal dan menunggu retest client
    dMade = min(_at(pNow, pPlan.start("UAT")), pNow) - timedelta(days=1) if pPlan else pNow - timedelta(days=6)
    for n, iSit in enumerate(pContent["Uat"]):
        vValues = {**values_of(pSitKind, pSit[iSit - 1]), "Status": "OPEN", **dict.fromkeys(aRESULT, "")}
        vExtra = {"VSRCCD": pSit[iSit - 1]["VSCENCD"], "DCREATED": dMade + timedelta(minutes=n)}
        if n < nRun:
            bFail = n >= nPass
            dTested = _at(pNow, pPlan.pick("UAT", n, 2)) if pPlan else pNow - timedelta(days=4)
            vValues.update({"Status": ("PASSED", "FAILED")[bFail], "Actual": ("As expected", "The result does not match")[bFail], "Pic": sClient,
                            "Party": "Client", "TestDate": _day(dTested)})
            if bFail:
                vValues.update(_retest(1, pContent, dTested, pNow)[0])
            vExtra["VENDDT"] = "" if bFail else _day(dTested)
        aRows.append((vValues, vExtra))
    return aRows


def _extra_rows(pContent: dict, pRows: list[tuple], pNow, pPlan: Plan | None, pType: str) -> list[tuple[dict, dict]]:
    aRows = []
    for n, aItem in enumerate(pRows):
        sTitle, sText, sModule, sStatus, sSolution, sChannel, sActivity, sHours = (*aItem, *[""] * 4)[:8]
        dRaised = _at(pNow, pPlan.pick("Support" if pType == "SUPPORT" else "Knowledge Transfer", n)) - timedelta(minutes=n) if pPlan else pNow - timedelta(days=3 - n % 3, minutes=n)
        bFixed, bDone = sStatus in ("DONE", "PASSED"), sStatus == "PASSED"
        aRows.append(({
            "Title": sTitle, "Description": sText, "Application": pContent["Sit"][0][0], "Module": sModule, "Status": sStatus, "Source": "Other",
            "RaisedBy": pContent["People"][2], "RaisedParty": "Client", "RaisedDate": _day(dRaised), "Solution": sSolution,
            "PicSolving": pContent["People"][1] if sStatus != "OPEN" else "", "FixedDate": _day(dRaised) if bFixed else "",
            "RetestBy": pContent["People"][2] if bDone else "", "RetestDate": _day(dRaised) if bDone else "",
            "Channel": sChannel, "Activity": sActivity, "Hours": sHours,
        }, {"DCREATED": dRaised, "VENDDT": _day(dRaised) if bDone else ""}))
    return aRows


def _risk_rows(pContent: dict, pRows: list[tuple], pNow) -> list[tuple[dict, dict]]:
    aOut = []
    for n, (sType, sTitle, nAgo, nLeft, sImpact, sSolve, sPriority, sStatus) in enumerate(pRows):
        dSince = pNow - timedelta(days=nAgo, minutes=n)
        aOut.append(({"RiskType": sType, "Title": sTitle, "AssignedParty": "Client", "RaisedParty": "Internal", "RaisedDate": _day(dSince), "TargetDate": _day(pNow + timedelta(days=nLeft)), "Impact": sImpact,
                      "Solution": sSolve, "Priority": sPriority, "Status": sStatus, "PicSolving": pContent["People"][1]},
                     {"DCREATED": dSince, "VENDDT": _day(pNow + timedelta(days=nLeft)) if sStatus == "CLOSED" else ""}))
    return aOut


def _edits(pProjectId: int, pUser: dict, pDocs: list[tuple]) -> list[dict]:
    """Riwayat yang cocok dengan data: dibuat, lalu Status berubah."""
    aEdits = []
    for vKind, aDocs in pDocs:
        for v in aDocs:
            sCode = v[vKind.sCodeDb]
            aEdits.append((v["DCREATED"], v.get("VRAISEDBY") or pUser["VDISPNAME"], sCode, "Created", "", v["VTITLE"]))
            if v["VSTATUS"] != "OPEN":
                aEdits.append((v["DCREATED"] + timedelta(days=1), v.get("VPICNM") or v.get("VPICSOLV") or pUser["VDISPNAME"],
                               sCode, "Status", "OPEN", v["VSTATUS"]))
    return [{"IPROJID": pProjectId, "DLOGDT": dLog, "IACTORID": pUser["IUSERID"], "VACTORNM": sActor, "VVIA": "DEMO", "VITEMID": sCode,
             "VFIELD": sField, "VOLDVAL": sOld, "VNEWVAL": sNew} for dLog, sActor, sCode, sField, sOld, sNew in sorted(aEdits, key=lambda x: x[0])]


def _kind(pDb, pProjectId: int, pCode: str, pName: str, pType: str):
    vLog = pDb[sCOL_LOGS].find_one({"IPROJID": pProjectId, "VLOGCD": pCode}) or add_log(pDb, pProjectId, pName, pCode, pType, BDEMO="Y")
    return kind_of(vLog)


def fill(pDb, pUser: dict, pProject: dict, pContent: dict) -> str:
    iProject, dNow = pProject["IPROJID"], now_utc()
    vPlan = Plan(vSTAGES[pProject["VPROJCD"]]) if pProject["VPROJCD"] in vSTAGES else None
    seed_defaults(pDb, pProject)
    aNodesBefore = {v["INODEID"] for v in pDb[sCOL_NODES].find({"IPROJID": iProject})}
    aValuesBefore = {v["IVALUEID"] for v in pDb[sCOL_VALUES].find({"IPROJID": iProject})}
    vSit = _kind(pDb, iProject, "SIT", "SIT", "SIT")
    vUat = _kind(pDb, iProject, "UAT", "UAT", "UAT_INT")
    vIss = _kind(pDb, iProject, "ISS", "List Issue", "UAT_EXT")

    def build(pKind, pRows):
        return build_docs(pDb, pUser, pProject, pKind, pRows) if pRows else []

    aSit = build(vSit, _sit_rows(pContent, dNow, vPlan))
    aIssues = build(vIss, _issue_rows(pContent, vIss, vSit, aSit, dNow, vPlan))
    aDocs = [(vSit, aSit), (vUat, build(vUat, _uat_rows(pContent, vSit, aSit, dNow, vPlan))), (vIss, aIssues)]
    for sName, sCode, sType, aRows in vLOGS.get(pProject["VPROJCD"], []):
        vKind = _kind(pDb, iProject, sCode, sName, sType)
        aDocs.append((vKind, build(vKind, _extra_rows(pContent, aRows, dNow, vPlan, sType))))

    if aRisks := vRISKS.get(pProject["VPROJCD"]):
        vRisk = pDb[sCOL_LOGS].find_one({"IPROJID": iProject, "VTYPE": sRISK})
        vKind = _kind(pDb, iProject, vRisk["VLOGCD"] if vRisk else "RSK", "Risk & Issue", sRISK)
        aDocs.append((vKind, build(vKind, _risk_rows(pContent, aRisks, dNow))))

    # Master diisi dari data di atas; kombinasi yang sama cukup sekali
    vSeen = {}
    for vKind, aRows in aDocs:
        aKeys = [s for s in (*aLEVELS, *vKind.vLists)]
        for vDoc in aRows:
            vValues = {s: vDoc[vKind.vFields[s].sDb] for s in aKeys}
            tKey = (vKind.sKind, *vValues.values())
            if tKey not in vSeen:
                learn(pDb, iProject, vValues, vKind)
                vSeen[tKey] = vValues
            for sKey, sValue in vSeen[tKey].items():  # ejaan disamakan dengan Master yang sudah ada
                vDoc[vKind.vFields[sKey].sDb] = sValue
        if aRows:
            pDb[vKind.sCol].insert_many([{**v, "BDEMO": "Y"} for v in aRows])
    pDb[sCOL_NODES].update_many({"IPROJID": iProject, "INODEID": {"$nin": list(aNodesBefore)}}, {"$set": {"BDEMO": "Y"}})
    pDb[sCOL_VALUES].update_many({"IPROJID": iProject, "IVALUEID": {"$nin": list(aValuesBefore)}}, {"$set": {"BDEMO": "Y"}})

    aPhases = make_plan(pDb, pProject, pContent, vPlan) if vPlan else []
    aEdits = _edits(iProject, pUser, aDocs)
    aEdits += [{"IPROJID": iProject, "DLOGDT": dNow, "IACTORID": pUser["IUSERID"], "VACTORNM": pUser["VDISPNAME"], "VVIA": "DEMO", "VITEMID": "Timeline", "VFIELD": "Phase",
                "VOLDVAL": "", "VNEWVAL": f"{v['VNAME']}: {v['DSTART']} - {v['DEND']}"} for v in aPhases]
    iFirst = next_seq(pDb, "SE_LOGEDITS", len(aEdits))
    pDb[sCOL_EDITS].insert_many([{"IEDITID": iFirst + n, **v} for n, v in enumerate(aEdits)])
    return ", ".join(f"{len(aRows)} {vKind.sKind}" for vKind, aRows in aDocs) + (f", Timeline {len(aPhases)} fase" if aPhases else "")


def has_demo(pDb, pProjectId: int) -> bool:
    return any(pDb[sCol].find_one({"IPROJID": pProjectId, "BDEMO": "Y"}) for sCol in aCOLS)


def clear(pDb, pProject: dict) -> str:
    iProject, nGone, aCodes = pProject["IPROJID"], 0, []
    vFilter = {"IPROJID": iProject, "BDEMO": "Y"}
    drop_plan(pDb, pProject, pOnlyDemo=True)
    for sCol, sCodeDb, sIdDb in zip(aCOLS, ("VSCENCD", "VISSUECD"), ("ISCENID", "IISSUEID")):
        aOld = list(pDb[sCol].find(vFilter))
        aCodes += [v[sCodeDb] for v in aOld]
        for sKind in {v["VKIND"] for v in aOld}:
            drop_files(pDb, iProject, sKind, [v[sIdDb] for v in aOld if v["VKIND"] == sKind])
        nGone += pDb[sCol].delete_many(vFilter).deleted_count
    for vLog in list(pDb[sCOL_LOGS].find({"IPROJID": iProject})):
        if not any(pDb[sCol].find_one({"IPROJID": iProject, "VKIND": vLog["VLOGCD"]}) for sCol in aCOLS):  # benar-benar kosong
            pDb[sCOL_SEQS].delete_one({"VSEQNM": f"SE_{vLog['VLOGCD']}_{iProject}"})  # nomor mulai dari 1 lagi
            if vLog.get("BDEMO"):
                pDb[sCOL_LOGS].delete_one({"ILOGID": vLog["ILOGID"]})
    pDb[sCOL_EDITS].delete_many({"IPROJID": iProject, "$or": [{"VVIA": "DEMO"}, {"VITEMID": {"$in": aCodes}}]})

    # Master dari data dummy ikut dihapus, kecuali yang sudah dipakai data buatan sendiri
    _, vUsed = count_used(pDb, iProject)
    for v in list(pDb[sCOL_VALUES].find(vFilter)):
        if not vUsed[(v["VLIST"], v["VVALUE"])] and v["VVALUE"] not in vDEFAULTS.get(v["VLIST"], ()) and not is_locked(v["VLIST"], v["VVALUE"]):
            pDb[sCOL_VALUES].delete_one({"IVALUEID": v["IVALUEID"]})
    for v in sorted(pDb[sCOL_NODES].find(vFilter), key=lambda v: -v["ILEVEL"]):
        bUsed = any(pDb[sCol].find_one(rows_under(pDb, v)) for sCol in aCOLS)
        if not bUsed and not pDb[sCOL_NODES].find_one({"IPARENTID": v["INODEID"]}):
            pDb[sCOL_NODES].delete_one({"INODEID": v["INODEID"]})
    return f"{nGone} data dihapus"


def own_rows(pDb, pProjectId: int) -> int:
    return sum(pDb[s].count_documents({"IPROJID": pProjectId, "BDEMO": {"$ne": "Y"}, "BACTIVE": "Y"}) for s in aCOLS)


def take_over(pDb, pProjectId: int) -> None:
    """Data buatan sendiri dianggap data dummy, jadi ikut dibuang oleh clear()."""
    for sCol in (*aCOLS, sCOL_NODES, sCOL_VALUES):
        pDb[sCol].update_many({"IPROJID": pProjectId}, {"$set": {"BDEMO": "Y"}})


def _backup() -> bool:
    from scripts.backup import run_backup  # hanya dipakai untuk online
    vFolder = Path(get_settings().BACKUP_DIR or Path.home() / "Downloads" / "Rampio-Backup")
    print(f"Mencadangkan isi online dulu ke {vFolder} ...")
    try:
        print(run_backup(vFolder))
        return True
    except (OSError, ValueError) as vError:
        print(f"GAGAL  {vError}\nTidak ada yang diubah.")
        return False


def _ask(pDb, pProject: dict) -> str:
    """Untuk online. Hasil: y = isi, data sendiri tetap; g = ganti semuanya; selain itu dilewati."""
    iProject = pProject["IPROJID"]
    nOwn = own_rows(pDb, iProject)
    nLinks = pDb[sCOL_LINKS].count_documents({"IPROJID": iProject, "BACTIVE": "Y", "DEXPIRES": {"$gt": now_utc()}})
    print(f"\n{pProject['VPROJCD']} {pProject['VPROJNM']}: {nOwn} data buatan sendiri{', Timeline akan diganti' if pProject.get('OPLAN') and pProject['VPROJCD'] in vSTAGES else ''}")
    if nLinks:
        print(f"  PERHATIAN: ada {nLinks} link client yang masih aktif. Client akan melihat data dummy ini.")
    return input("  y = isi dan data sendiri tetap ada, g = ganti SEMUA data log-nya, n = lewati: ").strip().lower()


def main() -> int:
    bOnline = "--online" in sys.argv
    pick_database()
    vCfg, vDb, bClear, bNew = get_settings(), get_db(), "--hapus" in sys.argv, "--baru" in sys.argv
    print(f"Database tujuan: {vCfg.MONGODB_DB}\n")
    if not bOnline and (vCfg.MONGODB_DB != "DVMYDFM" or vCfg.APP_ENV != "development"):
        print("DITOLAK: untuk database online, tambahkan --online.")
        return 1
    try:
        vUser = vDb[sCOL_USERS].find_one({"VROLE": "ADMIN", "VSTATUS": "ACTIVE", "BACTIVE": "Y"}, sort=[("IUSERID", 1)])
        if not vUser:
            print("Belum ada Admin. Jalankan dulu: python -m scripts.create_admin")
            return 1
        if bOnline and not _backup():
            return 1
        for sCode, vContent in vPROJECTS.items():
            vProject = vDb[sCOL_PROJECTS].find_one({"VPROJCD": sCode, "BACTIVE": "Y"})
            if not vProject:
                print(f"  - {sCode}: project belum ada, dilewati")
                continue
            sWay = _ask(vDb, vProject) if bOnline and not bClear else "y"
            if bClear:
                print(f"  ~ {sCode} {vProject['VPROJNM']}: {clear(vDb, vProject)}")
            elif sWay not in ("y", "g"):
                print(f"  - {sCode}: dilewati")
            elif has_demo(vDb, vProject["IPROJID"]) and not bNew and not bOnline:
                print(f"  = {sCode} {vProject['VPROJNM']}: sudah ada data dummy, dilewati")
            else:
                if sWay == "g":
                    take_over(vDb, vProject["IPROJID"])
                if bNew or bOnline:
                    clear(vDb, vProject)
                print(f"  + {sCode} {vProject['VPROJNM']}: {fill(vDb, vUser, vProject, vContent)}")
    except PyMongoError as vError:
        print(f"\nGAGAL: {vError}")
        return 1
    print("\nSelesai." if bClear else f"\nSelesai. Untuk menghapusnya lagi: python -m scripts.dummy_data --hapus{' --online' if bOnline else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
