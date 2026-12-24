# =========================
# MENGHAPUS PROJECT beserta semua data dan gambarnya. Permanen. Akun dan password tetap ada, kecuali memilih HAPUS SEMUA.
# Dari folder backend:  python -m scripts.reset_data
# =========================
import re
import sys

from pymongo.errors import PyMongoError

from core import cloud
from core.database import (get_client, sCOL_BLOBS, sCOL_EDITING, sCOL_FILES, sCOL_ISSUES, sCOL_LINKS, sCOL_MEMBERS, sCOL_PROJECTS, sCOL_SCENARIOS, sCOL_SEQS, sCOL_USERS)
from core.errors import AppError
from core.settings import pick_database, sAPP, sNAME
from scripts.go_online import aBY_PROJECT, sLAPTOP, sONLINE

sPROJECTS, sALL = "SEMUA PROJECT", "HAPUS SEMUA"
vPLACES = {"1": ("ONLINE", (sONLINE,)), "2": ("LAPTOP", (sLAPTOP,)), "3": ("KEDUANYA", (sONLINE, sLAPTOP))}


def _pictures(pDb, pIds: list[int]) -> set[str]:
    return {v["VCLOUDID"] for v in pDb[sCOL_FILES].find({"IPROJID": {"$in": pIds}}, {"VCLOUDID": 1}) if v.get("VCLOUDID")}


def delete_projects(pDb, pIds: list[int]) -> None:
    """Project dihapus terakhir: kalau terhenti di tengah, project-nya masih terlihat dan bisa diulang."""
    vIn = {"IPROJID": {"$in": pIds}}
    pDb[sCOL_BLOBS].delete_many({"IFILEID": {"$in": [v["IFILEID"] for v in pDb[sCOL_FILES].find(vIn, {"IFILEID": 1})]}})
    for sCol in (sCOL_LINKS, sCOL_MEMBERS, sCOL_EDITING, *(s for s in aBY_PROJECT if s != sCOL_PROJECTS)):
        pDb[sCol].delete_many(vIn)
    for iProject in pIds:
        pDb[sCOL_SEQS].delete_many({"VSEQNM": {"$regex": f"^SE_[A-Z0-9]+_{iProject}$"}})
    pDb[sCOL_PROJECTS].delete_many(vIn)


def delete_pictures(pRefs: set[str]) -> int:
    """Hasil: jumlah yang gagal dihapus dari Cloudinary."""
    nFailed = 0
    for sRef in sorted(pRefs):
        try:
            cloud.delete(sRef)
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
        vNames: dict[str, str] = {}
        for vDb in aDbs:
            aAll = list(vDb[sCOL_PROJECTS].find({}).sort("VPROJCD", 1))
            print(f"\n{vDb.name}: {vDb[sCOL_USERS].count_documents({})} akun, {len(aAll)} project")
            for v in aAll:
                vNames[v["VPROJCD"]] = v["VPROJNM"]
                nRows = sum(vDb[s].count_documents({"IPROJID": v["IPROJID"], "BACTIVE": "Y"}) for s in (sCOL_SCENARIOS, sCOL_ISSUES))
                print(f"  {v['VPROJCD']:<6} {v['VPROJNM']}  ({nRows} data){'' if v['BACTIVE'] == 'Y' else '  <- sudah dihapus di website'}")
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
        if aRefs and not cloud.is_on():
            print("CLOUDINARY_URL kosong, jadi gambarnya tidak bisa dihapus. Jalankan scripts.connect_cloud dulu. Tidak ada yang dihapus.")
            return 1
        # Project yang disalin memakai gambar yang sama di laptop dan online
        aShared = {v["VCLOUDID"] for s in (sONLINE, sLAPTOP) for v in vClient[s][sCOL_FILES].find({"VCLOUDID": {"$in": list(aRefs)}, "IPROJID": {"$nin": vIds.get(s, [])}})}
        if aShared and not _yes(f"\n{len(aShared)} gambar masih dipakai di {'laptop' if sPlace == 'ONLINE' else 'online'}. Hapus juga? Di sana gambarnya akan hilang. (y/n): "):
            aRefs -= aShared
        print(f"\nAkan dihapus PERMANEN dari {sPlace}: {', '.join(aCodes) or '-'}, dan {len(aRefs)} gambar di Cloudinary.{' TERMASUK SEMUA AKUN.' if bAll else ' Akun tetap ada.'}")
        if input(f"Ketik {sPlace} untuk melanjutkan: ").strip().upper() != sPlace:
            print("Dibatalkan. Tidak ada yang dihapus.")
            return 1
        nFailed = delete_pictures(aRefs)
        for vDb in aDbs:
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
