# =========================
# MASTER DAFTAR NILAI PER PROJECT (MYDFMESH_MSTVALUES): PIC, Party, Source, Issue Category, Root Cause Category, Resolution
# Nilai baru yang diketik di form otomatis masuk ke sini, dengan peringatan bila mirip nilai lain.
# =========================
import re
from collections import Counter

from pymongo.errors import BulkWriteError, DuplicateKeyError

from core.database import sCOL_NODES, sCOL_PROJECTS, sCOL_VALUES
from core.errors import AppError
from core.parallel import together
from core.sequence import next_seq
from core.timeutil import now_utc
from services.master.node_service import clean_name, ensure_node, key_of
from services.plan.plan_pic import count_pics, rename_pic
from services.project import edit_log
from services.record.kinds import aLEVELS, aTABLES, Kind, split_names, vLEVEL_FIELDS

vLABELS = {"PIC": "PIC", "PARTY": "Party", "SOURCE": "Source", "CATEGORY": "Issue Category",
           "ROOTCAUSE": "Root Cause Category", "RESOLUTION": "Resolution", "CHANNEL": "Channel"}
vDEFAULTS = {
    "PARTY": ("Internal", "Client"),
    "SOURCE": ("SIT", "UAT", "Client Scenario", "Other"),
    "CATEGORY": ("Dashboard", "New User", "Error", "Formula", "Master Data / Data", "New Report", "New Requirement", "Not an issue",
                 "Cosmetic", "Procedure", "Process", "Report", "Security", "Others"),
    "ROOTCAUSE": ("Code / Logic Defect", "Data / Master Data", "Configuration", "Integration / API", "Environment", "Wrong Scenario",
                  "Wrong Input / User Error", "Requirement Gap", "Not Yet Known"),
    "CHANNEL": ("Email", "Chat", "Call", "Meeting"),
    "RESOLUTION": ("Fixed", "Scenario Corrected", "Not a Bug", "Duplicate", "Won't Fix", "Cannot Reproduce"),
}
# Dipakai aturan otomatis: Source menentukan issue mana yang boleh dilihat client, Duplicate mewajibkan Duplicate Of
vLOCKED = {"SOURCE": ("SIT", "UAT"), "RESOLUTION": ("Duplicate",)}


def is_locked(pList: str, pValue: str) -> bool:
    return pValue in vLOCKED.get(pList, ())


def near(pName: str, pOthers: list[str]) -> str:
    """Nilai lama yang mirip, misalnya 'QA-Finance' dan 'QA Finance', atau 'Budi' dan 'Budi S'."""
    def squash(p: str) -> str:
        return "".join(c for c in p.casefold() if c.isalnum())
    sNew = squash(pName)
    for sOther in pOthers:
        sOld = squash(sOther)
        if sNew == sOld or (min(len(sNew), len(sOld)) > 3 and (sNew.startswith(sOld) or sOld.startswith(sNew))):
            return sOther
    return ""


def ensure_value(pDb, pProjectId: int, pList: str, pName: str) -> tuple[dict, bool]:
    vKey = {"IPROJID": pProjectId, "VLIST": pList, "VKEY": key_of(pName)}
    vRow = pDb[sCOL_VALUES].find_one(vKey)
    if vRow:
        return vRow, False
    dNow = now_utc()
    vRow = {"IVALUEID": next_seq(pDb, "SE_MSTVALUES"), **vKey, "VVALUE": pName, "DCREATED": dNow, "DUPDATED": dNow}
    try:
        pDb[sCOL_VALUES].insert_one(vRow)
        return vRow, True
    except DuplicateKeyError:
        return pDb[sCOL_VALUES].find_one(vKey), False


def seed_defaults(pDb, pProject: dict) -> None:
    """Nilai awal, SEKALI saja per daftar (dicatat di project), jadi nilai yang sengaja dihapus tidak muncul lagi."""
    iProject, dNow = pProject["IPROJID"], now_utc()
    for sList in [s for s in vDEFAULTS if s not in (pProject.get("ASEEDED") or [])]:
        if not pDb[sCOL_PROJECTS].update_one({"IPROJID": iProject, "ASEEDED": {"$ne": sList}}, {"$addToSet": {"ASEEDED": sList}}).modified_count:
            continue  # permintaan lain sedang mengisinya
        aHave = {v["VKEY"] for v in pDb[sCOL_VALUES].find({"IPROJID": iProject, "VLIST": sList})}
        aNew = [s for s in vDEFAULTS[sList] if key_of(s) not in aHave]
        if not aNew or (aHave and sList == "PARTY"):
            continue
        iFirst = next_seq(pDb, "SE_MSTVALUES", len(aNew))
        try:
            pDb[sCOL_VALUES].insert_many([{
                "IVALUEID": iFirst + n, "IPROJID": iProject, "VLIST": sList, "VKEY": key_of(sName), "VVALUE": sName,
                "DCREATED": dNow, "DUPDATED": dNow,
            } for n, sName in enumerate(aNew)], ordered=False)
        except BulkWriteError:
            pass  # sebagian baru saja ditambahkan user lain


def _known(pDb, pProjectId: int, pValues: dict, pKind: Kind) -> tuple[dict, dict]:
    """Isi Master yang cocok dengan isian, diambil sekaligus. Yang tidak ditemukan baru ditambahkan satu per satu."""
    aNodes = [key_of(pValues[s]) for s in aLEVELS if pValues.get(s)]
    aLists = {sList for s, sList in pKind.vLists.items() if pValues.get(s)}
    aKeys = {key_of(sName[:80]) for s in pKind.vLists for sName in (*split_names(pValues.get(s) or ""), pValues.get(s) or "") if sName}
    aFound = together(
        lambda: list(pDb[sCOL_NODES].find({"IPROJID": pProjectId, "VKEY": {"$in": aNodes}})) if aNodes else [],
        lambda: list(pDb[sCOL_VALUES].find({"IPROJID": pProjectId, "VLIST": {"$in": list(aLists)}, "VKEY": {"$in": list(aKeys)}})) if aLists else [])
    return {(v["IPARENTID"], v["ILEVEL"], v["VKEY"]): v for v in aFound[0]}, {(v["VLIST"], v["VKEY"]): v for v in aFound[1]}


def learn(pDb, pProjectId: int, pValues: dict, pKind: Kind) -> list[dict]:
    """Mencocokkan isian dengan Master dan menambahkan yang baru. pValues diubah ke ejaan yang sudah ada.
    Hasil: [{Label, Value, Near}] nilai baru. Untuk client, Near selalu kosong: nilai yang mirip bisa berasal dari log yang tidak dibagikan."""
    aAdded = []
    vNodes, vValues = _known(pDb, pProjectId, pValues, pKind)
    iParent = 0
    for nLevel, sLevel in enumerate(aLEVELS):
        sName = pValues.get(sLevel) or ""
        if not sName:
            continue
        vNode, bNew = vNodes.get((iParent, nLevel, key_of(sName))), False
        if not vNode:
            vNode, bNew = ensure_node(pDb, pProjectId, iParent, nLevel, sName)
        if bNew:
            aOthers = [v["VNAME"] for v in pDb[sCOL_NODES].find(
                {"IPROJID": pProjectId, "IPARENTID": iParent, "ILEVEL": nLevel, "INODEID": {"$ne": vNode["INODEID"]}})]
            aAdded.append({"Label": sLevel, "Value": vNode["VNAME"], "Near": near(vNode["VNAME"], aOthers)})
        pValues[sLevel] = vNode["VNAME"]
        iParent = vNode["INODEID"]
    for sKey, sList in pKind.vLists.items():
        if not pValues.get(sKey):
            continue
        bMulti = pKind.vFields[sKey].sType == "MULTI"
        aNames = []
        for sName in split_names(pValues[sKey]) if bMulti else [pValues[sKey]]:
            vRow, bNew = vValues.get((sList, key_of(sName[:80]))), False
            if not vRow:
                vRow, bNew = ensure_value(pDb, pProjectId, sList, sName[:80])
            if bNew:
                aOthers = [v["VVALUE"] for v in pDb[sCOL_VALUES].find(
                    {"IPROJID": pProjectId, "VLIST": sList, "IVALUEID": {"$ne": vRow["IVALUEID"]}})]
                aAdded.append({"Label": vLABELS[sList], "Value": vRow["VVALUE"], "Near": near(vRow["VVALUE"], aOthers)})
            aNames.append(vRow["VVALUE"])
        pValues[sKey] = ", ".join(aNames)
    return [{**v, "Near": ""} for v in aAdded] if pKind.bGuest else aAdded


# =========================
# HALAMAN MASTER
# =========================
def learn_cached(pDb, pProjectId: int, pValues: dict, pKind: Kind, pCache: dict) -> None:
    """Sama dengan learn(), untuk banyak data: kombinasi yang sudah pernah dilihat tidak ditanyakan lagi ke database."""
    for aKeys in (aLEVELS, *((s,) for s in pKind.vLists)):
        tKey = (aKeys, tuple(pValues.get(s) or "" for s in aKeys))
        if tKey not in pCache:
            vPart = dict(zip(*tKey))
            learn(pDb, pProjectId, vPart, pKind)
            pCache[tKey] = vPart
        pValues.update(pCache[tKey])


def _for_guest(pNodes: list[dict], pValues: list[dict], pPaths: Counter, pUsed: Counter) -> tuple[list[dict], list[dict]]:
    """Client hanya menerima nama yang dipakai di log yang dibagikan kepadanya, ditambah nilai awal yang umum.
    Nama aplikasi, PIC, dan client lain di log yang tidak dibagikan tidak ikut dikirim."""
    vNodes = {v["INODEID"]: v for v in pNodes}

    def path(pNode: dict) -> tuple:
        aPath, v = [""] * len(aLEVELS), pNode
        while v:
            aPath[v["ILEVEL"]] = v["VNAME"]
            v = vNodes.get(v["IPARENTID"])
        return tuple(aPath[:pNode["ILEVEL"] + 1])

    aSeen = {vPath[:n] for vPath in pPaths for n in range(1, len(aLEVELS) + 1)}
    return ([v for v in pNodes if path(v) in aSeen],
            [v for v in pValues if pUsed[(v["VLIST"], v["VVALUE"])] or v["VVALUE"] in vDEFAULTS.get(v["VLIST"], ())])


def get_master(pDb, pProject: dict) -> dict:
    iProject, aLogs = pProject["IPROJID"], pProject.get("aGuestLogs")
    vPaths, vUsed = count_used(pDb, iProject, aLogs)
    aNodes = list(pDb[sCOL_NODES].find({"IPROJID": iProject}).sort("INODEID", 1))
    aValues = list(pDb[sCOL_VALUES].find({"IPROJID": iProject}).sort("VKEY", 1))
    if aLogs is not None:
        aNodes, aValues = _for_guest(aNodes, aValues, vPaths, vUsed)
    return {
        "Nodes": [{"NodeId": v["INODEID"], "ParentId": v["IPARENTID"], "Level": v["ILEVEL"], "Name": v["VNAME"]} for v in aNodes],
        "Values": [{"ValueId": v["IVALUEID"], "List": v["VLIST"], "Value": v["VVALUE"], "Used": vUsed[(v["VLIST"], v["VVALUE"])],
                    "Locked": is_locked(v["VLIST"], v["VVALUE"])} for v in aValues],
        "Used": [{**dict(zip(aLEVELS, aPath)), "Count": n} for aPath, n in vPaths.items()],
    }


def _names(pField, pRow: dict) -> list[str]:
    sValue = pRow.get(pField.sDb) or ""
    return split_names(sValue) if pField.sType == "MULTI" else [sValue] if sValue else []


def count_used(pDb, pProjectId: int, pLogs: list[str] | None = None) -> tuple[Counter, Counter]:
    """Jumlah data per jalur aplikasi dan per nilai. Satu data dihitung sekali per nilai, walaupun dipakai di dua field.
    pLogs diisi untuk client: hanya log itu yang dihitung, tanpa PIC di Timeline."""
    vPaths, vUsed = Counter(), Counter()
    vFind = {"IPROJID": pProjectId, "BACTIVE": "Y", **({} if pLogs is None else {"VKIND": {"$in": pLogs}})}
    for vTable in aTABLES:
        aNeeded = [vLEVEL_FIELDS[s].sDb for s in aLEVELS] + [vTable.vFields[s].sDb for s in vTable.vLists]
        # Dikelompokkan oleh database, jadi ribuan baris dengan isian yang sama cukup dikirim sekali
        for vGroup in pDb[vTable.sCol].aggregate([{"$match": vFind}, {"$group": {"_id": {s: f"${s}" for s in aNeeded}, "N": {"$sum": 1}}}]):
            v, n = vGroup["_id"], vGroup["N"]
            vPaths[tuple(v.get(vLEVEL_FIELDS[s].sDb) or "" for s in aLEVELS)] += n
            for vKey in {(sList, sName) for s, sList in vTable.vLists.items() for sName in _names(vTable.vFields[s], v)}:
                vUsed[vKey] += n
    if pLogs is None:
        vUsed.update({("PIC", s): n for s, n in count_pics(pDb, pProjectId).items()})
    return vPaths, vUsed


def _find(pDb, pProject: dict, pValueId: int) -> dict:
    vRow = pDb[sCOL_VALUES].find_one({"IVALUEID": pValueId, "IPROJID": pProject["IPROJID"]})
    if not vRow:
        raise AppError(404, "NODE_MISSING")
    if is_locked(vRow["VLIST"], vRow["VVALUE"]):
        raise AppError(409, "VALUE_LOCKED", s=vRow["VVALUE"])
    return vRow


def _check_name(pList: str, pName: str) -> str:
    sName = clean_name(pName)
    if pList == "PIC" and "," in sName:
        raise AppError(422, "PIC_COMMA")  # koma dipakai untuk memisahkan beberapa PIC
    return sName


def add_value(pDb, pUser: dict, pProject: dict, pList: str, pName: str) -> None:
    vRow, bNew = ensure_value(pDb, pProject["IPROJID"], pList, _check_name(pList, pName))
    if not bNew:
        raise AppError(409, "NODE_EXISTS", s=vRow["VVALUE"])
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Master", vLABELS[pList], "", vRow["VVALUE"])


def rename_value(pDb, pUser: dict, pProject: dict, pValueId: int, pName: str, pMerge: bool) -> None:
    vRow, iProject = _find(pDb, pProject, pValueId), pProject["IPROJID"]
    sName = _check_name(vRow["VLIST"], pName)
    vSame = pDb[sCOL_VALUES].find_one({"IPROJID": iProject, "VLIST": vRow["VLIST"], "VKEY": key_of(sName), "IVALUEID": {"$ne": pValueId}})
    if vSame and not pMerge:
        raise AppError(409, "NODE_EXISTS", {"CanMerge": True}, s=vSame["VVALUE"])
    dNow = now_utc()
    if vSame:
        sName = vSame["VVALUE"]
        pDb[sCOL_VALUES].delete_one({"IVALUEID": pValueId})
    else:
        pDb[sCOL_VALUES].update_one({"IVALUEID": pValueId}, {"$set": {"VVALUE": sName, "VKEY": key_of(sName), "DUPDATED": dNow}})
    for vTable in aTABLES:
        for vField in [vTable.vFields[s] for s, sList in vTable.vLists.items() if sList == vRow["VLIST"]]:
            _rename_in(pDb, iProject, vTable.sCol, vField, vRow["VVALUE"], sName)
    if vRow["VLIST"] == "PIC":
        rename_pic(pDb, iProject, vRow["VVALUE"], sName)
    edit_log.write_edit(pDb, iProject, pUser, "Master", vLABELS[vRow["VLIST"]], vRow["VVALUE"], sName)


def _rename_in(pDb, pProjectId: int, pCol: str, pField, pOld: str, pNew: str) -> None:
    vStamp = {"DUPDATED": now_utc()}
    if pField.sType != "MULTI":
        pDb[pCol].update_many({"IPROJID": pProjectId, pField.sDb: pOld}, {"$set": {pField.sDb: pNew, **vStamp}})
        return
    # Beberapa nama dalam satu field: hanya nama yang dimaksud yang diganti
    for sText in pDb[pCol].distinct(pField.sDb, {"IPROJID": pProjectId, pField.sDb: {"$regex": re.escape(pOld)}}):
        aNames = split_names(sText)
        if pOld in aNames:
            sFixed = ", ".join(split_names(", ".join(pNew if s == pOld else s for s in aNames)))
            pDb[pCol].update_many({"IPROJID": pProjectId, pField.sDb: sText}, {"$set": {pField.sDb: sFixed, **vStamp}})


def delete_value(pDb, pUser: dict, pProject: dict, pValueId: int) -> None:
    vRow = _find(pDb, pProject, pValueId)
    nUsed = count_used(pDb, pProject["IPROJID"])[1][(vRow["VLIST"], vRow["VVALUE"])]
    if nUsed:
        raise AppError(409, "NODE_USED", {"Count": nUsed}, n=nUsed)
    pDb[sCOL_VALUES].delete_one({"IVALUEID": pValueId})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Master", vLABELS[vRow["VLIST"]], vRow["VVALUE"], "")
