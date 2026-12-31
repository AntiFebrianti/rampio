# =========================
# GAMBAR BUKTI. Keterangannya di TXNFILES. Gambar kecilnya selalu di TXNBLOBS supaya daftar cepat tampil.
# Gambar aslinya di tempat yang diatur core/images.py (VCLOUDID terisi), atau di TXNBLOBS.
# Di mana pun tempatnya, gambar selalu dibuka lewat website, jadi aksesnya diperiksa.
# =========================
from bson import Binary

from core import images
from core.audit import write_audit
from core.database import sCOL_BLOBS, sCOL_FILES, sCOL_ISSUES, sCOL_LOGS, sCOL_PROJECTS, sCOL_SCENARIOS
from core.errors import AppError
from core.guest import owns
from core.parallel import together
from core.sequence import next_seq
from core.settings import get_settings
from core.timeutil import now_utc
from services.file.image_type import image_type
from services.guest.guest_rules import check_quota
from services.log.log_service import find_log
from services.project import edit_log
from services.record.kinds import Kind, kind_of
from services.record.record_service import find_row

aGROUPS = ("PROBLEM", "FIX")  # bukti masalah, bukti perbaikan & retest
nMAX_BYTES = 3 * 1024 * 1024  # browser sudah mengecilkannya; batas Vercel 4,5 MB per permintaan
nMAX_THUMB = 200 * 1024
nMAX_PER_ROW = 20
vLABELS = {"PROBLEM": "Evidence", "FIX": "Fix Evidence"}


def _res(v: dict) -> dict:
    return {"FileId": v["IFILEID"], "Group": v["VGROUP"], "Round": v["IROUND"], "Name": v["VNAME"], "Size": v["ISIZE"],
            "CreatedBy": v["VCREATOR"], "CreatedById": v["ICREATOR"], "CreatedAt": v["DCREATED"]}


def _where(pProject: dict, pKind: Kind, pRowId: int) -> dict:
    return {"IPROJID": pProject["IPROJID"], "VKIND": pKind.sKind, "IROWID": pRowId}


def list_files(pDb, pProject: dict, pKind: Kind, pRowId: int) -> list[dict]:
    find_row(pDb, pProject, pKind, pRowId)
    return [_res(v) for v in pDb[sCOL_FILES].find(_where(pProject, pKind, pRowId)).sort("IFILEID", 1)]


def usage(pDb, pProject: dict) -> dict:
    """Pemakaian ruang di database. Batasnya untuk semua project, karena database-nya satu."""
    vSum = {v["_id"]: v["N"] for v in pDb[sCOL_FILES].aggregate([{"$group": {"_id": "$IPROJID", "N": {"$sum": "$IDBSIZE"}}}])}
    return {"Project": vSum.get(pProject["IPROJID"], 0), "Total": sum(vSum.values()), "Max": get_settings().FILES_MAX_MB * 1024 * 1024,
            "Cloud": images.is_on()}


def _count(pDb, pProject: dict, pKind: Kind, pRowId: int) -> None:
    """Jumlah gambar disimpan di barisnya. DFILED membuat perubahan ini terkirim ke layar user lain,
    tanpa mengubah DUPDATED, supaya menambah gambar tidak dianggap bentrok saat import Excel."""
    pDb[pKind.sCol].update_one({pKind.sIdDb: pRowId}, {"$set": {
        "IFILES": pDb[sCOL_FILES].count_documents(_where(pProject, pKind, pRowId)), "DFILED": now_utc()}})


def _log_name(pDb, pProjectId: int, pLogCode: str) -> str:
    return pDb[sCOL_LOGS].find_one({"IPROJID": pProjectId, "VLOGCD": pLogCode})["VLOGNM"]


def _to_cloud(pProject: dict, pLog: str, pCode: str, pGroup: str, pFileId: int, pImage: bytes) -> str:
    """Nama gambar diawali ID data, jadi mudah dicari."""
    return images.upload(f"{pCode} {vLABELS[pGroup]} {pFileId}", images.folders(pProject, pLog), pImage, image_type(pImage) or "image/webp")


def move_to_cloud(pDb) -> tuple[int, int]:
    """Memindahkan gambar yang masih di database. Isi di database baru dihapus setelah salinannya ada di tempat baru."""
    nMoved = nFailed = 0
    for v in list(pDb[sCOL_FILES].find({"VCLOUDID": {"$in": [None, ""]}})):
        vBlob = pDb[sCOL_BLOBS].find_one({"IFILEID": v["IFILEID"]}) or {}
        sCode = _codes(pDb, [v]).get((v["VKIND"], v["IROWID"]))
        if not sCode or "BDATA" not in vBlob:
            nFailed += 1
            continue
        try:
            vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": v["IPROJID"]})
            sRef = _to_cloud(vProject, _log_name(pDb, v["IPROJID"], v["VKIND"]), sCode, v["VGROUP"], v["IFILEID"], bytes(vBlob["BDATA"]))
        except AppError:
            nFailed += 1
            continue
        pDb[sCOL_FILES].update_one({"IFILEID": v["IFILEID"]}, {"$set": {"VCLOUDID": sRef, "IDBSIZE": len(vBlob["BTHUMB"])}})
        pDb[sCOL_BLOBS].update_one({"IFILEID": v["IFILEID"]}, {"$unset": {"BDATA": ""}})
        nMoved += 1
    return nMoved, nFailed


# =========================
# CADANGAN ZIP: server hanya memberi daftar, ZIP-nya disusun di browser supaya tidak melewati batas ukuran server
# =========================
def _codes(pDb, pFiles: list[dict]) -> dict[tuple[str, int], str]:
    """{(kode log, ID baris): ID yang terlihat user}. Baris yang sudah dihapus ikut, supaya gambarnya tetap tercadangkan."""
    if not pFiles:
        return {}
    vFind = {"IPROJID": pFiles[0]["IPROJID"], "VKIND": {"$in": list({v["VKIND"] for v in pFiles})}}
    aIds, vOut = list({v["IROWID"] for v in pFiles}), {}
    for sCol, sId, sCode in ((sCOL_SCENARIOS, "ISCENID", "VSCENCD"), (sCOL_ISSUES, "IISSUEID", "VISSUECD")):
        for v in pDb[sCol].find({**vFind, sId: {"$in": aIds}}, {sId: 1, sCode: 1, "VKIND": 1}):
            vOut[(v["VKIND"], v[sId])] = v[sCode]
    return vOut


def backup_list(pDb, pProject: dict) -> dict:
    aFiles = list(pDb[sCOL_FILES].find({"IPROJID": pProject["IPROJID"]}).sort("IFILEID", 1))
    vCodes = _codes(pDb, aFiles)
    vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": pProject["IPROJID"]})
    return {
        "LastId": vProject.get("IZIPLAST") or 0, "LastAt": vProject.get("DZIPPED"),
        "Files": [{"FileId": v["IFILEID"], "Log": v["VKIND"], "Size": v["ISIZE"], "CreatedAt": v["DCREATED"],
                   "Name": f"{vCodes.get((v['VKIND'], v['IROWID']), v['VKIND'])} {vLABELS[v['VGROUP']]} {v['IFILEID']}"} for v in aFiles]}


def backup_done(pDb, pUser: dict, pProject: dict, pLastId: int) -> dict:
    """Dicatat setelah ZIP selesai diunduh. Angkanya tidak pernah mundur."""
    iLast = max(pLastId, pProject.get("IZIPLAST") or 0)
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProject["IPROJID"]}, {"$set": {"DZIPPED": now_utc(), "IZIPLAST": iLast}})
    write_audit(pDb, pUser["IUSERID"], "PICTURES_ZIPPED", "PROJECT", pProject["IPROJID"], {"LastId": iLast})
    return backup_list(pDb, pProject)


def purge(pDb, pUser: dict, pProject: dict, pIds: list[int]) -> dict:
    """Menghapus banyak gambar sekaligus, per kelompok kecil dari browser supaya tidak melewati batas waktu server.
    Hanya nomor yang dikirim yang dihapus, jadi gambar yang baru ditambahkan orang lain tetap aman."""
    aFiles = list(pDb[sCOL_FILES].find({"IPROJID": pProject["IPROJID"], "IFILEID": {"$in": pIds}}))
    vCodes = _codes(pDb, aFiles)
    vKinds = {s: kind_of(find_log(pDb, pProject["IPROJID"], s)) for s in {v["VKIND"] for v in aFiles}}
    for v in aFiles:
        if v.get("VCLOUDID"):
            images.delete(v["VCLOUDID"])
        pDb[sCOL_FILES].delete_one({"IFILEID": v["IFILEID"]})
        pDb[sCOL_BLOBS].delete_one({"IFILEID": v["IFILEID"]})
        _count(pDb, pProject, vKinds[v["VKIND"]], v["IROWID"])
        edit_log.write_edit(pDb, pProject["IPROJID"], pUser, vCodes.get((v["VKIND"], v["IROWID"]), v["VKIND"]), vLABELS[v["VGROUP"]], v["VNAME"], "")
    return backup_list(pDb, pProject)


def add_file(pDb, pUser: dict, pProject: dict, pKind: Kind, pRowId: int, pGroup: str, pName: str, pBody: bytes) -> list[dict]:
    """pBody = [4 byte panjang gambar kecil][gambar kecil][gambar]. Dikirim sekaligus supaya tidak ada yang tersimpan setengah."""
    vRow = find_row(pDb, pProject, pKind, pRowId)
    nThumb = int.from_bytes(pBody[:4], "big")
    aThumb, aImage = pBody[4:4 + nThumb], pBody[4 + nThumb:]
    if pGroup not in aGROUPS:
        raise AppError(422, "INVALID_REQUEST")
    if not image_type(aImage) or not image_type(aThumb):
        raise AppError(422, "FILE_TYPE")
    if len(aImage) > nMAX_BYTES or nThumb > nMAX_THUMB:
        raise AppError(422, "FILE_BIG", n=nMAX_BYTES // 1024 // 1024)
    bCloud = images.is_on()
    nHave, _, vUsage, iFile, sLog = together(
        lambda: pDb[sCOL_FILES].count_documents(_where(pProject, pKind, pRowId)), lambda: check_quota(pDb, pUser, sCOL_FILES),
        lambda: usage(pDb, pProject), lambda: next_seq(pDb, "SE_TXNFILES"),
        lambda: _log_name(pDb, pProject["IPROJID"], pKind.sKind))
    if nHave >= nMAX_PER_ROW:
        raise AppError(422, "FILE_MANY", n=nMAX_PER_ROW)
    nDb = nThumb if bCloud else nThumb + len(aImage)
    if vUsage["Total"] + nDb > vUsage["Max"]:
        raise AppError(409, "FILE_FULL", n=get_settings().FILES_MAX_MB)

    sName = " ".join(pName.split())[:120] or "image"
    sCloud, vBlob = "", {"IFILEID": iFile, "BTHUMB": Binary(aThumb)}
    if bCloud:  # gambar kecilnya disimpan selagi gambar aslinya dikirim
        try:
            sCloud, _ = together(lambda: _to_cloud(pProject, sLog, vRow[pKind.sCodeDb], pGroup, iFile, aImage),
                                 lambda: pDb[sCOL_BLOBS].insert_one(vBlob))
        except Exception:
            pDb[sCOL_BLOBS].delete_one({"IFILEID": iFile})
            raise
    else:
        pDb[sCOL_BLOBS].insert_one({**vBlob, "BDATA": Binary(aImage)})
    vFile = {
        "IFILEID": iFile, **_where(pProject, pKind, pRowId), "VGROUP": pGroup, "IROUND": len(vRow.get("AROUNDS") or []) + 1, "VNAME": sName,
        "ISIZE": len(aImage), "IDBSIZE": nDb, "VCLOUDID": sCloud, "ICREATOR": pUser["IUSERID"], "VCREATOR": pUser["VDISPNAME"], "DCREATED": now_utc()}
    pDb[sCOL_FILES].insert_one(vFile)  # terakhir: gambar baru terlihat setelah isinya lengkap
    # $inc, bukan hitung ulang: beberapa gambar bisa datang bersamaan ke baris yang sama
    _, aAll = together(lambda: pDb[pKind.sCol].update_one({pKind.sIdDb: pRowId}, {"$inc": {"IFILES": 1}, "$set": {"DFILED": now_utc()}}),
                       lambda: [_res(v) for v in pDb[sCOL_FILES].find(_where(pProject, pKind, pRowId)).sort("IFILEID", 1)])
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, vRow[pKind.sCodeDb], vLABELS[pGroup], "", sName)
    return aAll


def _find(pDb, pProject: dict, pKind: Kind, pFileId: int) -> dict:
    vFile = pDb[sCOL_FILES].find_one({"IFILEID": pFileId, "IPROJID": pProject["IPROJID"], "VKIND": pKind.sKind})
    if not vFile:
        raise AppError(404, "FILE_MISSING")
    return vFile


def read_file(pDb, pProject: dict, pKind: Kind, pFileId: int, pThumb: bool) -> tuple[bytes, str]:
    vFile = _find(pDb, pProject, pKind, pFileId)
    if vFile.get("VCLOUDID") and not pThumb:
        aData = images.download(vFile["VCLOUDID"])
    else:
        sField = "BTHUMB" if pThumb else "BDATA"
        aData = (pDb[sCOL_BLOBS].find_one({"IFILEID": pFileId}, {sField: 1}) or {}).get(sField)
        if pThumb and not aData and vFile.get("VCLOUDID"):  # gambar kecil tidak ikut backup; setelah database dibangun ulang dipakai aslinya
            aData = images.download(vFile["VCLOUDID"])
    if not aData or not image_type(aData := bytes(aData)):  # hilang, atau isinya bukan gambar lagi
        raise AppError(404, "FILE_MISSING")
    return aData, image_type(aData)


def delete_file(pDb, pUser: dict, pProject: dict, pKind: Kind, pFileId: int) -> list[dict]:
    """Dihapus permanen supaya ruangnya kembali. Edit hanya boleh menghapus unggahannya sendiri."""
    vFile = _find(pDb, pProject, pKind, pFileId)
    if pProject["sAccess"] != "MANAGE" and not owns(pUser, vFile):
        raise AppError(403, "FILE_DELETE")
    vRow = find_row(pDb, pProject, pKind, vFile["IROWID"])
    if vFile.get("VCLOUDID"):
        images.delete(vFile["VCLOUDID"])
    pDb[sCOL_FILES].delete_one({"IFILEID": pFileId})
    pDb[sCOL_BLOBS].delete_one({"IFILEID": pFileId})
    _count(pDb, pProject, pKind, vFile["IROWID"])
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, vRow[pKind.sCodeDb], vLABELS[vFile["VGROUP"]], vFile["VNAME"], "")
    return list_files(pDb, pProject, pKind, vFile["IROWID"])


def drop_files(pDb, pProjectId: int, pKind: str, pRowIds: list[int]) -> None:
    """Untuk skrip data dummy: membuang gambar milik baris yang ikut dibuang."""
    aFiles = list(pDb[sCOL_FILES].find({"IPROJID": pProjectId, "VKIND": pKind, "IROWID": {"$in": pRowIds}}))
    aIds = [v["IFILEID"] for v in aFiles]
    for v in aFiles:
        if v.get("VCLOUDID"):
            images.delete(v["VCLOUDID"])
    for sCol in (sCOL_FILES, sCOL_BLOBS):
        pDb[sCol].delete_many({"IFILEID": {"$in": aIds}})
