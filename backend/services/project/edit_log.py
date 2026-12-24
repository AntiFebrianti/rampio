# =========================
# RIWAYAT EDIT PER PROJECT (MYDFMESH_LOGEDITS)
# Lama penyimpanan diatur per project (MSTPROJECTS.IKEEPMON: 3, 6, 12, 24 bulan).
# Yang lebih lama dihapus permanen: seketika saat durasi dipendekkan, dan paling banyak sekali sehari saat project dibuka.
# =========================
import calendar
from datetime import datetime, timedelta

from core.database import sCOL_EDITS, sCOL_PROJECTS
from core.parallel import together
from core.sequence import next_seq
from core.timeutil import now_utc

aKEEP = (3, 6, 12, 24)
nKEEP_DEFAULT = 6


def months_ago(pNow: datetime, pMonths: int) -> datetime:
    """31 Agustus dikurangi 6 bulan = 28/29 Februari."""
    nTotal = pNow.year * 12 + pNow.month - 1 - pMonths
    nYear, nMonth = nTotal // 12, nTotal % 12 + 1
    return pNow.replace(year=nYear, month=nMonth, day=min(pNow.day, calendar.monthrange(nYear, nMonth)[1]))


def _old(pProjectId: int, pMonths: int) -> dict:
    return {"IPROJID": pProjectId, "DLOGDT": {"$lt": months_ago(now_utc(), pMonths)}}


def count_older(pDb, pProjectId: int, pMonths: int) -> int:
    return pDb[sCOL_EDITS].count_documents(_old(pProjectId, pMonths))


def purge(pDb, pProject: dict, pForce: bool = False) -> int:
    dNow = now_utc()
    vFilter = {"IPROJID": pProject["IPROJID"]}
    if not pForce:
        vFilter["$or"] = [{"DPURGED": None}, {"DPURGED": {"$lt": dNow - timedelta(days=1)}}]
    if not pDb[sCOL_PROJECTS].update_one(vFilter, {"$set": {"DPURGED": dNow}}).matched_count:
        return 0  # hari ini sudah
    return pDb[sCOL_EDITS].delete_many(_old(pProject["IPROJID"], pProject["IKEEPMON"])).deleted_count


def write_edit(pDb, pProjectId: int, pUser: dict, pItem: str, pField: str, pOld, pNew, pVia: str = "WEB") -> None:
    write_edits(pDb, pProjectId, pUser, [(pItem, pField, pOld, pNew)], pVia)


def write_edits(pDb, pProjectId: int, pUser: dict, pEdits: list[tuple], pVia: str = "WEB") -> None:
    """pEdits = [(ID data, field, nilai lama, nilai baru)]. Ditulis sekaligus supaya salin / import tetap cepat."""
    if not pEdits:
        return
    dNow = now_utc()
    iFirst = next_seq(pDb, "SE_LOGEDITS", len(pEdits))
    aDocs = [{
        "IEDITID": iFirst + n,
        "IPROJID": pProjectId,
        "DLOGDT": dNow,
        "IACTORID": pUser["IUSERID"],
        "VACTORNM": pUser["VDISPNAME"],  # nama saat itu, tetap terbaca walaupun akunnya berubah
        "VVIA": pVia,
        "VITEMID": sItem,
        "VFIELD": sField,
        "VOLDVAL": "" if vOld is None else str(vOld),
        "VNEWVAL": "" if vNew is None else str(vNew),
    } for n, (sItem, sField, vOld, vNew) in enumerate(pEdits)]
    together(lambda: pDb[sCOL_EDITS].insert_many(aDocs),
             lambda: pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId}, {"$set": {"DLASTUSED": dNow}}))


def list_edits(pDb, pProjectId: int, pItem: str | None = None, pOffset: int = 0, pLimit: int = 50) -> dict:
    """Terbaru dulu, diambil per halaman supaya riwayat panjang tidak dikirim sekaligus."""
    vFilter = {"IPROJID": pProjectId, **({"VITEMID": pItem} if pItem else {})}
    aRows = pDb[sCOL_EDITS].find(vFilter).sort([("DLOGDT", -1), ("IEDITID", -1)]).skip(pOffset).limit(pLimit)
    return {
        "Total": pDb[sCOL_EDITS].count_documents(vFilter),
        "Rows": [{
            "EditId": v["IEDITID"], "Time": v["DLOGDT"], "User": v["VACTORNM"], "Via": v["VVIA"], "Id": v["VITEMID"],
            "Field": v["VFIELD"], "OldValue": v["VOLDVAL"], "NewValue": v["VNEWVAL"],
        } for v in aRows],
    }
