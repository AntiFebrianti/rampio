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

# Warna awal, urut ICOLOR. Harus sama dengan aPRESETS di frontend (features/projects/color.js). Warna pilihan sendiri disimpan di VCOLOR.
aCOLORS = ("#2563eb", "#0b7d57", "#8142cf", "#b4500b", "#0c7288", "#b02468", "#dc2626", "#ca8a04", "#4d7c0f", "#475569")
_reCOLOR = re.compile(r"^#[0-9a-f]{6}$")
_reCODE = re.compile(r"^[A-Z][A-Z0-9]{1,4}$")


def project_res(pProject: dict) -> dict:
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
    return project_res(vNew)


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


vFIRST_LOGS = {"SIT": ("SIT", "SIT"), "UAT_INT": ("UAT", "UAT"), "UAT_EXT": ("List Issue", "ISS")}  # jenis: (nama, kode). Log lain dibuat lewat menu Log baru


def create_project(pDb, pUser: dict, pName: str, pCode: str, pMonths: int, pLogs: list[str] = ("SIT",)) -> dict:
    sName, sCode = _clean_name(pName), pCode.strip().upper()
    _check_keep(pMonths)
    if not _reCODE.match(sCode):
        raise AppError(422, "PROJECT_CODE")
    if vSame := pDb[sCOL_PROJECTS].find_one({"VPROJCD": sCode}):
        raise AppError(409, "PROJECT_CODE_TAKEN" if vSame["BACTIVE"] == "Y" else "PROJECT_CODE_DELETED")
    iProject = next_seq(pDb, "SE_MSTPROJECTS")
    dNow = now_utc()
    vProject = {
        "IPROJID": iProject,
        "VPROJCD": sCode,  # dipakai di ID data (MYF-SIT-0001), jadi tidak bisa diubah
        "VPROJNM": sName,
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


# =========================
# HAPUS & PULIHKAN (Admin). Yang dihapus hanya disembunyikan: anggota, link client, dan sync Excel langsung tertutup, tetapi isinya tetap ada.
# Menghapus permanen beserta gambarnya hanya lewat scripts/reset_data.py di laptop.
# =========================
def delete_project(pDb, pUser: dict, pProject: dict, pCode: str) -> None:
    """pCode diketik ulang oleh Admin, supaya tidak salah project."""
    if pCode.strip().upper() != pProject["VPROJCD"]:
        raise AppError(422, "PROJECT_CODE_WRONG")
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProject["IPROJID"]}, {"$set": {"BACTIVE": "N", "DDELETED": now_utc(), "VDELETER": pUser["VDISPNAME"]}})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pProject["VPROJCD"], "Project", pProject["VPROJNM"], "Deleted")
    write_audit(pDb, pUser["IUSERID"], "PROJECT_DELETED", "PROJECT", pProject["IPROJID"])


def list_deleted(pDb) -> list[dict]:
    return [{"ProjectId": v["IPROJID"], "Code": v["VPROJCD"], "Name": v["VPROJNM"], "DeletedAt": v.get("DDELETED"), "DeletedBy": v.get("VDELETER") or ""}
            for v in pDb[sCOL_PROJECTS].find({"BACTIVE": "N"}).sort("DDELETED", -1)]


def restore_project(pDb, pUser: dict, pProjectId: int) -> dict:
    vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": pProjectId, "BACTIVE": "N"})
    if not vProject:
        raise AppError(404, "PROJECT_MISSING")
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId}, {"$set": {"BACTIVE": "Y", "DUPDATED": now_utc()}})
    edit_log.write_edit(pDb, pProjectId, pUser, vProject["VPROJCD"], "Project", "Deleted", vProject["VPROJNM"])
    write_audit(pDb, pUser["IUSERID"], "PROJECT_RESTORED", "PROJECT", pProjectId)
    return project_res(vProject)
