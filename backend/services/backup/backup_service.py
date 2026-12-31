# =========================
# BACKUP PER PROJECT: otomatis tiap malam (routers/cron.py), atau lewat tombol (Admin & Manage).
# Disimpan nKEEP_DAYS hari. nKEEP_MIN yang terbaru tidak pernah dihapus otomatis.
# Tidak ikut: gambar bukti (tetap di tempatnya) dan link client (dibuat baru, supaya link yang sudah ditutup tidak hidup lagi).
# =========================
import logging
from datetime import timedelta
from time import monotonic

from core.audit import write_audit
from core.database import (sCOL_AUDITS, sCOL_CONFIGS, sCOL_DAILY, sCOL_EDITS, sCOL_FILES, sCOL_ISSUES, sCOL_LOGS, sCOL_MEMBERS, sCOL_NODES, sCOL_PHASES, sCOL_PROJECTS,
                           sCOL_REPIMGS, sCOL_REPORTS, sCOL_SCENARIOS, sCOL_SEQS, sCOL_TRASH, sCOL_USERS, sCOL_VALUES)
from core.errors import AppError
from core.settings import get_settings, sAPP
from core.timeutil import now_utc
from services.backup import backup_store
from services.notify import notify_service

vLog = logging.getLogger("mydfmesh")
nKEEP_DAYS, nKEEP_MIN, nWAIT_SECONDS, nLATE_DAYS = 30, 3, 15, 3
nDUE_HOURS = 20
# Tabel milik project yang ikut. Tabel baru yang lupa ditambahkan ketahuan di tests/test_backups.py
aTABLES = (sCOL_LOGS, sCOL_NODES, sCOL_VALUES, sCOL_SCENARIOS, sCOL_ISSUES, sCOL_FILES, sCOL_PHASES, sCOL_DAILY, sCOL_REPORTS, sCOL_REPIMGS, sCOL_MEMBERS, sCOL_EDITS, sCOL_TRASH)
aSTATE = ("DBACKUP", "DBKFAIL")  # keadaan backup di baris project, bukan isi project
vLIVE = {"BACTIVE": {"$in": ["Y", "N"]}}  # N = di Trash, masih bisa dipulihkan


def _rows(pDb, pCol: str, pFind: dict) -> list[dict]:
    return list(pDb[pCol].find(pFind, {"_id": 0}))


def _wrap(pDb, pProjectId: int, pTables: dict) -> dict:
    return {"Format": 1, "App": sAPP, "At": now_utc(), "Database": pDb.name, "ProjectId": pProjectId, "Tables": pTables}


def pack(pDb, pProjectId: int) -> tuple[dict, tuple[int, int, int]]:
    vTables = {s: _rows(pDb, s, {"IPROJID": pProjectId}) for s in (sCOL_PROJECTS, *aTABLES)}
    # Nomor urut dibaca terakhir, jadi tidak pernah lebih kecil dari isi tabelnya
    vTables[sCOL_SEQS] = _rows(pDb, sCOL_SEQS, {"VSEQNM": {"$regex": f"^SE_[A-Z0-9]+_{pProjectId}$"}})
    nRows = sum(v["BACTIVE"] == "Y" for s in (sCOL_SCENARIOS, sCOL_ISSUES) for v in vTables[s])
    return _wrap(pDb, pProjectId, vTables), (nRows, len(vTables[sCOL_LOGS]), len(vTables[sCOL_PHASES]))


def pack_system(pDb) -> tuple[dict, tuple[int, int, int]]:
    """Akun, pengaturan, dan logo laporan bersama. Undangan yang sudah terpakai tidak boleh hidup lagi."""
    vTables = {sCOL_USERS: _rows(pDb, sCOL_USERS, {}), sCOL_CONFIGS: _rows(pDb, sCOL_CONFIGS, {"VCONFCD": {"$not": {"$regex": "^(INVITE|CRON)_"}}}),
               sCOL_REPIMGS: _rows(pDb, sCOL_REPIMGS, {"IPROJID": 0}), sCOL_AUDITS: _rows(pDb, sCOL_AUDITS, {}), sCOL_SEQS: _rows(pDb, sCOL_SEQS, {})}
    return _wrap(pDb, backup_store.nSYSTEM, vTables), (len(vTables[sCOL_USERS]), 0, 0)


def save(pDb, pProjectId: int, pKind: str, pUserId: int = 0) -> dict:
    vData, vCounts = pack(pDb, pProjectId)
    vItem = backup_store.save(pDb.name, pProjectId, pKind, pUserId, vCounts, vData)
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId}, {"$set": {"DBACKUP": vItem["At"]}, "$unset": {"DBKFAIL": ""}})
    return vItem


def make(pDb, pUser: dict, pProject: dict) -> dict:
    """Tombol "Backup sekarang"."""
    backup_store.check_on()
    dLast = pProject.get("DBACKUP")
    nWait = nWAIT_SECONDS - int((now_utc() - dLast).total_seconds()) if dLast else 0
    if nWait > 0:
        raise AppError(429, "BACKUP_WAIT", {"RetryAfter": nWait}, n=nWait)
    vItem = save(pDb, pProject["IPROJID"], "M", pUser["IUSERID"])
    write_audit(pDb, pUser["IUSERID"], "BACKUP_MADE", "PROJECT", pProject["IPROJID"])
    return vItem


# =========================
# DAFTAR
# =========================
def _named(pDb, pItems: list[dict]) -> list[dict]:
    vNames = {v["IUSERID"]: v["VDISPNAME"] for v in pDb[sCOL_USERS].find({"IUSERID": {"$in": list({v["UserId"] for v in pItems})}}, {"IUSERID": 1, "VDISPNAME": 1})}
    return [{**{s: x for s, x in v.items() if s != "UserId"}, "User": vNames.get(v["UserId"], "")} for v in pItems]


def _auto() -> bool:
    return get_settings().APP_ENV == "production"  # di laptop tidak ada jadwal harian


def list_backups(pDb, pUser: dict, pProject: dict) -> dict:
    if not backup_store.is_on():
        return {"On": False, "Auto": False, "CanRestore": False, "Items": []}
    return {"On": True, "Auto": _auto(), "CanRestore": pUser["VROLE"] == "ADMIN", "Items": _named(pDb, backup_store.list_project(pDb.name, pProject["IPROJID"]))}


def _late(pProject: dict) -> bool:
    return (pProject.get("DBACKUP") or pProject["DCREATED"]) < now_utc() - timedelta(days=nLATE_DAYS)


def overview(pDb) -> dict:
    """Halaman Admin: semua project yang masih dipakai."""
    if not backup_store.is_on():
        return {"On": False, "Auto": False, "Place": "", "Size": 0, "Projects": []}
    vAll = backup_store.list_all(pDb.name)
    aProjects = pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"}, {"IPROJID": 1, "VPROJCD": 1, "VPROJNM": 1, "DBACKUP": 1, "DBKFAIL": 1, "DCREATED": 1}).sort("VPROJCD", 1)
    aOut = []
    for v in aProjects:
        aHave = vAll.get(v["IPROJID"], [])
        aOut.append({"ProjectId": v["IPROJID"], "Code": v["VPROJCD"], "Name": v["VPROJNM"], "LastAt": aHave[0]["At"] if aHave else None, "Count": len(aHave),
                     "Size": sum(x["Size"] for x in aHave), "FailedSince": v.get("DBKFAIL"), "State": "FAILED" if v.get("DBKFAIL") else "OK" if aHave else "NONE"})
    return {"On": True, "Auto": _auto(), "Place": backup_store.host(), "Size": sum(x["Size"] for a in vAll.values() for x in a), "Projects": aOut}


def status(pDb) -> dict:
    """Peringatan untuk Admin di halaman Projects."""
    aProjects = list(pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"}, {"DBACKUP": 1, "DCREATED": 1}))
    aDays = [v["DBACKUP"] for v in aProjects if v.get("DBACKUP")]
    return {"On": backup_store.is_on(), "LastAt": max(aDays, default=None), "Late": any(_late(v) for v in aProjects)}


# =========================
# OTOMATIS. Yang paling lama belum di-backup didahulukan; yang tidak sempat dilanjutkan pemanggilan berikutnya.
# =========================
def _prune(pDb, pProjectId: int) -> None:
    dLimit = now_utc() - timedelta(days=nKEEP_DAYS)
    for v in backup_store.list_project(pDb.name, pProjectId)[nKEEP_MIN:]:
        if v["At"] < dLimit:
            backup_store.drop(pDb.name, pProjectId, v["Name"])


def _system(pDb, pDue) -> None:
    aHave = backup_store.list_project(pDb.name, backup_store.nSYSTEM)
    if not aHave or aHave[0]["At"] < pDue:
        vData, vCounts = pack_system(pDb)
        backup_store.save(pDb.name, backup_store.nSYSTEM, "A", 0, vCounts, vData)
        _prune(pDb, backup_store.nSYSTEM)


def run_due(pDb, pSeconds: float) -> int:
    """Hasil: jumlah yang gagal. Kegagalan satu project tidak menghentikan yang lain."""
    if not backup_store.is_on():
        return 0
    nStop, dNow = monotonic() + pSeconds, now_utc()
    dDue, nFailed = dNow - timedelta(hours=nDUE_HOURS), 0
    aProjects = list(pDb[sCOL_PROJECTS].find({**vLIVE, "$or": [{"DBACKUP": None}, {"DBACKUP": {"$lt": dDue}}]}, {"IPROJID": 1, "VPROJCD": 1}).sort("DBACKUP", 1))
    try:
        _system(pDb, dDue)
    except Exception as vError:  # noqa: BLE001 - apa pun sebabnya, backup project tetap dicoba
        nFailed += 1
        vLog.error(f"{sAPP} | Backup | sistem | {vError!r}")
    for v in aProjects:
        if monotonic() > nStop:
            break
        try:
            save(pDb, v["IPROJID"], "A")
            _prune(pDb, v["IPROJID"])
        except Exception as vError:  # noqa: BLE001 - apa pun sebabnya, kegagalannya harus tercatat dan diberitahukan
            nFailed += 1
            vLog.error(f"{sAPP} | Backup | {v['VPROJCD']} | {vError!r}")
            pDb[sCOL_PROJECTS].update_one({"IPROJID": v["IPROJID"], "DBKFAIL": None}, {"$set": {"DBKFAIL": dNow}})
    if nFailed:
        notify_service.backup_failed(pDb, nFailed)
    return nFailed
