# =========================
# TRASH DI DALAM PROJECT: data log, gambar, dan log. Project utuh ada di services/project/trash.py.
#   Data   : tetap di tabelnya. BACTIVE N = di Trash, P = sedang dihapus permanen, L = ikut log-nya yang di Trash.
#   Gambar : barisnya dipindah dari TXNFILES ke TXNTRASH, jadi hilang dari semua layar. File aslinya belum disentuh.
#   Log    : barisnya dipindah ke TXNTRASH, dan semua isinya menjadi L.
# Terhapus permanen lewat tombol, atau sendiri setelah nDAYS hari. Yang terhenti di tengah dilanjutkan pemanggilan berikutnya.
# =========================
import logging
import re
from datetime import timedelta
from math import ceil
from time import monotonic

from core.audit import write_audit
from core.database import sCOL_EDITS, sCOL_FILES, sCOL_ISSUES, sCOL_LINKS, sCOL_LOGS, sCOL_NOTIFS, sCOL_PHASES, sCOL_PROJECTS, sCOL_SCENARIOS, sCOL_TRASH
from core.errors import AppError
from core.i18n import tr
from core.sequence import next_seq
from core.settings import sAPP
from core.timeutil import now_utc
from services.master.value_service import learn_cached
from services.project import edit_log
from services.project.trash import nDAYS
from services.record.kinds import kind_of, values_of
from services.trash import trash_files

vLog = logging.getLogger("mydfmesh")
vROWS = {"S": (sCOL_SCENARIOS, "ISCENID", "VSCENCD"), "I": (sCOL_ISSUES, "IISSUEID", "VISSUECD")}
vPICTURES = {"PROBLEM": "Evidence", "FIX": "Fix Evidence"}
aSTAMP = ("DDELETED", "VDELETER", "IDELETER")
sGONE = "Deleted permanently"
vSYSTEM = {"IUSERID": 0, "VDISPNAME": "Rampio"}
_reKEY = re.compile(r"^([SIT])(\d{1,15})$")


def stamp(pUser: dict) -> dict:
    return {"DDELETED": now_utc(), "VDELETER": pUser["VDISPNAME"], "IDELETER": pUser["IUSERID"]}


# =========================
# MASUK TRASH
# =========================
def put_row(pDb, pUser: dict, pCol: str, pId: str, pRowId: int) -> None:
    pDb[pCol].update_one({pId: pRowId, "BACTIVE": "Y"}, {"$set": {"BACTIVE": "N", "DUPDATED": now_utc(), **stamp(pUser)}})


def put_picture(pDb, pUser: dict, pFile: dict, pCode: str) -> None:
    pDb[sCOL_TRASH].insert_one({
        "ITRASHID": next_seq(pDb, "SE_TXNTRASH"), "IPROJID": pFile["IPROJID"], "VTYPE": "PICTURE", "IITEMID": pFile["IFILEID"], "VITEMCD": pCode, "VTITLE": pFile["VNAME"],
        "VKIND": pFile["VKIND"], "IROWID": pFile["IROWID"], "OITEM": {s: v for s, v in pFile.items() if s != "_id"}, "BPURGE": False, **stamp(pUser)})
    pDb[sCOL_FILES].delete_one({"IFILEID": pFile["IFILEID"]})


def _check_unlinked(pDb, pProjectId: int, pCol: str, pCode: str) -> None:
    """Issue di log ini masih ditunjuk data di log lain."""
    if pCol != sCOL_ISSUES:
        return
    vMine = {"IPROJID": pProjectId, "BACTIVE": "Y"}
    aCodes = [v["VISSUECD"] for v in pDb[sCOL_ISSUES].find({**vMine, "VKIND": pCode}, {"VISSUECD": 1})]
    vOut = {**vMine, "VKIND": {"$ne": pCode}}
    aUsers = [v["VSCENCD"] for v in pDb[sCOL_SCENARIOS].find({**vOut, "VSRCCD": {"$in": aCodes}}, {"VSCENCD": 1}).limit(5)]
    aUsers += [v["VISSUECD"] for v in pDb[sCOL_ISSUES].find({**vOut, "$or": [{"VDUPOF": {"$in": aCodes}}, {"VSRCCD": {"$in": aCodes}}]}, {"VISSUECD": 1}).limit(5)]
    if aUsers:
        raise AppError(409, "LOG_LINKED", s=", ".join(aUsers[:5]))


def put_log(pDb, pUser: dict, pLog: dict, pForce: bool = False) -> int:
    """Hasil: jumlah data yang ikut. pForce: untuk restore seluruh project, yang mengganti semua isinya sekaligus."""
    iProject, sCode, sCol = pLog["IPROJID"], pLog["VLOGCD"], kind_of(pLog).sCol
    if not pForce:
        _check_unlinked(pDb, iProject, sCol, sCode)
    vMine = {"IPROJID": iProject, "VKIND": sCode, "BACTIVE": "Y"}
    nRows = pDb[sCol].count_documents(vMine)
    # Terhenti di tengah lalu diulang: catatannya satu, bukan dua
    vSame = {"IPROJID": iProject, "VTYPE": "LOG", "IITEMID": pLog["ILOGID"]}
    iTrash = (pDb[sCOL_TRASH].find_one(vSame, {"ITRASHID": 1}) or {}).get("ITRASHID") or next_seq(pDb, "SE_TXNTRASH")
    pDb[sCOL_TRASH].update_one(vSame, {"$set": {
        "ITRASHID": iTrash, "VITEMCD": sCode, "VTITLE": pLog["VLOGNM"], "VKIND": sCode, "IROWID": 0, "OITEM": {s: v for s, v in pLog.items() if s != "_id"}, "BPURGE": False, **stamp(pUser)}}, upsert=True)
    pDb[sCol].update_many(vMine, {"$set": {"BACTIVE": "L", "DUPDATED": now_utc()}})
    pDb[sCOL_LOGS].delete_one({"ILOGID": pLog["ILOGID"]})
    pDb[sCOL_LINKS].update_many({"IPROJID": iProject}, {"$pull": {"ALOGS": sCode}})  # setelah dipulihkan, log ini dipilih lagi di link client
    return nRows


def codes_in_trash(pDb, pProjectId: int) -> set[str]:
    """Kode log di Trash masih terpakai, supaya isinya tidak tercampur dengan log baru."""
    return {v["VITEMCD"] for v in pDb[sCOL_TRASH].find({"IPROJID": pProjectId, "VTYPE": "LOG"}, {"VITEMCD": 1})}


# =========================
# DAFTAR
# =========================
def _days_left(pAt) -> int:
    return max(0, ceil((pAt + timedelta(days=nDAYS) - now_utc()) / timedelta(days=1)))


def _stamp_old(pDb, pFind: dict) -> None:
    """Data yang dihapus sebelum ada Trash mendapat nDAYS hari penuh mulai sekarang."""
    for sCol, _, _ in vROWS.values():
        pDb[sCol].update_many({**pFind, "BACTIVE": {"$in": ["N", "P"]}, "DDELETED": None}, {"$set": {"DDELETED": now_utc(), "VDELETER": "", "IDELETER": 0}})


def _entry(pKey: str, pType: str, pId: str, pTitle: str, pPictures: int, pDoc: dict, pPurging: bool, pRows: int = 0) -> dict:
    return {"ProjectId": pDoc["IPROJID"], "Key": pKey, "Type": pType, "Id": pId, "Title": pTitle, "Pictures": pPictures, "Rows": pRows, "DeletedBy": pDoc.get("VDELETER") or "", "DeletedAt": pDoc["DDELETED"],
            "DaysLeft": _days_left(pDoc["DDELETED"]), "Purging": pPurging}


def list_items(pDb, pProject: dict, pUser: dict) -> list[dict]:
    """Yang paling cepat terhapus di atas. Edit hanya melihat yang ia hapus sendiri."""
    vMore = {} if pProject["sAccess"] == "MANAGE" else {"IDELETER": pUser["IUSERID"]}
    return [{s: x for s, x in v.items() if s != "ProjectId"} for v in _list(pDb, {"IPROJID": pProject["IPROJID"]}, vMore)]


def _list(pDb, pWhere: dict, pMore: dict) -> list[dict]:
    """Jumlah perintah ke database sama, untuk satu maupun banyak project."""
    _stamp_old(pDb, pWhere)
    vMine, vNames = {**pWhere, **pMore}, {}
    for v in pDb[sCOL_TRASH].find({**pWhere, "VTYPE": "LOG"}, {"IPROJID": 1, "VITEMCD": 1, "VTITLE": 1}):
        vNames[(v["IPROJID"], v["VITEMCD"])] = v["VTITLE"]
    for v in pDb[sCOL_LOGS].find(pWhere, {"IPROJID": 1, "VLOGCD": 1, "VLOGNM": 1}):
        vNames[(v["IPROJID"], v["VLOGCD"])] = v["VLOGNM"]
    aOut = []
    for sTable, (sCol, sId, sCode) in vROWS.items():
        for v in pDb[sCol].find({**vMine, "BACTIVE": {"$in": ["N", "P"]}}, {s: 1 for s in ("IPROJID", sId, sCode, "VTITLE", "VKIND", "IFILES", "BACTIVE", *aSTAMP)}):
            sType = vNames.get((v["IPROJID"], v["VKIND"]), v["VKIND"])
            aOut.append(_entry(f"{sTable}{v[sId]}", sType, v[sCode], v["VTITLE"], v.get("IFILES") or 0, v, v["BACTIVE"] == "P"))
    for v in pDb[sCOL_TRASH].find(vMine):
        nRows, nFiles = _inside(pDb, v) if v["VTYPE"] == "LOG" else (0, 1)
        aOut.append(_entry(f"T{v['ITRASHID']}", {"LOG": "Log", "PICTURE": "Picture"}[v["VTYPE"]], v["VITEMCD"], v["VTITLE"], nFiles, v, v["BPURGE"], nRows))
    return sorted(aOut, key=lambda v: (v["DeletedAt"], v["Key"]))


def _inside(pDb, pEntry: dict) -> tuple[int, int]:
    """(data, gambar) di dalam log yang di Trash."""
    vFind = {"IPROJID": pEntry["IPROJID"], "VKIND": pEntry["VITEMCD"]}
    return pDb[kind_of(pEntry["OITEM"]).sCol].count_documents({**vFind, "BACTIVE": "L"}), pDb[sCOL_FILES].count_documents(vFind)


# =========================
# MENGAMBIL YANG DIPILIH. Yang bukan milik project ini, atau bukan hapusan user Edit ini, dianggap tidak ada
# =========================
def _pick(pDb, pProject: dict, pUser: dict, pKeys: list[str], pPurging: bool) -> tuple[list[dict], list[tuple[str, dict]]]:
    """Hasil: (isi TXNTRASH, [(tabel, baris data)])."""
    vIds: dict[str, list[int]] = {"S": [], "I": [], "T": []}
    for sKey in pKeys:
        if not (m := _reKEY.match(sKey)):
            raise AppError(422, "INVALID_REQUEST")
        vIds[m[1]].append(int(m[2]))
    vMine = {"IPROJID": pProject["IPROJID"], **({} if pProject["sAccess"] == "MANAGE" else {"IDELETER": pUser["IUSERID"]})}
    aTrash = list(pDb[sCOL_TRASH].find({**vMine, "ITRASHID": {"$in": vIds["T"]}, **({} if pPurging else {"BPURGE": False})}))
    aState = ["N", "P"] if pPurging else ["N"]
    return aTrash, [(s, v) for s in ("I", "S") for v in pDb[vROWS[s][0]].find({**vMine, vROWS[s][1]: {"$in": vIds[s]}, "BACTIVE": {"$in": aState}})]


# =========================
# MEMULIHKAN. Urutannya log, issue, skenario, gambar: yang dipilih bersamaan saling tersedia
# =========================
def restore(pDb, pUser: dict, pProject: dict, pKeys: list[str]) -> dict:
    """Yang tidak bisa dipulihkan tidak menghentikan yang lain. Hasil: {Done, Failed: [{Id, Message}]}."""
    aTrash, aRows = _pick(pDb, pProject, pUser, pKeys, False)
    vCache, nDone, aFailed = {}, 0, []
    aWork = [(v["VITEMCD"], lambda v=v: _restore_log(pDb, pUser, pProject, v, vCache)) for v in aTrash if v["VTYPE"] == "LOG"]
    aBack = {v[vROWS[s][2]] for s, v in aRows}
    aWork += [(v[vROWS[s][2]], lambda s=s, v=v: _restore_row(pDb, pUser, pProject, s, v, aBack, vCache)) for s, v in aRows]
    aWork += [(v["VITEMCD"], lambda v=v: _restore_picture(pDb, pUser, pProject, v)) for v in aTrash if v["VTYPE"] == "PICTURE"]
    for sId, fnWork in aWork:
        try:
            fnWork()
            nDone += 1
        except AppError as vError:
            aFailed.append({"Id": sId, "Message": tr(vError.sCode, **vError.vArgs)})
    return {"Done": nDone, "Failed": aFailed}


def _find_log(pDb, pProjectId: int, pCode: str) -> dict:
    vFound = pDb[sCOL_LOGS].find_one({"IPROJID": pProjectId, "VLOGCD": pCode})
    if vFound:
        return vFound
    vGone = pDb[sCOL_TRASH].find_one({"IPROJID": pProjectId, "VTYPE": "LOG", "VITEMCD": pCode}, {"VTITLE": 1})
    raise AppError(409, "TRASH_FIRST", s=vGone["VTITLE"]) if vGone else AppError(409, "TRASH_NO_LOG", s=pCode)


def _restore_row(pDb, pUser: dict, pProject: dict, pTable: str, pRow: dict, pBack: set[str], pCache: dict) -> None:
    sCol, sId, sCode = vROWS[pTable]
    iProject = pProject["IPROJID"]
    vKind = kind_of(_find_log(pDb, iProject, pRow["VKIND"]))
    for sRef in {pRow.get("VSRCCD"), pRow.get("VDUPOF")} - {None, "", *pBack}:  # issue yang ditunjuk harus ada lagi, supaya tidak ada ID yang menggantung
        if pDb[sCOL_ISSUES].find_one({"IPROJID": iProject, "VISSUECD": sRef, "BACTIVE": {"$ne": "Y"}}, {"_id": 1}):
            raise AppError(409, "TRASH_FIRST", s=sRef)
    dNow = now_utc()
    if not pDb[sCol].update_one({sId: pRow[sId], "BACTIVE": "N"}, {"$set": {"BACTIVE": "Y", "DUPDATED": dNow, "DFILED": dNow}, "$unset": dict.fromkeys(aSTAMP, "")}).modified_count:
        raise AppError(404, "TRASH_GONE")
    learn_cached(pDb, iProject, values_of(vKind, pRow), vKind, pCache)  # nilai Master-nya mungkin sudah dihapus karena tidak dipakai
    edit_log.write_edit(pDb, iProject, pUser, pRow[sCode], "Restored", "", pRow["VTITLE"])


def _restore_log(pDb, pUser: dict, pProject: dict, pEntry: dict, pCache: dict) -> None:
    iProject, vDoc = pProject["IPROJID"], dict(pEntry["OITEM"])
    aLogs = list(pDb[sCOL_LOGS].find({"IPROJID": iProject}, {"VLOGCD": 1, "VLOGNM": 1, "VTYPE": 1}))
    if any(v["VLOGCD"] == vDoc["VLOGCD"] for v in aLogs):
        raise AppError(409, "NODE_EXISTS", s=vDoc["VLOGCD"])
    vKind, dNow = kind_of(vDoc), now_utc()
    vMine = {"IPROJID": iProject, "VKIND": vDoc["VLOGCD"], "BACTIVE": "L"}
    aRows = list(pDb[vKind.sCol].find(vMine))
    aRefs = list({v.get(s) for v in aRows for s in ("VSRCCD", "VDUPOF")} - {None, ""})
    if vLost := pDb[sCOL_ISSUES].find_one({"IPROJID": iProject, "VISSUECD": {"$in": aRefs}, "BACTIVE": {"$ne": "Y"}, "VKIND": {"$ne": vDoc["VLOGCD"]}}, {"VISSUECD": 1}):
        raise AppError(409, "TRASH_FIRST", s=vLost["VISSUECD"])
    aNames, sName, n = {v["VLOGNM"].casefold() for v in aLogs}, vDoc["VLOGNM"], 1
    while vDoc["VLOGNM"].casefold() in aNames:  # namanya sudah dipakai log baru: diberi angka
        n += 1
        vDoc["VLOGNM"] = f"{sName[:35]} ({n})"
    if vDoc.get("IPHASEID") and not pDb[sCOL_PHASES].find_one({"IPHASEID": vDoc["IPHASEID"], "IPROJID": iProject}, {"_id": 1}):
        vDoc["IPHASEID"] = 0
    pDb[sCOL_LOGS].insert_one(vDoc)
    pDb[vKind.sCol].update_many(vMine, {"$set": {"BACTIVE": "Y", "DUPDATED": dNow, "DFILED": dNow}})
    pDb[sCOL_TRASH].delete_one({"ITRASHID": pEntry["ITRASHID"]})
    for v in aRows:
        learn_cached(pDb, iProject, values_of(vKind, v), vKind, pCache)
    edit_log.write_edit(pDb, iProject, pUser, vDoc["VLOGCD"], "Restored", "", vDoc["VLOGNM"])


def _restore_picture(pDb, pUser: dict, pProject: dict, pEntry: dict) -> None:
    iProject, vDoc = pProject["IPROJID"], pEntry["OITEM"]
    sCol, sId, _ = _table(pDb, iProject, pEntry["VKIND"])
    vMine = {sId: pEntry["IROWID"], "IPROJID": iProject, "VKIND": pEntry["VKIND"], "BACTIVE": "Y"}
    if not pDb[sCol].find_one(vMine, {"_id": 1}):
        raise AppError(409, "TRASH_FIRST", s=pEntry["VITEMCD"])
    if not pDb[sCOL_TRASH].delete_one({"ITRASHID": pEntry["ITRASHID"], "BPURGE": False}).deleted_count:
        raise AppError(404, "TRASH_GONE")
    pDb[sCOL_FILES].insert_one(dict(vDoc))
    pDb[sCol].update_one(vMine, {"$inc": {"IFILES": 1}, "$set": {"DFILED": now_utc()}})
    edit_log.write_edit(pDb, iProject, pUser, pEntry["VITEMCD"], vPICTURES[vDoc["VGROUP"]], "", vDoc["VNAME"])


def _table(pDb, pProjectId: int, pCode: str) -> tuple[str, str, str]:
    vDoc = _find_log(pDb, pProjectId, pCode)
    return next(v for v in vROWS.values() if v[0] == kind_of(vDoc).sCol)


# =========================
# HAPUS PERMANEN: isinya, gambarnya, riwayatnya, dan notifikasinya. Yang tersisa satu catatan: siapa, kapan, dan ID-nya
# =========================
def purge(pDb, pUser: dict, pProject: dict, pKeys: list[str], pSeconds: float = 20) -> dict:
    """Dipanggil berulang sampai Left kosong. Semua ditandai dulu, jadi tidak ada yang bisa dipulihkan setengah kosong."""
    nStop, iProject = monotonic() + pSeconds, pProject["IPROJID"]
    aTrash, aRows = _pick(pDb, pProject, pUser, pKeys, True)
    pDb[sCOL_TRASH].update_many({"ITRASHID": {"$in": [v["ITRASHID"] for v in aTrash]}}, {"$set": {"BPURGE": True}})
    for sTable, (sCol, sId, _) in vROWS.items():
        pDb[sCol].update_many({sId: {"$in": [v[sId] for s, v in aRows if s == sTable]}, "BACTIVE": "N"}, {"$set": {"BACTIVE": "P"}})
    aWork = [(f"{s}{v[vROWS[s][1]]}", lambda s=s, v=v: _purge_rows(pDb, pUser, iProject, s, [v])) for s, v in aRows]
    aWork += [(f"T{v['ITRASHID']}", lambda v=v: _purge_picture(pDb, pUser, v)) for v in aTrash if v["VTYPE"] == "PICTURE"]
    aWork += [(f"T{v['ITRASHID']}", lambda v=v: _purge_log(pDb, pUser, v, nStop)) for v in aTrash if v["VTYPE"] == "LOG"]
    nDone = 0
    for i, (_, fnWork) in enumerate(aWork):
        if (i and monotonic() > nStop) or fnWork() is False:
            break
        nDone += 1
    if nDone and pUser["IUSERID"]:
        write_audit(pDb, pUser["IUSERID"], "TRASH_PURGED", "PROJECT", iProject, {"Count": nDone})
    return {"Done": nDone, "Left": [sKey for sKey, _ in aWork[nDone:]]}


def _purge_rows(pDb, pUser: dict, pProjectId: int, pTable: str, pRows: list[dict], pNote: bool = True) -> None:
    """pRows dari satu log."""
    sCol, sId, sCode = vROWS[pTable]
    aIds, aCodes = [v[sId] for v in pRows], [v[sCode] for v in pRows]
    vPics = {"IPROJID": pProjectId, "VKIND": {"$in": list({v["VKIND"] for v in pRows})}, "IROWID": {"$in": aIds}}
    trash_files.drop(pDb, [*pDb[sCOL_FILES].find(vPics), *(v["OITEM"] for v in pDb[sCOL_TRASH].find({**vPics, "VTYPE": "PICTURE"}))])
    if pTable == "I":  # data lain di Trash yang menunjuk issue ini tetap bisa dipulihkan
        for sTable, sField in (("S", "VSRCCD"), ("I", "VSRCCD"), ("I", "VDUPOF")):
            pDb[vROWS[sTable][0]].update_many({"IPROJID": pProjectId, sField: {"$in": aCodes}, "BACTIVE": {"$ne": "Y"}}, {"$set": {sField: ""}})
    pDb[sCOL_EDITS].delete_many({"IPROJID": pProjectId, "VITEMID": {"$in": aCodes}})
    pDb[sCOL_NOTIFS].delete_many({"IPROJID": pProjectId, "OARGS.Id": {"$in": aCodes}})
    pDb[sCol].delete_many({sId: {"$in": aIds}, "BACTIVE": {"$ne": "Y"}})
    if pNote:
        edit_log.write_edits(pDb, pProjectId, pUser, [(s, sGONE, "", "") for s in aCodes])


def _purge_log(pDb, pUser: dict, pEntry: dict, pStop: float) -> bool:
    """False = waktunya habis, dilanjutkan pemanggilan berikutnya. Data log ini yang dihapus sendiri-sendiri ikut hilang, karena tidak punya tempat kembali."""
    iProject, sCode = pEntry["IPROJID"], pEntry["VITEMCD"]
    sTable, (sCol, sId, _) = next((s, v) for s, v in vROWS.items() if v[0] == kind_of(pEntry["OITEM"]).sCol)
    vMine = {"IPROJID": iProject, "VKIND": sCode}
    while aFiles := list(pDb[sCOL_FILES].find(vMine).limit(trash_files.nSTEP)):
        trash_files.drop(pDb, aFiles)
        if monotonic() > pStop:
            return False
    while aRows := list(pDb[sCol].find({**vMine, "BACTIVE": {"$ne": "Y"}}).sort(sId, 1).limit(200)):
        _purge_rows(pDb, pUser, iProject, sTable, aRows, pNote=False)
        if monotonic() > pStop:
            return False
    pDb[sCOL_EDITS].delete_many({"IPROJID": iProject, "VITEMID": sCode})
    pDb[sCOL_TRASH].delete_one({"ITRASHID": pEntry["ITRASHID"]})
    edit_log.write_edit(pDb, iProject, pUser, sCode, sGONE, "", "")
    return True


def _purge_picture(pDb, pUser: dict, pEntry: dict) -> None:
    vDoc = pEntry["OITEM"]
    trash_files.drop(pDb, [vDoc])
    vRow = {"IPROJID": vDoc["IPROJID"], "VKIND": vDoc["VKIND"], "IROWID": vDoc["IROWID"]}
    sName, sLabel = vDoc["VNAME"], vPICTURES[vDoc["VGROUP"]]
    if not pDb[sCOL_FILES].find_one({**vRow, "VNAME": sName}, {"_id": 1}):  # nama yang sama masih dipakai gambar lain di data itu
        pDb[sCOL_EDITS].delete_many({"IPROJID": vDoc["IPROJID"], "VITEMID": pEntry["VITEMCD"], "VFIELD": sLabel, "$or": [{"VOLDVAL": sName}, {"VNEWVAL": sName}]})
    edit_log.write_edit(pDb, vDoc["IPROJID"], pUser, pEntry["VITEMCD"], f"{sLabel}: {sGONE.lower()}", "", "")


def run_expired(pDb, pSeconds: float, pProjectId: int | None = None) -> None:
    """Yang sudah nDAYS hari, atau yang penghapusannya terhenti. Dijalankan setiap hari oleh Vercel, dan saat Trash dibuka."""
    nStop, vFind = monotonic() + pSeconds, {} if pProjectId is None else {"IPROJID": pProjectId}
    _stamp_old(pDb, vFind)
    vOld, vDue = {"DDELETED": {"$lte": now_utc() - timedelta(days=nDAYS)}}, {}
    for v in pDb[sCOL_TRASH].find({**vFind, "$or": [{"BPURGE": True}, vOld]}, {"ITRASHID": 1, "IPROJID": 1}):
        vDue.setdefault(v["IPROJID"], []).append(f"T{v['ITRASHID']}")
    for sTable, (sCol, sId, _) in vROWS.items():
        for v in pDb[sCol].find({**vFind, "$or": [{"BACTIVE": "P"}, {"BACTIVE": "N", **vOld}]}, {sId: 1, "IPROJID": 1}):
            vDue.setdefault(v["IPROJID"], []).append(f"{sTable}{v[sId]}")
    for iProject, aKeys in vDue.items():
        try:
            while aKeys and monotonic() < nStop:
                aKeys = purge(pDb, vSYSTEM, {"IPROJID": iProject, "sAccess": "MANAGE"}, aKeys, max(1, nStop - monotonic()))["Left"]
        except AppError as vError:  # tempat gambar sedang tidak bisa dihubungi: dicoba lagi besok
            vLog.error(f"{sAPP} | Trash | project {iProject} | {vError.sCode}")


# =========================
# SEMUA PROJECT (Admin)
# =========================
def list_all(pDb, pProjects: list[dict]) -> list[dict]:
    """pProjects = project yang di Trash (services/project/trash.py). Isi Trash project itu ikut project-nya, jadi tidak ditampilkan sendiri."""
    vCodes = {v["IPROJID"]: v["VPROJCD"] for v in pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"}, {"IPROJID": 1, "VPROJCD": 1})}
    aOut = [{"Key": f"P{v['ProjectId']}", "Type": "Project", "Id": v["Code"], "Title": v["Name"], "Pictures": pDb[sCOL_FILES].count_documents({"IPROJID": v["ProjectId"]}),
             "Rows": sum(pDb[s].count_documents({"IPROJID": v["ProjectId"], "BACTIVE": "Y"}) for s, _, _ in vROWS.values()),
             "DeletedBy": v["DeletedBy"], "DeletedAt": v["DeletedAt"], "DaysLeft": v["DaysLeft"], "Purging": v["Purging"], "ProjectId": v["ProjectId"], "Project": v["Code"]} for v in pProjects]
    aOut += [{**v, "Project": vCodes[v["ProjectId"]]} for v in _list(pDb, {"IPROJID": {"$in": list(vCodes)}}, {})]
    return sorted(aOut, key=lambda v: (v["DeletedAt"], v["Key"]))
