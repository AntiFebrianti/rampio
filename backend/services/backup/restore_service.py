# =========================
# RESTORE SATU PROJECT (khusus Admin, project yang masih dipakai). Keadaan sekarang selalu di-backup dulu, jadi bisa dibatalkan.
#   MISSING : yang ada di backup tetapi sekarang tidak ada atau sudah dihapus dikembalikan. Yang lain tidak disentuh.
#   ALL     : log, data, Master, dan Timeline kembali seperti waktu itu. Data dan log yang dibuat sesudahnya pindah ke Trash.
# Log, data, dan gambar yang masih ada di Trash diambil dari sana, jadi tidak pernah ada dua.
# Tidak pernah berubah: akun, akses anggota, link client, History, nama project, dan gambar. ID yang pernah dipakai tidak dipakai ulang.
# =========================
from datetime import timedelta

from pymongo import ReplaceOne

from core.audit import write_audit
from core.database import (sCOL_CONFIGS, sCOL_DAILY, sCOL_FILES, sCOL_ISSUES, sCOL_LOGS, sCOL_NODES, sCOL_PHASES, sCOL_PROJECTS, sCOL_REPIMGS, sCOL_REPORTS,
                           sCOL_SCENARIOS, sCOL_SEQS, sCOL_TRASH, sCOL_VALUES)
from core.errors import AppError
from core.timeutil import now_utc
from services.auth.user_common import confirm_password
from services.backup import backup_service, backup_store
from services.project import edit_log
from services.trash import trash_service

vROWS = {sCOL_SCENARIOS: ("ISCENID", "VSCENCD"), sCOL_ISSUES: ("IISSUEID", "VISSUECD")}
vIDS = {sCOL_LOGS: "ILOGID", sCOL_NODES: "INODEID", sCOL_VALUES: "IVALUEID", sCOL_PHASES: "IPHASEID"}
vEXTRA = {sCOL_DAILY: "VDAYCD", sCOL_REPORTS: "IREPID", sCOL_REPIMGS: "IIMGID"}  # hanya ditambahkan bila hilang
aSKIP = ("_id", "DUPDATED", "DFILED", "IFILES", *trash_service.aSTAMP)  # bukan isi data
nNAMES, nBATCH, nLOCK_MINUTES = 5, 500, 5
sLOCK = "RESTORE_LOCK"


def _bare(p: dict) -> dict:
    return {s: v for s, v in p.items() if s not in aSKIP}


def _now(pDb, pCol: str, pId: str, pProjectId: int) -> dict:
    return {v[pId]: v for v in pDb[pCol].find({"IPROJID": pProjectId}, {"_id": 0})}


# =========================
# RENCANA: dipakai untuk penjelasan di layar DAN saat dijalankan
# =========================
def _missing(pSnap: dict, pNow: dict) -> dict:
    """Log yang kodenya sudah dipakai log lain tidak bisa kembali, begitu juga isinya."""
    vLogs, vHave = pNow[sCOL_LOGS], {v["VLOGCD"]: v["ILOGID"] for v in pNow[sCOL_LOGS].values()}
    vOut = {s: [] for s in (*vIDS, *vROWS)}
    vOut["Revive"], vOut["Blocked"] = [], []
    for v in pSnap[sCOL_LOGS]:
        if v["ILOGID"] not in vLogs and v["VLOGCD"] not in vHave:
            vOut[sCOL_LOGS].append(v)
    vOwner = {**vHave, **{v["VLOGCD"]: v["ILOGID"] for v in vOut[sCOL_LOGS]}}
    vWas = {v["VLOGCD"]: v["ILOGID"] for v in pSnap[sCOL_LOGS]}
    for sCol, (sId, sCode) in vROWS.items():
        for v in pSnap[sCol]:
            vHere = pNow[sCol].get(v[sId])
            if v["BACTIVE"] != "Y" or (vHere and vHere["BACTIVE"] == "Y"):
                continue
            if vOwner.get(v["VKIND"]) != vWas.get(v["VKIND"]):
                vOut["Blocked"].append(v[sCode])
            elif vHere:
                vOut["Revive"].append((sCol, vHere))  # isi terakhirnya masih ada, dan lebih baru daripada backup
            else:
                vOut[sCol].append(v)
    aNodes, aKeys = set(pNow[sCOL_NODES]) | {0}, {(v["IPARENTID"], v["ILEVEL"], v["VKEY"]) for v in pNow[sCOL_NODES].values()}
    for v in sorted(pSnap[sCOL_NODES], key=lambda v: v["ILEVEL"]):
        if v["INODEID"] not in aNodes and v["IPARENTID"] in aNodes and (v["IPARENTID"], v["ILEVEL"], v["VKEY"]) not in aKeys:
            vOut[sCOL_NODES].append(v)
            aNodes.add(v["INODEID"])
    aKeys = {(v["VLIST"], v["VKEY"]) for v in pNow[sCOL_VALUES].values()}
    vOut[sCOL_VALUES] = [v for v in pSnap[sCOL_VALUES] if v["IVALUEID"] not in pNow[sCOL_VALUES] and (v["VLIST"], v["VKEY"]) not in aKeys]
    vOut[sCOL_PHASES] = [v for v in pSnap[sCOL_PHASES] if v["IPHASEID"] not in pNow[sCOL_PHASES]]
    return vOut


def _read_all(pDb, pProjectId: int) -> dict:
    return {**{s: _now(pDb, s, sId, pProjectId) for s, sId in vIDS.items()}, **{s: _now(pDb, s, v[0], pProjectId) for s, v in vROWS.items()}}


def _part(pNames: list[str]) -> dict:
    return {"Count": len(pNames), "Names": sorted(pNames)[:nNAMES]}


def _pictures(pSnap: dict, pFiles: tuple[set[int], set[int]], pRows: set[tuple[str, int]]) -> dict:
    """pFiles = (yang ada, yang di Trash)."""
    aMine = [v["IFILEID"] for v in pSnap[sCOL_FILES] if (v["VKIND"], v["IROWID"]) in pRows]
    return {"PicturesBack": sum(i in pFiles[1] for i in aMine), "Pictures": sum(i not in pFiles[0] and i not in pFiles[1] for i in aMine)}


def _active(pRows: dict, pId: str) -> set[tuple[str, int]]:
    return {(v["VKIND"], v[pId]) for v in pRows.values() if v["BACTIVE"] == "Y"}


def preview(pDb, pProject: dict, pName: str) -> dict:
    iProject = pProject["IPROJID"]
    vAll = backup_store.load(pDb.name, iProject, pName)
    vSnap, vNow = vAll["Tables"], _read_all(pDb, iProject)
    aFiles = (set(pDb[sCOL_FILES].distinct("IFILEID", {"IPROJID": iProject})),
              set(pDb[sCOL_TRASH].distinct("IITEMID", {"IPROJID": iProject, "VTYPE": "PICTURE", "BPURGE": False})))
    vMiss = _missing(vSnap, vNow)
    aBack = [v[sCode] for s, (_, sCode) in vROWS.items() for v in vMiss[s]] + [v[vROWS[s][1]] for s, v in vMiss["Revive"]]
    aBackRows = {(v["VKIND"], v[vROWS[s][0]]) for s in vROWS for v in vMiss[s]} | {(v["VKIND"], v[vROWS[s][0]]) for s, v in vMiss["Revive"]}
    aBackRows |= {x for s in vROWS for x in _active(vNow[s], vROWS[s][0])}

    aGone, aChanged, aReturn, aRows = [], [], [], set()
    for sCol, (sId, sCode) in vROWS.items():
        vWas = {v[sId]: v for v in vSnap[sCol] if v["BACTIVE"] == "Y"}
        aRows |= {(v["VKIND"], i) for i, v in vWas.items()}
        aGone += [v[sCode] for i, v in vNow[sCol].items() if v["BACTIVE"] == "Y" and i not in vWas]
        for i, v in vWas.items():
            vHere = vNow[sCol].get(i)
            if not vHere or vHere["BACTIVE"] != "Y":
                aReturn.append(v[sCode])
            elif _bare(vHere) != _bare(v):
                aChanged.append(v[sCode])
    # Selain baris data: log, Master, fase. Cukup diketahui berubah atau tidak
    bOther = any({v[sId]: _bare(v) for v in vSnap[s]} != {i: _bare(v) for i, v in vNow[s].items()} for s, sId in vIDS.items())
    return {
        "At": vAll["At"], "Code": pProject["VPROJCD"],
        "MISSING": {"Rows": _part(aBack), "Logs": _part([v["VLOGNM"] for v in vMiss[sCOL_LOGS]]), "Phases": _part([v["VNAME"] for v in vMiss[sCOL_PHASES]]),
                    "Master": len(vMiss[sCOL_NODES]) + len(vMiss[sCOL_VALUES]), "Blocked": _part(vMiss["Blocked"]), **_pictures(vSnap, aFiles, aBackRows)},
        "ALL": {"Rows": _part(aReturn), "Changed": _part(aChanged), "Gone": _part(aGone), "Other": bOther, **_pictures(vSnap, aFiles, aRows)}}


# =========================
# MENJALANKAN. Aman diulang bila terputus di tengah: rencananya dihitung lagi dari keadaan terakhir.
# =========================
def restore(pDb, pUser: dict, pProject: dict, pName: str, pMode: str, pCode: str, pPassword: str) -> dict:
    iProject, dNow = pProject["IPROJID"], now_utc()
    if pCode.strip().upper() != pProject["VPROJCD"]:
        raise AppError(422, "PROJECT_CODE_WRONG")
    vAll = backup_store.load(pDb.name, iProject, pName)  # backup yang rusak ditolak sebelum apa pun berubah
    confirm_password(pDb, pUser, pPassword)
    vMine = {"VCONFCD": f"{sLOCK}_{iProject}"}
    pDb[sCOL_CONFIGS].update_one(vMine, {"$setOnInsert": {"DUPDATED": dNow - timedelta(days=1)}}, upsert=True)
    if not pDb[sCOL_CONFIGS].update_one({**vMine, "DUPDATED": {"$lt": dNow - timedelta(minutes=nLOCK_MINUTES)}}, {"$set": {"DUPDATED": dNow}}).modified_count:
        raise AppError(409, "RESTORE_BUSY")
    try:
        backup_service.save(pDb, iProject, "R", pUser["IUSERID"])
        vSnap = vAll["Tables"]
        _untrash_logs(pDb, pUser, iProject, vSnap)
        nRows = _apply_missing(pDb, iProject, vSnap) if pMode == "MISSING" else _apply_all(pDb, pUser, iProject, vSnap)
        nRows += _untrash_pictures(pDb, iProject, vSnap)
        for sCol, sId in vEXTRA.items():
            aHave = set(pDb[sCol].distinct(sId, {"IPROJID": iProject}))
            _insert(pDb, sCol, [v for v in vSnap[sCol] if v[sId] not in aHave])
        for v in vSnap[sCOL_SEQS]:  # hanya boleh naik
            pDb[sCOL_SEQS].update_one({"VSEQNM": v["VSEQNM"]}, {"$max": {"ISEQVAL": v["ISEQVAL"]}}, upsert=True)
    finally:
        pDb[sCOL_CONFIGS].delete_one(vMine)
    sAt = vAll["At"].strftime("%Y-%m-%d %H:%M UTC")
    edit_log.write_edit(pDb, iProject, pUser, pProject["VPROJCD"], "Restore", "", f"{sAt} ({'missing data only' if pMode == 'MISSING' else 'whole project'}, {nRows} rows)")
    write_audit(pDb, pUser["IUSERID"], "BACKUP_RESTORED", "PROJECT", iProject, {"Backup": pName, "Mode": pMode})
    return {"Rows": nRows}


def _untrash_logs(pDb, pUser: dict, pProjectId: int, pSnap: dict) -> None:
    """Log di Trash yang ada di backup: tempatnya di Trash dilepas, isinya menjadi data Trash biasa, lalu dipulihkan seperti data hilang lainnya."""
    for v in list(pDb[sCOL_TRASH].find({"IPROJID": pProjectId, "VTYPE": "LOG", "IITEMID": {"$in": [x["ILOGID"] for x in pSnap[sCOL_LOGS]]}})):
        for sCol in vROWS:
            pDb[sCol].update_many({"IPROJID": pProjectId, "VKIND": v["VITEMCD"], "BACTIVE": "L"}, {"$set": {"BACTIVE": "N", **trash_service.stamp(pUser)}})
        pDb[sCOL_TRASH].delete_one({"ITRASHID": v["ITRASHID"]})


def _untrash_pictures(pDb, pProjectId: int, pSnap: dict) -> int:
    """Gambar di Trash yang ada di backup dan datanya masih dipakai."""
    nBack, aHave = 0, [v["IFILEID"] for v in pSnap[sCOL_FILES]]
    for v in list(pDb[sCOL_TRASH].find({"IPROJID": pProjectId, "VTYPE": "PICTURE", "BPURGE": False, "IITEMID": {"$in": aHave}})):
        for sCol, (sId, _) in vROWS.items():
            vMine = {"IPROJID": pProjectId, "VKIND": v["VKIND"], sId: v["IROWID"], "BACTIVE": "Y"}
            if pDb[sCol].find_one(vMine, {"_id": 1}) and pDb[sCOL_TRASH].delete_one({"ITRASHID": v["ITRASHID"]}).deleted_count:
                pDb[sCOL_FILES].insert_one(dict(v["OITEM"]))
                pDb[sCol].update_one(vMine, {"$inc": {"IFILES": 1}, "$set": {"DFILED": now_utc()}})
                nBack += 1
    return nBack


def _insert(pDb, pCol: str, pRows: list[dict]) -> None:
    for i in range(0, len(pRows), nBATCH):
        pDb[pCol].insert_many([dict(v) for v in pRows[i:i + nBATCH]])


def _count_files(pDb, pProjectId: int) -> dict[tuple[str, int], int]:
    return {(v["_id"]["K"], v["_id"]["R"]): v["N"] for v in pDb[sCOL_FILES].aggregate(
        [{"$match": {"IPROJID": pProjectId}}, {"$group": {"_id": {"K": "$VKIND", "R": "$IROWID"}, "N": {"$sum": 1}}}])}


def _replace(pDb, pCol: str, pId: str, pRows: list[dict]) -> None:
    for i in range(0, len(pRows), nBATCH):
        pDb[pCol].bulk_write([ReplaceOne({pId: v[pId]}, v, upsert=True) for v in pRows[i:i + nBATCH]], ordered=False)


def _apply_missing(pDb, pProjectId: int, pSnap: dict) -> int:
    vPlan, dNow, vFiles, nRows = _missing(pSnap, _read_all(pDb, pProjectId)), now_utc(), _count_files(pDb, pProjectId), 0
    for sCol in vIDS:
        _insert(pDb, sCol, vPlan[sCol])
    aPhases = {v["IPHASEID"] for v in vPlan[sCOL_PHASES]}
    for v in pSnap[sCOL_LOGS]:  # log yang terlepas karena fasenya dihapus dihubungkan lagi
        if v.get("IPHASEID") in aPhases:
            pDb[sCOL_LOGS].update_one({"ILOGID": v["ILOGID"], "IPHASEID": {"$in": [0, None]}}, {"$set": {"IPHASEID": v["IPHASEID"]}})
    for sCol, (sId, _) in vROWS.items():
        aBack = [*vPlan[sCol], *({**{x: y for x, y in v.items() if x not in trash_service.aSTAMP}, "BACTIVE": "Y"} for s, v in vPlan["Revive"] if s == sCol)]
        _replace(pDb, sCol, sId, [{**v, "DUPDATED": dNow, "DFILED": dNow, "IFILES": vFiles.get((v["VKIND"], v[sId]), 0)} for v in aBack])
        nRows += len(aBack)
    return nRows


def _apply_all(pDb, pUser: dict, pProjectId: int, pSnap: dict) -> int:
    dNow, vFiles, nRows = now_utc(), _count_files(pDb, pProjectId), 0
    vNow, vAt = _read_all(pDb, pProjectId), {"DUPDATED": dNow}
    aCodes = {v["VLOGCD"] for v in pSnap[sCOL_LOGS]}
    for v in vNow[sCOL_LOGS].values():  # log yang dibuat sesudahnya
        if v["VLOGCD"] not in aCodes:
            nRows += trash_service.put_log(pDb, pUser, v, pForce=True)
    vNow = _read_all(pDb, pProjectId)
    for sCol, (sId, _) in vROWS.items():
        vWas = {v[sId]: v for v in pSnap[sCol] if v["BACTIVE"] == "Y"}  # yang waktu itu sudah di Trash tidak disentuh
        aNew = [i for i, v in vNow[sCol].items() if i not in vWas and v["BACTIVE"] == "Y"]
        for i in range(0, len(aNew), nBATCH):
            pDb[sCol].update_many({sId: {"$in": aNew[i:i + nBATCH]}}, {"$set": {"BACTIVE": "N", **vAt, **trash_service.stamp(pUser)}})
        aRows = [{**v, **vAt, "DFILED": dNow, "IFILES": vFiles.get((v["VKIND"], i), 0)} for i, v in vWas.items() if i not in vNow[sCol] or _bare(vNow[sCol][i]) != _bare(v)]
        _replace(pDb, sCol, sId, aRows)
        nRows += len(aNew) + len(aRows)
    for sCol in vIDS:  # sedikit isinya, dan nama yang bertukar bisa bentrok kalau diganti satu per satu
        pDb[sCol].delete_many({"IPROJID": pProjectId})
        _insert(pDb, sCol, pSnap[sCol])
    if vPlan := pSnap[sCOL_PROJECTS][0].get("OPLAN"):
        iVer = ((pDb[sCOL_PROJECTS].find_one({"IPROJID": pProjectId}, {"OPLAN": 1}) or {}).get("OPLAN") or {}).get("IVER", 0)
        pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId}, {"$set": {"OPLAN": {**vPlan, "IVER": max(iVer, vPlan["IVER"]) + 1}}})
    return nRows
