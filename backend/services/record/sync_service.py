# =========================
# KERJA BERSAMA: satu panggilan berkala untuk (1) memberi tahu sel yang sedang diedit user ini,
# (2) mengambil sel yang sedang diedit orang lain, dan (3) mengambil baris yang berubah sejak panggilan sebelumnya.
# =========================
from datetime import datetime, timedelta

from core.database import sCOL_EDITING
from core.timeutil import now_utc
from services.record.kinds import Kind, row_res

nEXPIRE_SECONDS = 45   # tanda "sedang mengedit" hilang sendiri bila browser ditutup
nOVERLAP_SECONDS = 5   # diambil sedikit tumpang tindih supaya simpanan yang bersamaan tidak terlewat
nMAX_CHANGES = 2000


def sync(pDb, pUser: dict, pProject: dict, pKind: Kind, pClientId: str, pSince: datetime, pRowId: int | None, pField: str) -> dict:
    iProject, dNow = pProject["IPROJID"], now_utc()
    sClient = f"{pUser['IUSERID']}:{pClientId}"  # satu per tab browser
    if pRowId and pProject["sAccess"] != "VIEW":
        pDb[sCOL_EDITING].update_one({"VCLIENTID": sClient}, {"$set": {
            "IPROJID": iProject, "VKIND": pKind.sKind, "IROWID": pRowId, "VFIELD": pField, "IUSERID": pUser["IUSERID"],
            "VUSERNM": pUser["VDISPNAME"], "DEXPIRES": dNow + timedelta(seconds=nEXPIRE_SECONDS),
        }}, upsert=True)
        pDb[sCOL_EDITING].delete_many({"IPROJID": iProject, "DEXPIRES": {"$lt": dNow}})
    aEditing = list(pDb[sCOL_EDITING].find({"IPROJID": iProject, "VKIND": pKind.sKind, "DEXPIRES": {"$gte": dNow}}))
    # Menulis hanya bila memang ada yang berubah: ini dipanggil semua tab yang terbuka, setiap 15 detik
    if not pRowId and any(v["VCLIENTID"] == sClient for v in aEditing):
        pDb[sCOL_EDITING].delete_one({"VCLIENTID": sClient})

    dFrom = pSince - timedelta(seconds=nOVERLAP_SECONDS)
    aRows = list(pDb[pKind.sCol].find({
        "IPROJID": iProject, "VKIND": pKind.sKind, "$or": [{"DUPDATED": {"$gte": dFrom}}, {"DFILED": {"$gte": dFrom}}],
    }).limit(nMAX_CHANGES + 1))
    return {
        "Now": dNow,
        "Reload": len(aRows) > nMAX_CHANGES,  # terlalu banyak perubahan: frontend memuat ulang semuanya
        "Rows": [row_res(pKind, v) for v in aRows[:nMAX_CHANGES]],
        "Editing": [{"RowId": v["IROWID"], "Field": v["VFIELD"], "User": v["VUSERNM"]}
                    for v in aEditing
                    # Tab lain milik orang yang sama bukan "orang lain". Client di satu link berbagi IUSERID, jadi namanya ikut dilihat.
                    if v["VCLIENTID"] != sClient and (v["IUSERID"], v["VUSERNM"]) != (pUser["IUSERID"], pUser["VDISPNAME"])],
    }
