# =========================
# MASTER HIERARKI PER PROJECT (MYDFMESH_MSTNODES): Application > Section > Module > Tab
# Module boleh langsung di bawah Application (tanpa Section).
# SIT, UAT, dan issue menyimpan NAMA-nya, jadi ganti nama di sini ikut mengubah data yang memakainya.
# =========================
from pymongo.errors import DuplicateKeyError

from core.database import sCOL_NODES
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc
from services.project import edit_log
from services.record.kinds import aLEVELS, aTABLES, vLEVEL_FIELDS

# level anak -> level induk yang boleh (0 Application, 1 Section, 2 Module, 3 Tab)
vPARENTS = {0: (None,), 1: (0,), 2: (0, 1), 3: (2,)}


def clean_name(pName: str) -> str:
    sName = " ".join(pName.split())
    if not 1 <= len(sName) <= 80:
        raise AppError(422, "NAME_EMPTY")
    return sName


def key_of(pName: str) -> str:
    """Huruf besar/kecil dan spasi ganda dianggap sama."""
    return " ".join(pName.split()).casefold()


def _find(pDb, pProject: dict, pNodeId: int) -> dict:
    vNode = pDb[sCOL_NODES].find_one({"INODEID": pNodeId, "IPROJID": pProject["IPROJID"]})
    if not vNode:
        raise AppError(404, "NODE_MISSING")
    return vNode


def ensure_node(pDb, pProjectId: int, pParentId: int, pLevel: int, pName: str) -> tuple[dict, bool]:
    """Mengambil node dengan nama itu, atau membuatnya. Aman bila dua user mengetik nama yang sama bersamaan."""
    vKey = {"IPROJID": pProjectId, "IPARENTID": pParentId, "ILEVEL": pLevel, "VKEY": key_of(pName)}
    vNode = pDb[sCOL_NODES].find_one(vKey)
    if vNode:
        return vNode, False
    dNow = now_utc()
    vNode = {"INODEID": next_seq(pDb, "SE_MSTNODES"), **vKey, "VNAME": pName, "DCREATED": dNow, "DUPDATED": dNow}
    try:
        pDb[sCOL_NODES].insert_one(vNode)
        return vNode, True
    except DuplicateKeyError:
        return pDb[sCOL_NODES].find_one(vKey), False


def add_node(pDb, pUser: dict, pProject: dict, pParentId: int, pLevel: int, pName: str) -> None:
    sName = clean_name(pName)
    vParent = _find(pDb, pProject, pParentId) if pParentId else None
    if pLevel not in vPARENTS or (vParent["ILEVEL"] if vParent else None) not in vPARENTS[pLevel]:
        raise AppError(422, "NODE_LEVEL")
    vNode, bNew = ensure_node(pDb, pProject["IPROJID"], pParentId, pLevel, sName)
    if not bNew:
        raise AppError(409, "NODE_EXISTS", s=vNode["VNAME"])
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Master", aLEVELS[pLevel], "", sName)


# =========================
# JALUR & DATA YANG MEMAKAINYA
# =========================
def _path(pDb, pNode: dict) -> list[str]:
    """[Application, Section, Module, Tab] sampai level node ini. Level yang dilewati = kosong."""
    aNames = [""] * (pNode["ILEVEL"] + 1)
    vNow = pNode
    while vNow:
        aNames[vNow["ILEVEL"]] = vNow["VNAME"]
        vNow = pDb[sCOL_NODES].find_one({"INODEID": vNow["IPARENTID"]}) if vNow["IPARENTID"] else None
    return aNames


def rows_under(pDb, pNode: dict) -> dict:
    """Filter data yang ada di bawah node ini."""
    return {"IPROJID": pNode["IPROJID"], "BACTIVE": "Y",
            **{vLEVEL_FIELDS[sLevel].sDb: sName for sLevel, sName in zip(aLEVELS, _path(pDb, pNode))}}


def _rename_rows(pDb, pNode: dict, pName: str) -> None:
    vFilter = rows_under(pDb, pNode)
    for vTable in aTABLES:
        pDb[vTable.sCol].update_many(
            vFilter, {"$set": {vLEVEL_FIELDS[aLEVELS[pNode["ILEVEL"]]].sDb: pName, "DUPDATED": now_utc()}})


def _merge(pDb, pSource: dict, pTarget: dict) -> None:
    """Isi pSource dipindah ke pTarget, dari yang paling bawah, lalu pSource dihapus."""
    for vChild in list(pDb[sCOL_NODES].find({"IPARENTID": pSource["INODEID"]})):
        vSame = pDb[sCOL_NODES].find_one(
            {"IPARENTID": pTarget["INODEID"], "ILEVEL": vChild["ILEVEL"], "VKEY": vChild["VKEY"]})
        if vSame:
            _merge(pDb, vChild, vSame)
    if pSource["VNAME"] != pTarget["VNAME"]:
        _rename_rows(pDb, pSource, pTarget["VNAME"])
    pDb[sCOL_NODES].update_many({"IPARENTID": pSource["INODEID"]}, {"$set": {"IPARENTID": pTarget["INODEID"]}})
    pDb[sCOL_NODES].delete_one({"INODEID": pSource["INODEID"]})


def rename_node(pDb, pUser: dict, pProject: dict, pNodeId: int, pName: str, pMerge: bool) -> None:
    vNode, sName = _find(pDb, pProject, pNodeId), clean_name(pName)
    vSame = pDb[sCOL_NODES].find_one({"IPROJID": pProject["IPROJID"], "IPARENTID": vNode["IPARENTID"], "ILEVEL": vNode["ILEVEL"],
                                      "VKEY": key_of(sName), "INODEID": {"$ne": pNodeId}})
    if vSame and not pMerge:
        raise AppError(409, "NODE_EXISTS", {"CanMerge": True}, s=vSame["VNAME"])
    if vSame:
        _merge(pDb, vNode, vSame)
        sName = vSame["VNAME"]
    else:
        _rename_rows(pDb, vNode, sName)
        pDb[sCOL_NODES].update_one({"INODEID": pNodeId}, {"$set": {"VNAME": sName, "VKEY": key_of(sName), "DUPDATED": now_utc()}})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Master", aLEVELS[vNode["ILEVEL"]], vNode["VNAME"], sName)


def delete_node(pDb, pUser: dict, pProject: dict, pNodeId: int) -> None:
    vNode = _find(pDb, pProject, pNodeId)
    vFilter = rows_under(pDb, vNode)
    nUsed = sum(pDb[vTable.sCol].count_documents(vFilter) for vTable in aTABLES)
    if nUsed:
        raise AppError(409, "NODE_USED", {"Count": nUsed}, n=nUsed)
    if pDb[sCOL_NODES].find_one({"IPARENTID": pNodeId}):
        raise AppError(409, "NODE_CHILDREN")
    pDb[sCOL_NODES].delete_one({"INODEID": pNodeId})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Master", aLEVELS[vNode["ILEVEL"]], vNode["VNAME"], "")
