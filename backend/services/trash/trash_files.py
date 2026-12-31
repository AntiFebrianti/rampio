# =========================
# MEMBUANG GAMBAR untuk selamanya: dari tempat penyimpanannya, lalu dari database.
# Gambar yang masih dipakai salinan project di database lain (laptop atau online) hanya dibuang dari database ini.
# =========================
from core import images
from core.database import get_client, sCOL_BLOBS, sCOL_FILES, sCOL_TRASH
from core.parallel import together
from core.settings import aALLOWED_DB

nSTEP = 16  # gambar per langkah


def _users(pDb, pRefs: list[str], pSkip: list[int]) -> set[str]:
    """Alamat gambar yang masih dipakai di satu database, termasuk yang sedang di Trash."""
    aLive = pDb[sCOL_FILES].find({"VCLOUDID": {"$in": pRefs}, "IFILEID": {"$nin": pSkip}}, {"VCLOUDID": 1})
    aGone = pDb[sCOL_TRASH].find({"VTYPE": "PICTURE", "OITEM.VCLOUDID": {"$in": pRefs}, "IITEMID": {"$nin": pSkip}}, {"OITEM.VCLOUDID": 1})
    return {v["VCLOUDID"] for v in aLive} | {v["OITEM"]["VCLOUDID"] for v in aGone}


def kept(pDb, pRefs: list[str], pSkip: list[int]) -> set[str]:
    vOut = _users(pDb, pRefs, pSkip)
    for sName in aALLOWED_DB:
        if sName != pDb.name:
            vOut |= _users(get_client()[sName], pRefs, [])
    return vOut


def drop(pDb, pFiles: list[dict]) -> None:
    """pFiles = baris TXNFILES. Tempat penyimpanan dulu: kalau tidak menjawab, database belum berubah dan bisa diulang."""
    aIds = [v["IFILEID"] for v in pFiles]
    aRefs = sorted({v["VCLOUDID"] for v in pFiles if v.get("VCLOUDID")})
    if aRefs:
        aGone = sorted(set(aRefs) - kept(pDb, aRefs, aIds))
        for i in range(0, len(aGone), nSTEP):
            together(*(lambda s=s: images.delete(s) for s in aGone[i:i + nSTEP]))
    for sCol in (sCOL_BLOBS, sCOL_FILES):
        pDb[sCol].delete_many({"IFILEID": {"$in": aIds}})
    pDb[sCOL_TRASH].delete_many({"VTYPE": "PICTURE", "IITEMID": {"$in": aIds}})
