# =========================
# DATA DUMMY untuk mencoba SIT, UAT, List Issue, dan Master. Hanya untuk database percobaan (DVMYDFM).
# Dari folder backend:  python -m scripts.dummy_data            mengisi project yang belum punya data dummy
#                       python -m scripts.dummy_data --baru     mengganti data dummy lama dengan versi terbaru
#                       python -m scripts.dummy_data --hapus    menghapus data dummy saja; data buatan Anda tetap ada
# Project dikenali dari KODE-nya (ANT, ASE, MYF, MYV, WED) dan tidak dibuat otomatis.
# =========================
import sys
from datetime import timedelta

from pymongo.errors import PyMongoError

from core.database import (get_db, sCOL_EDITS, sCOL_ISSUES, sCOL_LOGS, sCOL_NODES, sCOL_PROJECTS, sCOL_SCENARIOS, sCOL_SEQS, sCOL_USERS,
                           sCOL_VALUES)
from core.sequence import next_seq
from core.settings import get_settings, pick_database
from core.timeutil import now_utc, to_wib
from scripts.dummy_content import vLOGS, vPROJECTS
from services.file.file_service import drop_files
from services.log.log_service import add_log
from services.master.node_service import rows_under
from services.master.value_service import count_used, is_locked, learn, seed_defaults, vDEFAULTS
from services.record.kinds import aLEVELS, aRESULT, kind_of, values_of
from services.record.record_service import build_docs

vSTATUS = {"P": "PASSED", "F": "FAILED", "O": "OPEN", "C": "OPEN"}
vTYPE = {"P": "Positive", "N": "Negative", "E": "Edge"}
vISSUE_STATUS = {"READY FOR RETEST": "DONE", "DONE": "PASSED"}  # nama lama di dummy_content
aCOLS = (sCOL_SCENARIOS, sCOL_ISSUES)


def _day(pDate) -> str:
    return to_wib(pDate).date().isoformat()


def _retest(pTurn: int, pContent: dict, pTested) -> tuple[dict, dict]:
    """Contoh perbaikan untuk tes yang FAILED, bergantian: dikerjakan, menunggu retest, di-reopen, lulus setelah dua putaran."""
    sTester, sDeveloper, _ = pContent["People"]
    def day(n: int) -> str:
        return _day(pTested + timedelta(days=n))
    vFirst = {"FixedBy": sDeveloper, "Result": "REOPENED", "FixedDate": day(1), "RetestBy": sTester, "RetestDate": day(1),
              "RetestNote": "Still wrong for one case"}
    vBase = {"PicSolving": sDeveloper, "RootCause": "One condition was not checked"}
    vDone = {**vBase, "Solution": "Added the missing check"}
    return [
        ({**vBase, "RetestStatus": "IN PROGRESS", "TargetDate": day(5)}, {}),
        ({**vDone, "RetestStatus": "DONE", "FixedDate": day(1)}, {}),
        ({**vDone, "RetestStatus": "REOPENED", **{s: vFirst[s] for s in ("FixedDate", "RetestBy", "RetestDate", "RetestNote")}}, {}),
        ({**vDone, "RetestStatus": "PASSED", "PicSolving": f"{sDeveloper}, {sTester}", "FixedDate": day(2), "RetestBy": sTester,
          "RetestDate": day(2)}, {"AROUNDS": [vFirst], "VENDDT": day(2)}),
    ][pTurn % 4]


def _sit_rows(pContent: dict, pNow) -> list[tuple[dict, dict]]:
    aRows, nFailed = [], 0
    for n, aItem in enumerate(pContent["Sit"], 1):
        sApp, sSection, sModule, sTab, sTitle, sType, sPriority, sSteps, sExpected, sResult, sActual = (*aItem, "")[:11]
        bRun, dTested = sResult in "PF", pNow - timedelta(days=3 + n * 5 % 9, minutes=n)
        vValues = {
            "Title": sTitle, "Steps": "\n".join(f"{i}. {s}" for i, s in enumerate(sSteps.split("|"), 1)),
            "Application": sApp, "Section": sSection, "Module": sModule, "Tab": sTab,
            "TestType": vTYPE[sType], "Priority": sPriority, "Expected": sExpected, "Status": vSTATUS[sResult],
            "Actual": sActual or ("As expected" if bRun else ""), "Pic": pContent["People"][0] if bRun else "",
            "TestDate": _day(dTested) if bRun else "", "Remarks": "Moved to the next release" if sResult == "C" else "",
        }
        vExtra = {"DCREATED": pNow - timedelta(days=21, minutes=-n), "VENDDT": _day(dTested) if sResult == "P" else ""}
        if sResult == "F":
            vFix, vMore = _retest(nFailed, pContent, dTested)
            vValues.update(vFix)
            vExtra.update(vMore)
            nFailed += 1
        aRows.append((vValues, vExtra))
    return aRows


def _issue_rows(pContent: dict, pKind, pSitKind, pSit: list[dict], pNow) -> list[tuple[dict, dict]]:
    sTester, sDeveloper, sClient = pContent["People"]
    aRows = []
    for n, aItem in enumerate(pContent["Issues"], 1):
        iSit, sTitle, sCategory, sSeverity, sPriority, sOld, sCause, sRoot, sSolution, sRemarks = (*aItem, *[""] * 4)[:10]
        sStatus = vISSUE_STATUS.get(sOld, sOld)
        vSit = values_of(pSitKind, pSit[(iSit - 1) if iSit else n * 3 % len(pSit)])
        dRaised = pNow - timedelta(days=9 - n % 5, minutes=n)
        bFixed, bTested = sStatus in ("DONE", "PASSED", "REOPENED"), sStatus in ("PASSED", "REOPENED")
        sEnd = _day(dRaised + timedelta(days=2))
        aRows.append(({
            "Title": sTitle, **{s: vSit[s] for s in aLEVELS}, "Source": "SIT" if iSit else "Client Scenario", "Category": sCategory,
            "Scenario": vSit["Title"] if iSit else "", "Steps": vSit["Steps"] if iSit else "", "Expected": vSit["Expected"] if iSit else "",
            "Description": vSit["Actual"] if iSit else f"{sTitle}.", "Severity": sSeverity, "Priority": sPriority, "Status": sStatus,
            "RaisedBy": sTester if iSit else sClient, "RaisedParty": "Internal" if iSit else "Client", "RaisedDate": _day(dRaised),
            "AssignedParty": "Internal", "PicSolving": sDeveloper if sStatus not in ("OPEN", "CLOSED") else "",
            "TargetDate": _day(dRaised + timedelta(days=5)) if sStatus == "IN PROGRESS" else "",
            "RootCauseCategory": sCause, "RootCause": sRoot, "Solution": sSolution,
            "FixedDate": _day(dRaised + timedelta(days=1)) if bFixed else "",
            "RetestBy": (sTester if iSit else sClient) if bTested else "", "RetestDate": sEnd if bTested else "",
            "RetestNote": "Still happens on a second try" if sStatus == "REOPENED" else "",
            "Resolution": "Fixed" if sStatus in ("DONE", "PASSED") else ("Not a Bug" if sCategory == "Not an issue" else "Won't Fix") if sStatus == "CLOSED" else "",
            "Remarks": sRemarks,
        }, {"DCREATED": dRaised, "VSRCCD": pSit[iSit - 1]["VSCENCD"] if iSit else "", "VENDDT": sEnd if sStatus in ("PASSED", "CLOSED") else ""}))
    return aRows


def _uat_rows(pContent: dict, pSitKind, pSit: list[dict], pNow) -> list[tuple[dict, dict]]:
    aRows, sClient = [], pContent["People"][2]
    for n, iSit in enumerate(pContent["Uat"]):
        vValues = {**values_of(pSitKind, pSit[iSit - 1]), "Status": "OPEN", **dict.fromkeys(aRESULT, "")}
        vExtra = {"VSRCCD": pSit[iSit - 1]["VSCENCD"], "DCREATED": pNow - timedelta(days=6, minutes=-n)}
        if n < 2:  # satu lulus, satu gagal lalu menunggu retest client
            dTested = pNow - timedelta(days=4)
            vValues.update({"Status": ("PASSED", "FAILED")[n], "Actual": ("As expected", "The result does not match")[n], "Pic": sClient,
                            "Party": "Client", "TestDate": _day(dTested)})
            if n:
                vValues.update(_retest(1, pContent, dTested)[0])
            vExtra["VENDDT"] = "" if n else _day(dTested)
        aRows.append((vValues, vExtra))
    return aRows


def _extra_rows(pContent: dict, pRows: list[tuple], pNow) -> list[tuple[dict, dict]]:
    aRows = []
    for n, aItem in enumerate(pRows):
        sTitle, sText, sModule, sStatus, sSolution, sChannel, sActivity, sHours = (*aItem, *[""] * 4)[:8]
        dRaised = pNow - timedelta(days=3 - n % 3, minutes=n)
        bFixed, bDone = sStatus in ("DONE", "PASSED"), sStatus == "PASSED"
        aRows.append(({
            "Title": sTitle, "Description": sText, "Application": pContent["Sit"][0][0], "Module": sModule, "Status": sStatus, "Source": "Other",
            "RaisedBy": pContent["People"][2], "RaisedParty": "Client", "RaisedDate": _day(dRaised), "Solution": sSolution,
            "PicSolving": pContent["People"][1] if sStatus != "OPEN" else "", "FixedDate": _day(dRaised) if bFixed else "",
            "RetestBy": pContent["People"][2] if bDone else "", "RetestDate": _day(dRaised) if bDone else "",
            "Channel": sChannel, "Activity": sActivity, "Hours": sHours,
        }, {"DCREATED": dRaised, "VENDDT": _day(dRaised) if bDone else ""}))
    return aRows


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
    seed_defaults(pDb, pProject)
    aNodesBefore = {v["INODEID"] for v in pDb[sCOL_NODES].find({"IPROJID": iProject})}
    aValuesBefore = {v["IVALUEID"] for v in pDb[sCOL_VALUES].find({"IPROJID": iProject})}
    vSit = _kind(pDb, iProject, "SIT", "SIT", "SIT")
    vUat = _kind(pDb, iProject, "UAT", "UAT", "UAT_INT")
    vIss = _kind(pDb, iProject, "ISS", "List Issue", "UAT_EXT")

    def build(pKind, pRows):
        return build_docs(pDb, pUser, pProject, pKind, pRows)

    aSit = build(vSit, _sit_rows(pContent, dNow))
    aIssues = build(vIss, _issue_rows(pContent, vIss, vSit, aSit, dNow))
    aDocs = [(vSit, aSit), (vUat, build(vUat, _uat_rows(pContent, vSit, aSit, dNow))), (vIss, aIssues)]
    for sName, sCode, sType, aRows in vLOGS.get(pProject["VPROJCD"], []):
        vKind = _kind(pDb, iProject, sCode, sName, sType)
        aDocs.append((vKind, build(vKind, _extra_rows(pContent, aRows, dNow))))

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
        pDb[vKind.sCol].insert_many([{**v, "BDEMO": "Y"} for v in aRows])
    pDb[sCOL_NODES].update_many({"IPROJID": iProject, "INODEID": {"$nin": list(aNodesBefore)}}, {"$set": {"BDEMO": "Y"}})
    pDb[sCOL_VALUES].update_many({"IPROJID": iProject, "IVALUEID": {"$nin": list(aValuesBefore)}}, {"$set": {"BDEMO": "Y"}})

    aEdits = _edits(iProject, pUser, aDocs)
    iFirst = next_seq(pDb, "SE_LOGEDITS", len(aEdits))
    pDb[sCOL_EDITS].insert_many([{"IEDITID": iFirst + n, **v} for n, v in enumerate(aEdits)])
    return ", ".join(f"{len(aRows)} {vKind.sKind}" for vKind, aRows in aDocs)


def has_demo(pDb, pProjectId: int) -> bool:
    return any(pDb[sCol].find_one({"IPROJID": pProjectId, "BDEMO": "Y"}) for sCol in aCOLS)


def clear(pDb, pProject: dict) -> str:
    iProject, nGone, aCodes = pProject["IPROJID"], 0, []
    vFilter = {"IPROJID": iProject, "BDEMO": "Y"}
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


def main() -> int:
    pick_database()
    vCfg, vDb, bClear, bNew = get_settings(), get_db(), "--hapus" in sys.argv, "--baru" in sys.argv
    print(f"Database tujuan: {vCfg.MONGODB_DB}\n")
    if vCfg.MONGODB_DB != "DVMYDFM" or vCfg.APP_ENV != "development":
        print("DITOLAK: data dummy hanya boleh untuk database percobaan DVMYDFM.")
        return 1
    try:
        vUser = vDb[sCOL_USERS].find_one({"VROLE": "ADMIN", "VSTATUS": "ACTIVE", "BACTIVE": "Y"}, sort=[("IUSERID", 1)])
        if not vUser:
            print("Belum ada Admin. Jalankan dulu: python -m scripts.create_admin")
            return 1
        for sCode, vContent in vPROJECTS.items():
            vProject = vDb[sCOL_PROJECTS].find_one({"VPROJCD": sCode, "BACTIVE": "Y"})
            if not vProject:
                print(f"  - {sCode}: project belum ada, dilewati")
            elif bClear:
                print(f"  ~ {sCode} {vProject['VPROJNM']}: {clear(vDb, vProject)}")
            elif has_demo(vDb, vProject["IPROJID"]) and not bNew:
                print(f"  = {sCode} {vProject['VPROJNM']}: sudah ada data dummy, dilewati")
            else:
                if bNew:
                    clear(vDb, vProject)
                print(f"  + {sCode} {vProject['VPROJNM']}: {fill(vDb, vUser, vProject, vContent)}")
    except PyMongoError as vError:
        print(f"\nGAGAL: {vError}")
        return 1
    print("\nSelesai." if bClear else "\nSelesai. Untuk menghapusnya lagi: python -m scripts.dummy_data --hapus")
    return 0


if __name__ == "__main__":
    sys.exit(main())
