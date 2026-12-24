# =========================
# PROJECT: daftar, buat, ubah nama & lama riwayat
# =========================
import re

from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.auth_deps import member_access
from core.database import sCOL_MEMBERS, sCOL_PROJECTS, sCOL_SCENARIOS
from core.errors import AppError
from core.parallel import together
from core.sequence import next_seq
from core.timeutil import now_utc
from services.log.log_service import add_log, final_status, nLOG_VERSION
from services.master.value_service import seed_defaults
from services.project import category_service, edit_log

# Warna awal, urut ICOLOR. Harus sama dengan aPRESETS di frontend (features/projects/color.js). Warna pilihan sendiri disimpan di VCOLOR.
aCOLORS = ("#2563eb", "#0b7d57", "#8142cf", "#b4500b", "#0c7288", "#b02468", "#dc2626", "#ca8a04", "#4d7c0f", "#475569")
_reCOLOR = re.compile(r"^#[0-9a-f]{6}$")
_reCODE = re.compile(r"^[A-Z][A-Z0-9]{1,4}$")


def project_res(pDb, pProject: dict, pCats: list[dict] | None = None) -> dict:
    return {
        "ProjectId": pProject["IPROJID"],
        "Code": pProject["VPROJCD"],
        "Name": pProject["VPROJNM"],
        "Color": color_of(pProject),
        "DefaultColor": aCOLORS[pProject["ICOLOR"] % len(aCOLORS)],
        "Access": pProject.get("sAccess", "MANAGE"),
        "KeepMonths": pProject["IKEEPMON"],
        "LastUsed": pProject.get("DLASTUSED"),
        "CreatedAt": pProject["DCREATED"],
        **category_service.category_res(pCats if pCats is not None else category_service.load(pDb), pProject),
    }


def color_of(pProject: dict) -> str:
    return pProject.get("VCOLOR") or aCOLORS[pProject["ICOLOR"] % len(aCOLORS)]


def _free_color(pDb, pProjectId: int) -> int:
    """Warna yang belum dipakai project lain, supaya project mudah dibedakan. Bila semua terpakai, bergiliran."""
    aUsed = {color_of(v) for v in pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"}, {"ICOLOR": 1, "VCOLOR": 1})}
    return next((i for i, s in enumerate(aCOLORS) if s not in aUsed), (pProjectId - 1) % len(aCOLORS))


def set_color(pDb, pUser: dict, pProject: dict, pColor: str) -> dict:
    """Kosong = kembali ke warna awal. Berlaku untuk semua orang di project ini, termasuk client."""
    sColor = pColor.strip().lower()
    if sColor and not _reCOLOR.match(sColor):
        raise AppError(422, "INVALID_REQUEST")
    vNew = {**pProject, "VCOLOR": sColor}
    if color_of(vNew) != color_of(pProject):
        pDb[sCOL_PROJECTS].update_one({"IPROJID": pProject["IPROJID"]}, {"$set": {"VCOLOR": sColor, "DUPDATED": now_utc()}})
        edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pProject["VPROJCD"], "Project Color", color_of(pProject), color_of(vNew))
    return project_res(pDb, vNew)


def _clean_name(pName: str) -> str:
    sName = " ".join(pName.split())
    if not 1 <= len(sName) <= 60:
        raise AppError(422, "PROJECT_NAME")
    return sName


def _check_keep(pMonths: int) -> int:
    if pMonths not in edit_log.aKEEP:
        raise AppError(422, "KEEP_INVALID")
    return pMonths


def list_projects(pDb, pUser: dict) -> list[dict]:
    """Admin melihat semua project. User lain hanya project yang diberikan."""
    vFilter = {"BACTIVE": "Y"}
    vMine = {}
    if pUser["VROLE"] != "ADMIN":
        vMine = {v["IPROJID"]: member_access(v) for v in pDb[sCOL_MEMBERS].find({"IUSERID": pUser["IUSERID"], "BACTIVE": "Y"})}
        vFilter["IPROJID"] = {"$in": list(vMine)}
    aRows, aCats = together(lambda: list(pDb[sCOL_PROJECTS].find(vFilter)), lambda: category_service.load(pDb))
    vTests = _tests(pDb, [v["IPROJID"] for v in aRows])
    return [{**project_res(pDb, {**v, "sAccess": vMine.get(v["IPROJID"], "MANAGE")}, aCats), "Tests": vTests.get(v["IPROJID"], {"Passed": 0, "Total": 0})}
            for v in sorted(aRows, key=lambda v: v["VPROJNM"].lower())]


def _tests(pDb, pIds: list[int]) -> dict[int, dict]:
    """Skenario yang lulus menurut hasil akhirnya, dari semua log tes. CLOSED tidak dihitung, sama seperti Overview (logStats.js)."""
    vOut: dict[int, dict] = {}
    for v in pDb[sCOL_SCENARIOS].aggregate([
        {"$match": {"IPROJID": {"$in": pIds}, "BACTIVE": "Y"}},
        {"$group": {"_id": {"IPROJID": "$IPROJID", "VSTATUS": "$VSTATUS", "VRETSTAT": "$VRETSTAT"}, "N": {"$sum": 1}}},
    ]):
        sStatus = final_status(v["_id"], True)
        if sStatus != "CLOSED":
            vNow = vOut.setdefault(v["_id"]["IPROJID"], {"Passed": 0, "Total": 0})
            vNow["Total"] += v["N"]
            vNow["Passed"] += v["N"] if sStatus == "PASSED" else 0
    return vOut


vFIRST_LOGS = {"SIT": ("SIT", "SIT"), "UAT_INT": ("UAT", "UAT"), "UAT_EXT": ("List Issue", "ISS")}  # jenis: (nama, kode). Log lain dibuat lewat menu Log baru


def create_project(pDb, pUser: dict, pName: str, pCode: str, pMonths: int, pLogs: list[str] = ("SIT",), pCategory: str = "") -> dict:
    sName, sCode = _clean_name(pName), pCode.strip().upper()
    _check_keep(pMonths)
    if not _reCODE.match(sCode):
        raise AppError(422, "PROJECT_CODE")
    if vSame := pDb[sCOL_PROJECTS].find_one({"VPROJCD": sCode}):
        raise AppError(409, "PROJECT_CODE_TAKEN" if vSame["BACTIVE"] == "Y" else "PROJECT_CODE_DELETED")
    vCategory = category_service.assign(pDb, {}, pCategory)
    iProject = next_seq(pDb, "SE_MSTPROJECTS")
    dNow = now_utc()
    vProject = {
        "IPROJID": iProject,
        "VPROJCD": sCode,  # dipakai di ID data (MYF-SIT-0001), jadi tidak bisa diubah
        "VPROJNM": sName,
        **vCategory,
        "ICOLOR": _free_color(pDb, iProject),
        "IKEEPMON": pMonths,
        "ILOGVER": nLOG_VERSION,
        "DPURGED": dNow,
        "DLASTUSED": dNow,
        "BACTIVE": "Y",
        "DCREATED": dNow,
        "DUPDATED": dNow,
    }
    try:
        pDb[sCOL_PROJECTS].insert_one(vProject)
    except DuplicateKeyError as vError:
        raise AppError(409, "PROJECT_CODE_TAKEN") from vError
    seed_defaults(pDb, vProject)
    for sType, (sLog, sLogCode) in vFIRST_LOGS.items():
        if sType in pLogs:
            add_log(pDb, iProject, sLog, sLogCode, sType)
    edit_log.write_edit(pDb, iProject, pUser, sCode, "Created", "", sName)
    write_audit(pDb, pUser["IUSERID"], "PROJECT_CREATED", "PROJECT", iProject)
    return project_res(pDb, vProject)


def open_project(pDb, pProject: dict) -> dict:
    seed_defaults(pDb, pProject)  # untuk project yang dibuat sebelum daftar ini ada
    edit_log.purge(pDb, pProject)
    return project_res(pDb, pProject)


def update_project(pDb, pUser: dict, pProject: dict, pName: str, pMonths: int, pConfirm: bool, pCategory: str | None = None) -> dict:
    """Memendekkan durasi menghapus riwayat lama, jadi jumlahnya diberitahukan dulu dan harus disetujui (pConfirm). pCategory None = tidak diubah."""
    iProject, sName = pProject["IPROJID"], _clean_name(pName)
    _check_keep(pMonths)
    nOld = edit_log.count_older(pDb, iProject, pMonths) if pMonths < pProject["IKEEPMON"] else 0
    if nOld and not pConfirm:
        raise AppError(409, "KEEP_SHORTER", {"Count": nOld}, n=nOld)

    bMove = pCategory is not None and pCategory != (pProject.get("VCATID") or "")
    vNew = {"VPROJNM": sName, "IKEEPMON": pMonths, "DUPDATED": now_utc(), **(category_service.assign(pDb, pProject, pCategory) if bMove else {})}
    pDb[sCOL_PROJECTS].update_one({"IPROJID": iProject}, {"$set": vNew})
    vProject = {**pProject, **vNew}
    if nOld:
        nGone = edit_log.purge(pDb, vProject, True)
        write_audit(pDb, pUser["IUSERID"], "HISTORY_PURGED", "PROJECT", iProject, {"Months": pMonths, "Count": nGone})
    for sField, sKey in (("Project Name", "VPROJNM"), ("History (Months)", "IKEEPMON")):
        if pProject[sKey] != vProject[sKey]:
            edit_log.write_edit(pDb, iProject, pUser, pProject["VPROJCD"], sField, pProject[sKey], vProject[sKey])
    vRes = project_res(pDb, vProject)
    if bMove:
        edit_log.write_edit(pDb, iProject, pUser, pProject["VPROJCD"], "Category", project_res(pDb, pProject)["CategoryId"], vRes["CategoryId"])
    return vRes
