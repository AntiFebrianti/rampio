# =========================
# PROJECT: daftar, buat, ubah nama & lama riwayat
# =========================
import re

from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.auth_deps import member_access
from core.database import sCOL_MEMBERS, sCOL_PROJECTS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc
from services.log.log_service import add_log, nLOG_VERSION
from services.master.value_service import seed_defaults
from services.project import edit_log

nCOLORS = 6  # jumlah warna project di frontend (styles/project.css)
_reCODE = re.compile(r"^[A-Z][A-Z0-9]{1,4}$")


def project_res(pProject: dict) -> dict:
    return {
        "ProjectId": pProject["IPROJID"],
        "Code": pProject["VPROJCD"],
        "Name": pProject["VPROJNM"],
        "Color": pProject["ICOLOR"],
        "Access": pProject.get("sAccess", "MANAGE"),
        "KeepMonths": pProject["IKEEPMON"],
        "LastUsed": pProject.get("DLASTUSED"),
        "CreatedAt": pProject["DCREATED"],
    }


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
    return [project_res({**v, "sAccess": vMine.get(v["IPROJID"], "MANAGE")})
            for v in sorted(pDb[sCOL_PROJECTS].find(vFilter), key=lambda v: v["VPROJNM"].lower())]


def create_project(pDb, pUser: dict, pName: str, pCode: str, pMonths: int) -> dict:
    sName, sCode = _clean_name(pName), pCode.strip().upper()
    _check_keep(pMonths)
    if not _reCODE.match(sCode):
        raise AppError(422, "PROJECT_CODE")
    if pDb[sCOL_PROJECTS].find_one({"VPROJCD": sCode}):
        raise AppError(409, "PROJECT_CODE_TAKEN")
    iProject = next_seq(pDb, "SE_MSTPROJECTS")
    dNow = now_utc()
    vProject = {
        "IPROJID": iProject,
        "VPROJCD": sCode,  # dipakai di ID data (MYF-SIT-0001), jadi tidak bisa diubah
        "VPROJNM": sName,
        "ICOLOR": (iProject - 1) % nCOLORS,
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
    add_log(pDb, iProject, "SIT", "SIT", "SIT")
    edit_log.write_edit(pDb, iProject, pUser, sCode, "Created", "", sName)
    write_audit(pDb, pUser["IUSERID"], "PROJECT_CREATED", "PROJECT", iProject)
    return project_res(vProject)


def open_project(pDb, pProject: dict) -> dict:
    seed_defaults(pDb, pProject)  # untuk project yang dibuat sebelum daftar ini ada
    edit_log.purge(pDb, pProject)
    return project_res(pProject)


def update_project(pDb, pUser: dict, pProject: dict, pName: str, pMonths: int, pConfirm: bool) -> dict:
    """Memendekkan durasi menghapus riwayat lama, jadi jumlahnya diberitahukan dulu dan harus disetujui (pConfirm)."""
    iProject, sName = pProject["IPROJID"], _clean_name(pName)
    _check_keep(pMonths)
    nOld = edit_log.count_older(pDb, iProject, pMonths) if pMonths < pProject["IKEEPMON"] else 0
    if nOld and not pConfirm:
        raise AppError(409, "KEEP_SHORTER", {"Count": nOld}, n=nOld)

    vNew = {"VPROJNM": sName, "IKEEPMON": pMonths, "DUPDATED": now_utc()}
    pDb[sCOL_PROJECTS].update_one({"IPROJID": iProject}, {"$set": vNew})
    vProject = {**pProject, **vNew}
    if nOld:
        nGone = edit_log.purge(pDb, vProject, True)
        write_audit(pDb, pUser["IUSERID"], "HISTORY_PURGED", "PROJECT", iProject, {"Months": pMonths, "Count": nGone})
    for sField, sKey in (("Project Name", "VPROJNM"), ("History (Months)", "IKEEPMON")):
        if pProject[sKey] != vProject[sKey]:
            edit_log.write_edit(pDb, iProject, pUser, pProject["VPROJCD"], sField, pProject[sKey], vProject[sKey])
    return project_res(vProject)
