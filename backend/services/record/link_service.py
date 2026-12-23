# =========================
# HUBUNGAN ANTAR DATA, selalu menunjuk ke belakang:
# - Source ID    : data di tahap sebelumnya yang menjadi asalnya (vSOURCES di kinds.py)
# - Duplicate Of : issue utamanya
# =========================
from core.database import sCOL_ISSUES, sCOL_LOGS, sCOL_SCENARIOS
from core.errors import AppError
from services.record.kinds import Kind, kind_of, vSOURCES


def _find(pDb, pProject: dict, pCol: str, pCodeDb: str, pId: str) -> dict | None:
    return pDb[pCol].find_one({"IPROJID": pProject["IPROJID"], "BACTIVE": "Y", pCodeDb: pId}, {"VKIND": 1})


def _source_logs(pDb, pProject: dict, pType: str) -> list[dict]:
    return list(pDb[sCOL_LOGS].find({"IPROJID": pProject["IPROJID"], "VTYPE": {"$in": list(vSOURCES.get(pType, ()))}}).sort("ILOGID", 1))


def check_links(pDb, pProject: dict, pKind: Kind, pValues: dict, pSelf: str | None = None) -> None:
    """ID harus benar-benar ada di project ini, dan asalnya harus dari tahap sebelumnya. pValues dirapikan ke huruf besar."""
    if sId := pValues.get("DuplicateOf", "").upper():
        if sId == pSelf:
            raise AppError(422, "ISS_SELF", {"Fields": ["DuplicateOf"]})
        if not _find(pDb, pProject, sCOL_ISSUES, "VISSUECD", sId):
            raise AppError(422, "ISS_UNKNOWN", {"Fields": ["DuplicateOf"]}, s=sId)
        pValues["DuplicateOf"] = sId
    if sId := pValues.get("SourceId", "").upper():
        aLogs = {v["VLOGCD"] for v in _source_logs(pDb, pProject, pKind.sType)}
        vFound = _find(pDb, pProject, sCOL_SCENARIOS, "VSCENCD", sId) or _find(pDb, pProject, sCOL_ISSUES, "VISSUECD", sId)
        if not vFound:
            raise AppError(422, "ISS_UNKNOWN", {"Fields": ["SourceId"]}, s=sId)
        if vFound["VKIND"] not in aLogs:
            raise AppError(422, "SOURCE_LATER", {"Fields": ["SourceId"]}, s=sId)
        pValues["SourceId"] = sId


def check_unlinked(pDb, pProject: dict, pIssueCode: str) -> None:
    """Issue tidak bisa dihapus selama masih ditunjuk data lain, supaya tidak ada ID yang menggantung."""
    vFind = {"IPROJID": pProject["IPROJID"], "BACTIVE": "Y"}
    aUsers = [v["VSCENCD"] for v in pDb[sCOL_SCENARIOS].find({**vFind, "VSRCCD": pIssueCode})]
    aUsers += [v["VISSUECD"] for v in pDb[sCOL_ISSUES].find({**vFind, "$or": [{"VDUPOF": pIssueCode}, {"VSRCCD": pIssueCode}]})]
    if aUsers:
        raise AppError(409, "ISS_LINKED", s=", ".join(aUsers[:5]))


def list_issues(pDb, pProject: dict) -> list[dict]:
    """Semua issue project ini, untuk Duplicate Of. Terbaru dulu."""
    return [{"Id": v["VISSUECD"], "Title": v["VTITLE"], "Status": v["VSTATUS"]} for v in pDb[sCOL_ISSUES].find(
        {"IPROJID": pProject["IPROJID"], "BACTIVE": "Y"}, {"VISSUECD": 1, "VTITLE": 1, "VSTATUS": 1}).sort("IISSUEID", -1)]


def list_sources(pDb, pProject: dict, pLog: dict) -> list[dict]:
    """Data dari tahap sebelumnya yang boleh dipilih sebagai Source ID di log ini."""
    aOut = []
    for vLog in _source_logs(pDb, pProject, pLog["VTYPE"]):
        vKind = kind_of(vLog)
        aOut += [{"Id": v[vKind.sCodeDb], "Title": v["VTITLE"], "Status": v["VSTATUS"]} for v in pDb[vKind.sCol].find(
            {"IPROJID": pProject["IPROJID"], "VKIND": vLog["VLOGCD"], "BACTIVE": "Y"}, {vKind.sCodeDb: 1, "VTITLE": 1, "VSTATUS": 1}).sort("INUMBER", 1)]
    return aOut
