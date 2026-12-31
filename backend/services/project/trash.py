# =========================
# TRASH PROJECT (Admin). Dihapus -> masuk Trash, semua akses tertutup -> dihapus permanen manual, atau sendiri setelah nDAYS hari.
# BACTIVE: Y = dipakai, N = di Trash (bisa dipulihkan), P = sedang dihapus permanen (tidak bisa dipulihkan lagi).
# Dihapus sedikit demi sedikit supaya tidak melewati batas waktu server. Kalau terhenti di tengah, tinggal dilanjutkan.
# =========================
import logging
from datetime import timedelta
from math import ceil
from time import monotonic

from core import images
from core.audit import write_audit
from core.database import (get_client, sCOL_BLOBS, sCOL_DAILY, sCOL_EDITING, sCOL_EDITS, sCOL_FILES, sCOL_ISSUES, sCOL_LINKS, sCOL_LOGS, sCOL_MEMBERS, sCOL_NODES, sCOL_NOTIFS,
                           sCOL_PHASES, sCOL_PROJECTS, sCOL_REPIMGS, sCOL_REPORTS, sCOL_SCENARIOS, sCOL_SEQS, sCOL_VALUES)
from core.errors import AppError
from core.parallel import together
from core.settings import aALLOWED_DB, sAPP
from core.timeutil import now_utc
from services.backup import backup_store
from services.project import edit_log

vLog = logging.getLogger("mydfmesh")
nDAYS = 30
nSTEP = 16  # gambar per langkah
# Semua tabel yang barisnya milik satu project. Tabel baru yang lupa ditambahkan ketahuan di tests/test_delete_project.py
aTABLES = (sCOL_LINKS, sCOL_MEMBERS, sCOL_EDITING, sCOL_LOGS, sCOL_NODES, sCOL_VALUES, sCOL_SCENARIOS, sCOL_ISSUES, sCOL_FILES, sCOL_EDITS, sCOL_PHASES, sCOL_DAILY,
           sCOL_REPORTS, sCOL_REPIMGS, sCOL_NOTIFS)


def delete_projects(pDb, pIds: list[int]) -> None:
    """Hanya isi database. Project dihapus terakhir: kalau terhenti di tengah, project-nya masih terlihat dan bisa diulang."""
    vIn = {"IPROJID": {"$in": pIds}}
    pDb[sCOL_BLOBS].delete_many({"IFILEID": {"$in": [v["IFILEID"] for v in pDb[sCOL_FILES].find(vIn, {"IFILEID": 1})]}})
    for sCol in aTABLES:
        pDb[sCol].delete_many(vIn)
    for iProject in pIds:
        pDb[sCOL_SEQS].delete_many({"VSEQNM": {"$regex": f"^SE_[A-Z0-9]+_{iProject}$"}})
    pDb[sCOL_PROJECTS].delete_many(vIn)


# =========================
# MASUK & KELUAR TRASH
# =========================
def _same_code(pProject: dict, pCode: str) -> None:
    """Kode diketik ulang oleh Admin, supaya tidak salah project."""
    if pCode.strip().upper() != pProject["VPROJCD"]:
        raise AppError(422, "PROJECT_CODE_WRONG")


def to_trash(pDb, pUser: dict, pProject: dict, pCode: str) -> None:
    _same_code(pProject, pCode)
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProject["IPROJID"], "BACTIVE": "Y"}, {"$set": {"BACTIVE": "N", "DDELETED": now_utc(), "VDELETER": pUser["VDISPNAME"]}})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pProject["VPROJCD"], "Project", pProject["VPROJNM"], "Trash")
    write_audit(pDb, pUser["IUSERID"], "PROJECT_DELETED", "PROJECT", pProject["IPROJID"])


def list_trash(pDb) -> list[dict]:
    dNow = now_utc()
    return [{"ProjectId": v["IPROJID"], "Code": v["VPROJCD"], "Name": v["VPROJNM"], "DeletedAt": v["DDELETED"], "DeletedBy": v.get("VDELETER") or "",
             "DaysLeft": max(0, ceil((v["DDELETED"] + timedelta(days=nDAYS) - dNow) / timedelta(days=1))), "Purging": v["BACTIVE"] == "P"}
            for v in pDb[sCOL_PROJECTS].find({"BACTIVE": {"$in": ["N", "P"]}, "DDELETED": {"$ne": None}}).sort("DDELETED", -1)]


def restore(pDb, pUser: dict, pProjectId: int) -> dict:
    vProject = pDb[sCOL_PROJECTS].find_one_and_update({"IPROJID": pProjectId, "BACTIVE": "N"}, {"$set": {"BACTIVE": "Y", "DUPDATED": now_utc()}, "$unset": {"DDELETED": "", "VDELETER": ""}})
    if not vProject:
        raise AppError(404, "PROJECT_MISSING")
    edit_log.write_edit(pDb, pProjectId, pUser, vProject["VPROJCD"], "Project", "Trash", vProject["VPROJNM"])
    write_audit(pDb, pUser["IUSERID"], "PROJECT_RESTORED", "PROJECT", pProjectId)
    return vProject


# =========================
# HAPUS PERMANEN
# =========================
def _kept(pDb, pProjectId: int, pRefs: list[str]) -> set[str]:
    """Gambar yang masih dipakai salinan project ini di database lain (laptop atau online) tidak dibuang dari tempatnya."""
    vFind = {"VCLOUDID": {"$in": pRefs}}
    aOthers = [get_client()[s] for s in aALLOWED_DB if s != pDb.name]
    aRows = [*pDb[sCOL_FILES].find({**vFind, "IPROJID": {"$ne": pProjectId}}), *(v for d in aOthers for v in d[sCOL_FILES].find(vFind))]
    return {v["VCLOUDID"] for v in aRows}


def _step(pDb, pProjectId: int) -> int:
    """Satu langkah. Hasil: sisa gambar yang belum dihapus; -1 = selesai, tidak ada yang tersisa."""
    vCloud = {"IPROJID": pProjectId, "VCLOUDID": {"$nin": [None, ""]}}
    aFiles = list(pDb[sCOL_FILES].find(vCloud).limit(nSTEP))
    if not aFiles:
        delete_projects(pDb, [pProjectId])
        return -1
    aRefs = [v["VCLOUDID"] for v in aFiles]
    aGone = sorted(set(aRefs) - _kept(pDb, pProjectId, aRefs))
    together(*(lambda s=s: images.delete(s) for s in aGone))
    vIds = {"IFILEID": {"$in": [v["IFILEID"] for v in aFiles]}}
    pDb[sCOL_BLOBS].delete_many(vIds)
    pDb[sCOL_FILES].delete_many(vIds)
    return pDb[sCOL_FILES].count_documents(vCloud)


def purge(pDb, pUserId: int, pProjectId: int, pCode: str) -> dict:
    """Dipanggil berulang oleh browser sampai Done."""
    vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": pProjectId, "BACTIVE": {"$in": ["N", "P"]}})
    if not vProject:
        raise AppError(404, "PROJECT_MISSING")
    _same_code(vProject, pCode)
    # Ditandai dulu: setelah ini tidak bisa dipulihkan, jadi tidak ada project setengah kosong yang kembali. Gagal = baru saja dipulihkan Admin lain
    if vProject["BACTIVE"] == "N":
        if not pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId, "BACTIVE": "N"}, {"$set": {"BACTIVE": "P"}}).modified_count:
            raise AppError(404, "PROJECT_MISSING")
        write_audit(pDb, pUserId, "PROJECT_PURGED", "PROJECT", pProjectId, {"Code": vProject["VPROJCD"]})
    if not pDb[sCOL_FILES].find_one({"IPROJID": pProjectId, "VCLOUDID": {"$nin": [None, ""]}}, {"_id": 1}):
        backup_store.drop_project(pDb.name, pProjectId)  # sebelum project-nya hilang: kalau gagal, diulang nanti
        images.drop_folder(vProject)
    nLeft = _step(pDb, pProjectId)
    return {"Done": nLeft < 0, "Left": max(0, nLeft)}


def purge_expired(pDb, pSeconds: float) -> None:
    """Yang sudah nDAYS hari di Trash, atau yang penghapusannya terhenti. Dijalankan setiap hari oleh Vercel, dan saat Admin membuka Trash."""
    nStop = monotonic() + pSeconds
    vDue = {"$or": [{"BACTIVE": "N", "DDELETED": {"$lte": now_utc() - timedelta(days=nDAYS)}}, {"BACTIVE": "P"}]}
    for v in list(pDb[sCOL_PROJECTS].find(vDue)):
        try:
            while monotonic() < nStop and not purge(pDb, 0, v["IPROJID"], v["VPROJCD"])["Done"]:
                pass
        except AppError as vError:  # tempat gambar sedang tidak bisa dihubungi, atau baru dipulihkan: dicoba lagi besok
            vLog.error(f"{sAPP} | Trash | {v['VPROJCD']} | {vError.sCode}")
