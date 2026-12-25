# =========================
# LOG PER PROJECT (MYDFMESH_MSTLOGS): menu SIT, UAT, List Issue, Training, dan lainnya
# Log pertama dipilih saat membuat project (SIT, UAT); yang lain dibuat Admin atau user Manage. Kode dipakai di ID data, jadi tidak bisa diubah.
# =========================
import re
from collections import Counter

from pymongo.errors import DuplicateKeyError

from core.audit import write_audit
from core.database import sCOL_LINKS, sCOL_LOGS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc
from services.plan.plan_logs import locked_logs
from services.project import edit_log
from services.record.flow import final_status
from services.record.kinds import (aISSUE_TYPES, aTABLES, aTEST_TYPES, base_kind, Kind, kind_of, sRISK, vCOPY_FROM, vCUSTOM_TYPES, vDEFAULT_HIDDEN, vSOURCES)

nLOG_VERSION = 2  # versi bentuk data; yang lebih lama disesuaikan scripts/migrate_logs.py
nMAX_LOGS, nMAX_CUSTOM, nMAX_OPTIONS = 15, 20, 30
_reCODE = re.compile(r"^[A-Z][A-Z0-9]{1,4}$")


def _clean_label(pText: str, pMax: int = 40) -> str:
    sText = " ".join(pText.split())
    if not 1 <= len(sText) <= pMax:
        raise AppError(422, "LOG_NAME", n=pMax)
    return sText


def find_log(pDb, pProjectId: int, pCode: str) -> dict:
    vLog = pDb[sCOL_LOGS].find_one({"IPROJID": pProjectId, "VLOGCD": pCode})
    if not vLog:
        raise AppError(404, "LOG_MISSING")
    return vLog


# =========================
# DAFTAR LOG + RINGKASAN
# =========================
def list_logs(pDb, pProject: dict) -> list[dict]:
    iProject = pProject["IPROJID"]
    vCount: dict[str, Counter] = {}
    for vTable in aTABLES:
        # Dihitung oleh database per kelompok status, jadi ribuan baris tidak perlu dikirim ke sini
        for v in pDb[vTable.sCol].aggregate([
            {"$match": {"IPROJID": iProject, "BACTIVE": "Y"}},
            {"$group": {"_id": {"VKIND": "$VKIND", "VSTATUS": "$VSTATUS", "VRETSTAT": "$VRETSTAT"}, "N": {"$sum": 1}}},
        ]):
            vCount.setdefault(v["_id"]["VKIND"], Counter())[final_status(v["_id"], vTable is aTABLES[0])] += v["N"]
    aLocked = locked_logs(pDb, pProject, pCounts=vCount)
    return [{**log_res(v, vCount.get(v["VLOGCD"], Counter())), "Locked": v["VLOGCD"] in aLocked} for v in pDb[sCOL_LOGS].find({"IPROJID": iProject}).sort("ILOGID", 1)]


def log_res(pLog: dict, pCount: Counter) -> dict:
    vKind = kind_of(pLog)
    return {
        "Code": pLog["VLOGCD"],
        "Name": pLog["VLOGNM"],
        "Type": pLog["VTYPE"],
        "PhaseId": pLog.get("IPHASEID") or 0,
        "IsTest": vKind.bTest,
        "Total": sum(pCount.values()),
        "Counts": dict(pCount),  # menurut hasil akhir
        "Labels": pLog.get("OLABELS") or {},
        "Hidden": pLog.get("AHIDDEN") or [],
        "Custom": pLog.get("ACUSTOM") or [],
        "Required": list(vKind.aRequired),
        "CopyFrom": list(vCOPY_FROM.get(pLog["VTYPE"], ())),
        "Sources": list(vSOURCES.get(pLog["VTYPE"], ())),
        "Choices": {s: list(v) for s, v in vKind.vChoices.items()},
    }


# =========================
# BUAT, GANTI NAMA, HAPUS
# =========================
def add_log(pDb, pProjectId: int, pName: str, pCode: str, pType: str, **pExtra) -> dict:
    dNow = now_utc()
    vLog = {"ILOGID": next_seq(pDb, "SE_MSTLOGS"), "IPROJID": pProjectId, "VLOGCD": pCode, "VLOGNM": pName, "VTYPE": pType,
            "OLABELS": {}, "AHIDDEN": list(vDEFAULT_HIDDEN.get(pType, ())), "ACUSTOM": [], "ICUSTOM": 0,
            "DCREATED": dNow, "DUPDATED": dNow, **pExtra}
    pDb[sCOL_LOGS].insert_one(vLog)
    return vLog


def create_log(pDb, pUser: dict, pProject: dict, pName: str, pCode: str, pType: str) -> None:
    iProject, sName, sCode = pProject["IPROJID"], _clean_label(pName), pCode.strip().upper()
    if pType not in (*aTEST_TYPES, *aISSUE_TYPES):
        raise AppError(422, "INVALID_REQUEST")
    if not _reCODE.match(sCode):
        raise AppError(422, "LOG_CODE")
    aLogs = list(pDb[sCOL_LOGS].find({"IPROJID": iProject}))
    if len(aLogs) >= nMAX_LOGS:
        raise AppError(422, "LOG_FULL", n=nMAX_LOGS)
    if any(v["VLOGNM"].casefold() == sName.casefold() for v in aLogs):
        raise AppError(409, "NODE_EXISTS", s=sName)
    try:
        add_log(pDb, iProject, sName, sCode, pType)
    except DuplicateKeyError as vError:
        raise AppError(409, "NODE_EXISTS", s=sCode) from vError
    edit_log.write_edit(pDb, iProject, pUser, sCode, "Log", "", sName)


def ensure_risk(pDb, pUser: dict, pProject: dict) -> None:
    """Risk & Issue dibuat saat menunya pertama kali dibuka. Satu per project."""
    iProject = pProject["IPROJID"]
    aLogs = list(pDb[sCOL_LOGS].find({"IPROJID": iProject}))
    if any(v["VTYPE"] == sRISK for v in aLogs):
        return
    aUsed = {v["VLOGCD"] for v in aLogs}
    sCode = next(s for s in ("RSK", *(f"RSK{n}" for n in range(1, 20))) if s not in aUsed)
    try:
        add_log(pDb, iProject, "Risk & Issue", sCode, sRISK)
    except DuplicateKeyError:  # dua orang membukanya bersamaan
        return
    edit_log.write_edit(pDb, iProject, pUser, sCode, "Log", "", "Risk & Issue")


def rename_log(pDb, pUser: dict, pProject: dict, pLog: dict, pName: str) -> None:
    sName = _clean_label(pName)
    if pDb[sCOL_LOGS].find_one({"IPROJID": pProject["IPROJID"], "VLOGNM": sName, "ILOGID": {"$ne": pLog["ILOGID"]}}):
        raise AppError(409, "NODE_EXISTS", s=sName)
    if sName != pLog["VLOGNM"]:
        pDb[sCOL_LOGS].update_one({"ILOGID": pLog["ILOGID"]}, {"$set": {"VLOGNM": sName, "DUPDATED": now_utc()}})
        edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pLog["VLOGCD"], "Log", pLog["VLOGNM"], sName)


def delete_log(pDb, pUser: dict, pProject: dict, pLog: dict) -> None:
    """Hanya log yang kosong. Log yang pernah berisi tidak bisa dihapus tanpa mengosongkannya dulu."""
    iProject, sCode = pProject["IPROJID"], pLog["VLOGCD"]
    nRows = pDb[kind_of(pLog).sCol].count_documents({"IPROJID": iProject, "VKIND": sCode, "BACTIVE": "Y"})
    if nRows:
        raise AppError(409, "LOG_USED", n=nRows)
    pDb[sCOL_LOGS].delete_one({"ILOGID": pLog["ILOGID"]})
    pDb[sCOL_LINKS].update_many({"IPROJID": iProject}, {"$pull": {"ALOGS": sCode}})  # log baru berkode sama tidak ikut terbagi ke client
    edit_log.write_edit(pDb, iProject, pUser, sCode, "Log", pLog["VLOGNM"], "")
    write_audit(pDb, pUser["IUSERID"], "LOG_DELETED", "PROJECT", iProject, {"Log": sCode})


# =========================
# ATUR FIELD: ganti nama, sembunyikan, tambah / hapus field sendiri
# =========================
def set_fields(pDb, pUser: dict, pProject: dict, pLog: dict, pLabels: dict[str, str], pHidden: list[str], pCustom: list[dict]) -> None:
    """Mengganti seluruh pengaturan field sebuah log. Data di field yang disembunyikan tetap tersimpan."""
    vBase = base_kind(pLog["VLOGCD"], pLog["VTYPE"])
    vLabels = {}
    for sKey, sText in pLabels.items():
        if sKey not in vBase.vFields:
            raise AppError(422, "INVALID_REQUEST")
        if (sLabel := _clean_label(sText)) != vBase.vFields[sKey].sLabel:
            vLabels[sKey] = sLabel
    aLocked = [s for s in pHidden if s in vBase.aRequired or s == vBase.sFlow or s not in vBase.vFields]
    if aLocked:
        raise AppError(422, "FIELD_LOCKED")
    if len(pCustom) > nMAX_CUSTOM:
        raise AppError(422, "FIELD_FULL", n=nMAX_CUSTOM)

    vOld = {v["Key"]: v for v in pLog.get("ACUSTOM") or []}
    iNext, aCustom = pLog.get("ICUSTOM") or 0, []
    for v in pCustom:
        vHave = vOld.get(v["Key"]) if v["Key"] else None
        sType = vHave["Type"] if vHave else v["Type"]  # jenis field lama tidak bisa diubah
        if sType not in vCUSTOM_TYPES or (v["Key"] and not vHave):
            raise AppError(422, "INVALID_REQUEST")
        if vHave:
            sKey = vHave["Key"]
        else:
            iNext += 1
            sKey = f"C_{iNext}"  # nomor tidak dipakai ulang, supaya isi field lama tidak muncul di field baru
        aOptions = list(dict.fromkeys(" ".join(s.split()) for s in v["Options"] if s.strip())) if sType == "CHOICE" else []
        if sType == "CHOICE" and (not aOptions or len(aOptions) > nMAX_OPTIONS or max(map(len, aOptions)) > 80):
            raise AppError(422, "FIELD_OPTIONS", n=nMAX_OPTIONS)
        aCustom.append({"Key": sKey, "Label": _clean_label(v["Label"]), "Type": sType, "Options": aOptions, "Hidden": bool(v["Hidden"])})

    aNames = [(vLabels.get(s) or f.sLabel).casefold() for s, f in vBase.vFields.items()] + [v["Label"].casefold() for v in aCustom]
    aTwice = [s for s, n in Counter(aNames).items() if n > 1]
    if aTwice:
        raise AppError(409, "NODE_EXISTS", s=aTwice[0])
    _check_removed(pDb, pProject, pLog, vBase, [v for s, v in vOld.items() if s not in {c["Key"] for c in aCustom}])

    pDb[sCOL_LOGS].update_one({"ILOGID": pLog["ILOGID"]}, {"$set": {
        "OLABELS": vLabels, "AHIDDEN": sorted(set(pHidden)), "ACUSTOM": aCustom, "ICUSTOM": iNext, "DUPDATED": now_utc()}})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pLog["VLOGCD"], "Field settings", "", _summary(vBase, vLabels, pHidden, aCustom))


def _check_removed(pDb, pProject: dict, pLog: dict, pBase: Kind, pRemoved: list[dict]) -> None:
    for v in pRemoved:
        nUsed = pDb[pBase.sCol].count_documents({"IPROJID": pProject["IPROJID"], "VKIND": pLog["VLOGCD"], "BACTIVE": "Y",
                                                 f"VCUS_{v['Key']}": {"$nin": ["", None]}})
        if nUsed:
            raise AppError(409, "FIELD_USED", s=v["Label"], n=nUsed)


def _summary(pBase: Kind, pLabels: dict, pHidden: list[str], pCustom: list[dict]) -> str:
    aText = [f"{pBase.vFields[s].sLabel} = {sLabel}" for s, sLabel in pLabels.items()]
    if pHidden:
        aText.append("Hidden: " + ", ".join(pBase.vFields[s].sLabel for s in pHidden))
    if pCustom:
        aText.append("Custom: " + ", ".join(v["Label"] for v in pCustom))
    return "\n".join(aText) or "Default"
