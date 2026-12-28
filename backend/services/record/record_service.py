# =========================
# MESIN DATA SEMUA LOG: daftar, tambah, ubah, hapus, salin antar log
# Aturan field ada di kinds.py, alur retest di flow.py, hubungan antar ID di link_service.py.
# =========================
import re
from datetime import date
from decimal import Decimal

from core.errors import AppError
from core.parallel import together
from core.sequence import next_seq
from core.timeutil import now_utc, today
from services.auth.pic_service import pic_name
from services.guest import guest_rules
from services.master.value_service import learn
from services.notify import notify_service
from services.plan.plan_logs import check_open
from services.project import edit_log
from services.record import date_rules, link_service
from services.record.flow import apply_flow
from services.record.kinds import aLEVELS, aRESULT, Kind, record_code, row_res, split_names, values_of, vCOPY_FROM

nPAGE = 1000      # baris per pengambilan; frontend mengambil terus sampai habis
nMAX_COPY = 1000
_reURL = re.compile(r"^https?://\S+$", re.IGNORECASE)  # hanya http(s), supaya link tidak bisa menjalankan script


# =========================
# PEMERIKSAAN ISIAN
# =========================
def plain_number(pNumber: Decimal) -> str:
    """1000.50 -> 1000.5, dan 1234567 tetap 1234567 (bukan 1.23457e+06)."""
    sNumber = f"{pNumber:f}"
    return sNumber.rstrip("0").rstrip(".") if "." in sNumber else sNumber.lstrip("0") or "0"


def clean_one(pType: str, pValue: str) -> str | None:
    """Merapikan satu nilai. None = bentuknya salah."""
    if pType == "TEXT":
        return pValue.replace("\r\n", "\n").strip()
    sValue = " ".join(pValue.split())
    if not sValue:
        return ""
    if pType == "MULTI":
        return ", ".join(split_names(sValue))
    if pType == "DATE":
        try:
            dValue = date.fromisoformat(sValue)
        except ValueError:
            return None
        return dValue.isoformat() if 1900 <= dValue.year <= 2100 else None  # tahun yang belum selesai diketik menjadi 0002
    if pType == "NUMBER":
        # Hasil rumus Excel bisa 0,3333333333: dibulatkan ke 4 angka di belakang koma
        return plain_number(round(Decimal(sValue.replace(",", ".")), 4)) if re.fullmatch(r"\d{1,9}([.,]\d{1,12})?", sValue) else None
    if pType == "URL":
        return sValue if _reURL.match(sValue) else None
    return sValue


def _clean(pKind: Kind, pValues: dict) -> dict:
    """Field yang tidak dikenal ditolak, bukan diabaikan, supaya data tidak hilang diam-diam."""
    vOut = {}
    for sKey, vValue in pValues.items():
        vField = pKind.vFields.get(sKey)
        if not vField:
            raise AppError(422, "INVALID_REQUEST")
        sValue = clean_one(vField.sType, vValue)
        if sValue is None:
            raise AppError(422, f"{vField.sType}_INVALID", {"Fields": [sKey]}, s=vField.sLabel)
        if len(sValue) > vField.nMax:
            raise AppError(422, "REC_LONG", {"Fields": [sKey]}, s=vField.sLabel, n=vField.nMax)
        if sValue and sKey in pKind.vChoices and sValue not in pKind.vChoices[sKey]:
            raise AppError(422, "REC_CHOICE", {"Fields": [sKey]}, s=vField.sLabel)
        vOut[sKey] = sValue
    return vOut


def _require(pKind: Kind, pAll: dict, pNow: dict, pNew: dict) -> None:
    """Wajib biasa selalu dicek. Wajib bersyarat hanya dicek saat syaratnya baru terpenuhi atau isinya baru dikosongkan,
    supaya data lama yang belum lengkap tetap bisa diedit."""
    aEmpty = [s for s in pKind.aRequired if not pAll.get(s)]
    if pAll.get("Tab") and not pAll.get("Module") and "Module" not in aEmpty:
        aEmpty.append("Module")
    for sKey, fnNeed in pKind.vNeeds.items():
        if not pAll.get(sKey) and fnNeed(pAll) and (sKey in pNew or not pNow or not fnNeed(pNow)):
            aEmpty.append(sKey)
    if aEmpty:
        raise AppError(422, "REC_REQUIRED", {"Fields": aEmpty}, s=", ".join(pKind.vFields[s].sLabel for s in aEmpty))


def _dates(pKind: Kind, pNow: dict, pAll: dict, pRounds: list[dict] = ()) -> None:
    if aBad := date_rules.problems(pKind, pNow, pAll, pRounds):
        raise AppError(422, "DATE_WRONG", {"Fields": sorted({s for a, _ in aBad for s in a})}, s=". ".join(dict.fromkeys(sText for _, sText in aBad)))


def find_row(pDb, pProject: dict, pKind: Kind, pRowId: int) -> dict:
    vRow = pDb[pKind.sCol].find_one({pKind.sIdDb: pRowId, "IPROJID": pProject["IPROJID"], "VKIND": pKind.sKind, "BACTIVE": "Y"})
    if not vRow:
        raise AppError(404, "REC_MISSING")
    return vRow


# =========================
# DAFTAR
# =========================
def list_rows(pDb, pProject: dict, pKind: Kind, pAfter: int) -> dict:
    dNow = now_utc()  # diambil SEBELUM membaca, jadi sinkronisasi berikutnya tidak melewatkan perubahan
    aRows = list(pDb[pKind.sCol].find(
        {"IPROJID": pProject["IPROJID"], "VKIND": pKind.sKind, pKind.sIdDb: {"$gt": pAfter}}).sort(pKind.sIdDb, 1).limit(nPAGE))
    return {
        "Rows": [row_res(pKind, v) for v in aRows if v["BACTIVE"] == "Y"],
        "Next": aRows[-1][pKind.sIdDb] if len(aRows) == nPAGE else None,
        "Now": dNow,
    }


# =========================
# TAMBAH & UBAH
# =========================
def build_docs(pDb, pUser: dict, pProject: dict, pKind: Kind, pRows: list[tuple[dict, dict]]) -> list[dict]:
    """pRows = [(isian, field tambahan)]. Nomor diambil sekaligus dan tidak pernah dipakai ulang."""
    iProject, dNow = pProject["IPROJID"], now_utc()
    iFirst, nFirst = together(lambda: next_seq(pDb, pKind.sSeq, len(pRows)),
                              lambda: next_seq(pDb, f"SE_{pKind.sKind}_{iProject}", len(pRows)))
    return [{
        pKind.sIdDb: iFirst + n,
        "IPROJID": iProject,
        "VKIND": pKind.sKind,
        "INUMBER": nFirst + n,
        pKind.sCodeDb: record_code(pProject["VPROJCD"], pKind.sKind, nFirst + n),
        "VSRCCD": "",
        **{vField.sDb: vValues.get(sKey, "") for sKey, vField in pKind.vFields.items()},
        "AROUNDS": [], "VENDDT": "",
        "ICREATOR": pUser["IUSERID"], "VCREATOR": pUser["VDISPNAME"],
        "BACTIVE": "Y", "DCREATED": dNow, "DUPDATED": dNow, **vExtra,
    } for n, (vValues, vExtra) in enumerate(pRows)]


def insert(pDb, pUser: dict, pProject: dict, pKind: Kind, pRows: list[tuple[dict, dict]], pVia: str = "WEB") -> list[dict]:
    check_open(pDb, pProject, pKind.sKind)
    aDocs = build_docs(pDb, pUser, pProject, pKind, pRows)
    pDb[pKind.sCol].insert_many(aDocs)
    edit_log.write_edits(pDb, pProject["IPROJID"], pUser, [(v[pKind.sCodeDb], "Created", "", v["VTITLE"]) for v in aDocs], pVia)
    notify_service.rows_added(pDb, pUser, pProject, pKind, aDocs)
    return aDocs


def create(pDb, pUser: dict, pProject: dict, pKind: Kind, pValues: dict) -> dict:
    check_open(pDb, pProject, pKind.sKind)  # sebelum nilai barunya masuk Master
    if pKind.bGuest:
        guest_rules.check_quota(pDb, pUser, pKind.sCol)
        pValues = guest_rules.for_create(pKind, pUser, pValues)
    vValues = {**dict.fromkeys(pKind.vFields, ""), "Status": "OPEN", **_clean(pKind, pValues)}
    if not pKind.bTest:
        vValues["RaisedDate"] = vValues["RaisedDate"] or today()
    _require(pKind, vValues, {}, vValues)
    link_service.check_links(pDb, pProject, pKind, vValues)
    vExtra, _ = apply_flow(pKind, dict.fromkeys(pKind.vFields, ""), vValues, pic_name(pDb, pUser))
    _dates(pKind, {}, vValues)
    aAdded = learn(pDb, pProject["IPROJID"], vValues, pKind)
    vRow = insert(pDb, pUser, pProject, pKind, [(vValues, vExtra)])[0]
    return {"Row": row_res(pKind, vRow), "Added": aAdded}


def update(pDb, pUser: dict, pProject: dict, pKind: Kind, pRowId: int, pChanges: dict, pBase: dict) -> dict:
    """Hanya field yang dikirim yang berubah. pBase = nilai yang dilihat user sebelum mengedit:
    bila sudah berbeda dengan database, berarti diubah orang lain dan ditolak (409), bukan ditimpa."""
    vFields = pKind.vFields
    vRow = find_row(pDb, pProject, pKind, pRowId)
    vNow = values_of(pKind, vRow)
    if pKind.bGuest:
        pChanges = guest_rules.for_update(pKind, pUser, vRow, vNow, pChanges)
    vNew = {s: v for s, v in _clean(pKind, pChanges).items() if v != vNow[s]}
    aConflict = [s for s in vNew if vNow[s] != pBase.get(s, "")]
    if aConflict:
        raise _conflict(pKind, vRow, aConflict)
    link_service.check_links(pDb, pProject, pKind, vNew, vRow.get(pKind.sCodeDb))
    vAll = {**vNow, **vNew}
    _require(pKind, vAll, vNow, vNew)
    vExtra, vRound = apply_flow(pKind, vNow, vAll, pic_name(pDb, pUser))
    _dates(pKind, vNow, vAll, [*(vRow.get("AROUNDS") or []), *([vRound] if vRound else [])])
    aChanged = [s for s in vFields if vAll[s] != vNow[s]]
    aAdded = learn(pDb, pProject["IPROJID"], vAll, pKind) if any(s in aChanged for s in (*aLEVELS, *pKind.vLists)) else []
    return {"Row": store(pDb, pUser, pProject, pKind, vRow, vNow, vAll, vExtra, vRound), "Added": aAdded}


def store(pDb, pUser: dict, pProject: dict, pKind: Kind, pRow: dict, pNow: dict, pAll: dict, pExtra: dict, pRound: dict | None, pVia: str = "WEB") -> dict:
    """Menyimpan perubahan yang sudah diperiksa. Dipakai form, tabel, dan import."""
    vFields, vRow, iRow = pKind.vFields, pRow, pRow[pKind.sIdDb]
    vNew = {s: pAll[s] for s in vFields if pAll[s] != pNow[s]}
    if not vNew:
        return row_res(pKind, vRow)
    vSet = {**{vFields[s].sDb: v for s, v in vNew.items()}, **pExtra, "DUPDATED": now_utc()}
    vUpdate = {"$set": vSet, **({"$push": {"AROUNDS": pRound}} if pRound else {})}
    # Dicek sekali lagi oleh database, untuk dua simpanan yang datang di saat bersamaan
    vSeen = {vFields[s].sDb: vRow.get(vFields[s].sDb) for s in vNew}
    if not pDb[pKind.sCol].update_one({pKind.sIdDb: iRow, "BACTIVE": "Y", **vSeen}, vUpdate).matched_count:
        raise _conflict(pKind, find_row(pDb, pProject, pKind, iRow), list(vNew))
    edit_log.write_edits(pDb, pProject["IPROJID"], pUser, [(vRow[pKind.sCodeDb], vFields[s].sLabel, pNow[s], v) for s, v in vNew.items()], pVia)
    notify_service.row_changed(pDb, pUser, pProject, pKind, vRow, pNow, pAll)
    aRounds = [*(vRow.get("AROUNDS") or []), *([pRound] if pRound else [])]
    return row_res(pKind, {**vRow, **vSet, "AROUNDS": aRounds})


def _conflict(pKind: Kind, pRow: dict, pFields: list[str]) -> AppError:
    return AppError(409, "REC_CONFLICT", {"Fields": pFields, "Row": row_res(pKind, pRow)},
                    s=", ".join(pKind.vFields[s].sLabel for s in pFields))


# =========================
# HAPUS & SALIN
# =========================
def delete(pDb, pUser: dict, pProject: dict, pKind: Kind, pRowId: int) -> None:
    """Baris disembunyikan, bukan dibuang, dan ID-nya tidak dipakai ulang."""
    vRow = find_row(pDb, pProject, pKind, pRowId)
    if pProject["sAccess"] != "MANAGE" and vRow["ICREATOR"] != pUser["IUSERID"]:
        raise AppError(403, "REC_DELETE")
    if not pKind.bTest:
        link_service.check_unlinked(pDb, pProject, vRow["VISSUECD"])
    pDb[pKind.sCol].update_one({pKind.sIdDb: pRowId}, {"$set": {"BACTIVE": "N", "DUPDATED": now_utc()}})
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, vRow[pKind.sCodeDb], "Deleted", vRow["VTITLE"], "")


def copy_rows(pDb, pUser: dict, pProject: dict, pSource: Kind, pTarget: Kind, pRowIds: list[int]) -> list[dict]:
    """Menyalin skenario dari tahap sebelumnya (UT -> SIT, SIT -> UAT). Hasil tesnya tidak ikut, yang sudah pernah disalin dilewati."""
    if pSource.sType not in vCOPY_FROM.get(pTarget.sType, ()):
        raise AppError(422, "INVALID_REQUEST")
    iProject = pProject["IPROJID"]
    aSource = list(pDb[pSource.sCol].find(
        {"IPROJID": iProject, "VKIND": pSource.sKind, "BACTIVE": "Y", pSource.sIdDb: {"$in": pRowIds}}).sort("INUMBER", 1))
    aHave = {v["VSRCCD"] for v in pDb[pTarget.sCol].find(
        {"IPROJID": iProject, "VKIND": pTarget.sKind, "BACTIVE": "Y", "VSRCCD": {"$in": [v["VSCENCD"] for v in aSource]}})}
    aRows = []
    for v in aSource:
        if v["VSCENCD"] not in aHave:
            # Field buatan sendiri tidak ikut, karena artinya bisa berbeda di log tujuan
            vValues = {s: x for s, x in values_of(pSource, v).items() if s in pTarget.vFields and not s.startswith("C_")}
            aRows.append(({**vValues, **dict.fromkeys((s for s in aRESULT if s in pTarget.vFields), ""), "Status": "OPEN"}, {"VSRCCD": v["VSCENCD"]}))
    if not aRows:
        raise AppError(422, "COPY_EMPTY")
    return [row_res(pTarget, v) for v in insert(pDb, pUser, pProject, pTarget, aRows, "COPY")]
