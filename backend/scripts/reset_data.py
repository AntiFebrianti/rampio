# =========================
# MENGHAPUS PROJECT beserta semua data dan gambarnya. Permanen. Akun dan password tetap ada, kecuali memilih HAPUS SEMUA.
# Online: wajib mengetik nama databasenya, dan dicadangkan otomatis dulu. Cadangan gagal = tidak ada yang dihapus.
# Dari folder backend:  python -m scripts.reset_data
# =========================
import re
import sys
from pathlib import Path

from pymongo.errors import PyMongoError

from core import images
from core.database import get_client, sCOL_FILES, sCOL_ISSUES, sCOL_PROJECTS, sCOL_SCENARIOS, sCOL_TRASH, sCOL_USERS
from core.errors import AppError
from core.settings import get_settings, pick_database, sAPP, sNAME
from scripts.backup import ask_folder, read_info, write_backup
from scripts.go_online import sLAPTOP, sONLINE
from services.backup import backup_store
from services.project.trash import delete_projects

sPROJECTS, sALL = "SEMUA PROJECT", "HAPUS SEMUA"
vPLACES = {"1": ("ONLINE", (sONLINE,)), "2": ("LAPTOP", (sLAPTOP,)), "3": ("KEDUANYA", (sONLINE, sLAPTOP))}


def _pictures(pDb, pIds: list[int]) -> set[str]:
    vIn = {"IPROJID": {"$in": pIds}}
    aFiles = [*pDb[sCOL_FILES].find(vIn, {"VCLOUDID": 1}), *(v["OITEM"] for v in pDb[sCOL_TRASH].find({**vIn, "VTYPE": "PICTURE"}))]
    return {v["VCLOUDID"] for v in aFiles if v.get("VCLOUDID")}


def delete_pictures(pRefs: set[str]) -> int:
    """Hasil: jumlah yang gagal dihapus dari Cloudinary."""
    nFailed = 0
    for sRef in sorted(pRefs):
        try:
            images.delete(sRef)
        except AppError:
            nFailed += 1
    return nFailed


def drop_all(pDb) -> None:
    for sName in pDb.list_collection_names():
        if sName.startswith(f"{sAPP}_"):
            pDb.drop_collection(sName)


def _ask_place(pClient) -> tuple[str, list]:
    for sNo, (sName, _) in vPLACES.items():
        print(f"  {sNo}. {sName.capitalize()}")
    sName, aNames = vPLACES.get(input("Hapus dari mana? (1/2/3): ").strip(), ("", ()))
    return sName, [pClient[s] for s in aNames]


def backup_online(pClient) -> Path:
    """Disimpan di folder terpisah, jadi tidak ikut dihapus pembersihan cadangan lama. ValueError / OSError = jangan menghapus apa pun."""
    sFolder = get_settings().BACKUP_DIR
    vFolder = Path(sFolder) if sFolder else ask_folder()
    if not vFolder:
        raise ValueError("Folder cadangan belum dipilih.")
    print(f"\nMencadangkan {sONLINE} dulu ...")
    vPath, _ = write_backup(pClient[sONLINE], vFolder / "Sebelum reset")
    if not vPath.is_file() or not vPath.stat().st_size or not sum(read_info(vPath, pFull=True)["Counts"].values()):
        raise ValueError(f"File cadangan kosong: {vPath}")
    return vPath


def _yes(pText: str) -> bool:
    return input(pText).strip().lower() in ("y", "ya")


def main() -> int:
    pick_database()
    vClient = get_client()
    try:
        sPlace, aDbs = _ask_place(vClient)
        if not aDbs:
            print("Pilih 1, 2, atau 3. Tidak ada yang dihapus.")
            return 1
        bOnline = vClient[sONLINE] in aDbs
        if bOnline:
            print(f"\n{sPlace} berisi data ASLI yang dipakai semua orang.")
            if input(f"Ketik nama databasenya, {sONLINE}, persis dengan huruf besar: ") != sONLINE:
                print("Nama database tidak cocok. Dibatalkan, tidak ada yang dihapus.")
                return 1
        vNames: dict[str, str] = {}
        for vDb in aDbs:
            aAll = list(vDb[sCOL_PROJECTS].find({}).sort("VPROJCD", 1))
            print(f"\n{vDb.name}: {vDb[sCOL_USERS].count_documents({})} akun, {len(aAll)} project")
            for v in aAll:
                vNames[v["VPROJCD"]] = v["VPROJNM"]
                nRows = sum(vDb[s].count_documents({"IPROJID": v["IPROJID"], "BACTIVE": "Y"}) for s in (sCOL_SCENARIOS, sCOL_ISSUES))
                print(f"  {v['VPROJCD']:<6} {v['VPROJNM']}  ({nRows} data){'' if v['BACTIVE'] == 'Y' else '  <- di Trash'}")
        print(f"\nKetik kode project, pisahkan dengan koma. Atau {sPROJECTS}: akun dan password tetap ada.")
        if sPlace == "ONLINE":
            print(f"Atau {sALL}: termasuk akun.")
        sPick = " ".join(input("> ").upper().split())
        bAll = sPick == sALL and sPlace == "ONLINE"
        aCodes = list(vNames) if bAll or sPick == sPROJECTS else list(dict.fromkeys(s for s in re.split(r"[,\s]+", sPick) if s))
        if any(s not in vNames for s in aCodes) or not (aCodes or bAll):
            print("Ada kode yang tidak ditemukan. Tidak ada yang dihapus.")
            return 1

        vIds = {vDb.name: [v["IPROJID"] for v in vDb[sCOL_PROJECTS].find({"VPROJCD": {"$in": aCodes}})] for vDb in aDbs}
        aRefs = set().union(*(_pictures(vDb, vIds[vDb.name]) for vDb in aDbs))
        if aRefs and not images.is_on():
            print("Tempat gambar belum diatur, jadi gambarnya tidak bisa dihapus. Jalankan scripts.connect_cloud dulu. Tidak ada yang dihapus.")
            return 1
        # Project yang disalin memakai gambar yang sama di laptop dan online
        aShared = {v["VCLOUDID"] for s in (sONLINE, sLAPTOP) for v in vClient[s][sCOL_FILES].find({"VCLOUDID": {"$in": list(aRefs)}, "IPROJID": {"$nin": vIds.get(s, [])}})}
        if aShared and not _yes(f"\n{len(aShared)} gambar masih dipakai di {'laptop' if sPlace == 'ONLINE' else 'online'}. Hapus juga? Di sana gambarnya akan hilang. (y/n): "):
            aRefs -= aShared
        vBackup = None
        if bOnline:
            try:
                vBackup = backup_online(vClient)
            except (PyMongoError, OSError, ValueError) as vError:
                print(f"\nCadangan GAGAL: {vError}\nDibatalkan. Tidak ada yang dihapus.")
                return 1
        print(f"\nRINGKASAN\n  Project : {len(aCodes)}\n  Gambar  : {len(aRefs)} di Cloudinary")
        if vBackup:
            print(f"  Cadangan: {vBackup} ({vBackup.stat().st_size / 1048576:.1f} MB)")
            if aRefs:
                print("  PENTING : gambarnya TIDAK ada di file cadangan ini. Unduh dulu lewat Properties > Picture backup bila masih diperlukan.")
        print(f"\nAkan dihapus PERMANEN dari {sPlace}: {', '.join(aCodes) or '-'}, dan {len(aRefs)} gambar di Cloudinary.{' TERMASUK SEMUA AKUN.' if bAll else ' Akun tetap ada.'}")
        if input(f"Ketik {sPlace} untuk melanjutkan: ").strip().upper() != sPlace:
            print("Dibatalkan. Tidak ada yang dihapus.")
            return 1
        if bAll and input(f"Semua akun ikut hilang. Ketik {sALL} persis dengan huruf besar: ") != sALL:
            print("Dibatalkan. Tidak ada yang dihapus.")
            return 1
        nFailed = delete_pictures(aRefs)
        for vDb in aDbs:
            for iProject in vIds[vDb.name]:
                try:
                    backup_store.drop_project(vDb.name, iProject)
                except AppError:
                    print(f"Backup otomatis project {iProject} belum terhapus, karena tempat penyimpanannya tidak menjawab.")
            delete_projects(vDb, vIds[vDb.name])
            if bAll:
                drop_all(vDb)
    except PyMongoError as vError:
        print(f"\nGAGAL: {vError}\nJalankan lagi untuk melanjutkan.")
        return 1
    print(f"\nSelesai. {len(aCodes)} project dan {len(aRefs) - nFailed} gambar dihapus.")
    if nFailed:
        print(f"{nFailed} gambar tidak bisa dihapus dari Cloudinary. Hapus sendiri di folder {sNAME} (gambar lama: DefectMesh).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
