# =========================
# YANG BOLEH DIUBAH CLIENT (link Edit). Harus sama dengan frontend/src/features/guest/rules.js
# - Hasil tes, retest, dan Remarks : semua data di log yang dibagikan
# - Isi laporan issue              : hanya issue buatannya sendiri, selama masih OPEN
# - Judul & langkah buatan tim, field perbaikan, CLOSED, dan hapus data : tidak bisa
# =========================
from datetime import timedelta

from core.database import sCOL_FILES, sCOL_TRASH
from core.errors import AppError
from core.guest import owns
from core.timeutil import now_utc
from services.record.kinds import aLEVELS, Kind

aRETEST_FIELDS = ("Remarks", "RetestBy", "RetestDate", "RetestNote")
aTEST_EDIT = ("Status", "Actual", "Pic", "TestDate", "Party", "RetestStatus", *aRETEST_FIELDS)
aISSUE_EDIT = ("Status", *aRETEST_FIELDS)
aREPORT = ("Title", "Description", *aLEVELS, "RaisedBy", "RaisedParty", "RaisedDate", "Source", "Channel", "Category", "Severity", "Priority",
           "Simulation", "Scenario", "Steps", "Expected", "Remarks")
aRETESTABLE = ("DONE", "PASSED", "REOPENED")  # tim sudah menyatakan selesai, jadi client boleh menilai
nMAX_DAY = 300  # data baru atau gambar per link per hari, supaya link yang bocor tidak bisa memenuhi penyimpanan


def _refuse(pKind: Kind, pKeys: list[str]) -> None:
    raise AppError(403, "GUEST_FIELD", {"Fields": pKeys}, s=", ".join(pKind.vFields[s].sLabel if s in pKind.vFields else s for s in pKeys))


def _in_report(pKind: Kind, pKey: str) -> bool:
    return pKey not in pKind.aHidden and (pKey in aREPORT or pKey.startswith("C_"))


def for_create(pKind: Kind, pUser: dict, pValues: dict) -> dict:
    if pKind.bTest:
        raise AppError(403, "GUEST_SCENARIO")
    vOut = {s: v for s, v in pValues.items() if v.strip() and not (s == "Status" and v == "OPEN")}
    if aBad := [s for s in vOut if not _in_report(pKind, s)]:
        _refuse(pKind, aBad)
    return {"RaisedBy": pUser["VDISPNAME"], **vOut}


def for_update(pKind: Kind, pUser: dict, pRow: dict, pNow: dict, pChanges: dict) -> dict:
    vNew = {s: v for s, v in pChanges.items() if v != pNow.get(s)}
    if pKind.bTest and "Status" in vNew:
        vNew.pop("RetestStatus", None)  # mengikuti Status, dihitung flow.py
    aOpen = [s for s in (aTEST_EDIT if pKind.bTest else aISSUE_EDIT) if s not in pKind.aHidden]
    bOwn = not pKind.bTest and pNow["Status"] == "OPEN" and owns(pUser, pRow)
    if aBad := [s for s in vNew if s not in aOpen and not (bOwn and _in_report(pKind, s))]:
        _refuse(pKind, aBad)
    if pKind.bTest and "Status" in vNew and (vNew["Status"] == "CLOSED" or pNow["Status"] == "CLOSED" or pNow["RetestStatus"] in aRETESTABLE):
        raise AppError(403, "GUEST_STATUS", {"Fields": ["Status"]})
    sFlow = vNew.get(pKind.sFlow)
    if sFlow is not None and (sFlow not in ("PASSED", "REOPENED") or pNow[pKind.sFlow] not in aRETESTABLE):
        raise AppError(403, "GUEST_STATUS", {"Fields": [pKind.sFlow]})
    return vNew


def check_quota(pDb, pUser: dict, pCol: str) -> None:
    if "sGuest" not in pUser:
        return
    iUser, dFrom = pUser["IUSERID"], now_utc() - timedelta(days=1)
    nMade = pDb[pCol].count_documents({"ICREATOR": iUser, "DCREATED": {"$gt": dFrom}})
    if pCol == sCOL_FILES:  # gambar yang langsung dihapus lagi tetap dihitung, karena masih memakan ruang di Trash
        nMade += pDb[sCOL_TRASH].count_documents({"VTYPE": "PICTURE", "OITEM.ICREATOR": iUser, "OITEM.DCREATED": {"$gt": dFrom}})
    if nMade >= nMAX_DAY:
        raise AppError(429, "GUEST_QUOTA", n=nMAX_DAY)
