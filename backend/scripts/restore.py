# =========================
# MENGEMBALIKAN CADANGAN buatan scripts.backup. Dari folder backend:  python -m scripts.restore
# Bisa satu project saja (yang lain tidak disentuh) atau seluruh isi. Sebelum mengubah apa pun, isi yang sekarang dicadangkan dulu.
# =========================
import sys
import zipfile
from pathlib import Path

from pymongo.errors import PyMongoError

from core.database import get_client, sCOL_BLOBS, sCOL_DAILY, sCOL_FILES, sCOL_LINKS, sCOL_MEMBERS, sCOL_PROJECTS, sCOL_REPIMGS, sCOL_REPORTS, sCOL_SEQS, sCOL_TRASH, sCOL_USERS
from core.settings import get_settings, pick_database, sAPP
from core.timeutil import now_utc
from scripts.backup import read_info, read_rows, reFILE, write_backup
from scripts.go_online import aBY_PROJECT, sLAPTOP, sONLINE
from scripts.init_db import aSCHEMA, setup_collections
from services.project.trash import delete_projects

vPLACES = {"1": ("ONLINE", sONLINE), "2": ("LAPTOP", sLAPTOP)}
sALL = "SEMUA"
nBATCH = 200


def _ready(pDb) -> bool:
    """Database baru yang masih kosong disiapkan dulu tabel dan index-nya. Yang sudah lengkap tidak disentuh."""
    return {f"{sAPP}_{v[0]}" for v in aSCHEMA} <= set(pDb.list_collection_names()) or setup_collections(pDb)


def _put(pCol, pRows) -> int:
    aPart, nDone = [], 0
    for v in pRows:
        aPart.append(v)
        if len(aPart) == nBATCH:
            pCol.insert_many(aPart)
            nDone, aPart = nDone + len(aPart), []
    if aPart:
        pCol.insert_many(aPart)
    return nDone + len(aPart)


def _raise_seqs(pDb, pSeqs: dict[str, int]) -> None:
    """Nomor urut hanya boleh naik, supaya nomor yang pernah dipakai tidak terpakai lagi."""
    for sName, nValue in pSeqs.items():
        pDb[sCOL_SEQS].update_one({"VSEQNM": sName}, {"$max": {"ISEQVAL": nValue}}, upsert=True)


def restore_all(pDb, pPath: Path) -> int:
    vInfo = read_info(pPath, pFull=True)
    vOld = {v["VSEQNM"]: v["ISEQVAL"] for v in pDb[sCOL_SEQS].find({})}
    nDone = 0
    with zipfile.ZipFile(pPath) as vZip:
        # Project terakhir: kalau terhenti di tengah, tidak ada project setengah jadi yang terlihat
        pDb[sCOL_PROJECTS].delete_many({})
        for sName in sorted(vInfo["Counts"], key=lambda s: s == sCOL_PROJECTS):
            pDb[sName].delete_many({})
            nDone += _put(pDb[sName], read_rows(vZip, sName))
    # Yang di Trash dihitung 30 hari lagi, supaya tidak langsung terhapus begitu dikembalikan
    pDb[sCOL_PROJECTS].update_many({"BACTIVE": {"$nin": ["Y", "W", "R"]}}, {"$set": {"BACTIVE": "N", "DDELETED": now_utc()}})
    _raise_seqs(pDb, vOld)
    return nDone


def restore_project(pDb, pPath: Path, pCode: str) -> int:
    """Nomor dan ID data sama seperti saat dicadangkan. Akun tidak diubah; keanggotaan akun yang sudah tidak ada dilewati."""
    vInfo = read_info(pPath, pFull=True)
    with zipfile.ZipFile(pPath) as vZip:
        fnRows = lambda s: read_rows(vZip, s) if s in vInfo["Counts"] else iter(())
        vProject = next((v for v in fnRows(sCOL_PROJECTS) if v["VPROJCD"] == pCode and v["BACTIVE"] not in ("W", "R")), None)
        if not vProject:
            raise ValueError(f"Project {pCode} tidak ada di cadangan ini.")
        iProject = vProject["IPROJID"]
        if pDb[sCOL_PROJECTS].find_one({"VPROJCD": pCode, "IPROJID": {"$ne": iProject}}):
            raise ValueError(f"Kode {pCode} sekarang dipakai project lain. Hapus dulu project itu dengan scripts.reset_data.")
        aSeqs = [v for v in fnRows(sCOL_SEQS) if v["VSEQNM"].endswith(f"_{iProject}") or v["VSEQNM"].count("_") == 1]
        vNow = {v["VSEQNM"]: v["ISEQVAL"] for v in pDb[sCOL_SEQS].find({})}
        aUsers = {v["IUSERID"] for v in pDb[sCOL_USERS].find({}, {"IUSERID": 1})}
        delete_projects(pDb, [iProject])
        nDone, aFiles = 0, set()
        for sName in (*(s for s in aBY_PROJECT if s != sCOL_PROJECTS), sCOL_LINKS, sCOL_MEMBERS, sCOL_DAILY, sCOL_REPORTS, sCOL_REPIMGS, sCOL_TRASH):
            aRows = [v for v in fnRows(sName) if v["IPROJID"] == iProject and (sName != sCOL_MEMBERS or v["IUSERID"] in aUsers)]
            if sName == sCOL_FILES:
                aFiles = {v["IFILEID"] for v in aRows}
            nDone += _put(pDb[sName], aRows)
        nDone += _put(pDb[sCOL_BLOBS], (v for v in fnRows(sCOL_BLOBS) if v["IFILEID"] in aFiles))
        _raise_seqs(pDb, {v["VSEQNM"]: max(v["ISEQVAL"], vNow.get(v["VSEQNM"], 0)) for v in aSeqs})
        _raise_seqs(pDb, {s: n for s, n in vNow.items() if s.endswith(f"_{iProject}")})
        # Dikembalikan berarti dipakai lagi, walaupun saat dicadangkan sedang di Trash
        pDb[sCOL_PROJECTS].insert_one({**{s: v for s, v in vProject.items() if s not in ("DDELETED", "VDELETER")}, "BACTIVE": "Y"})
    return nDone + 1


def _ask_file() -> Path | None:
    sFolder = get_settings().BACKUP_DIR
    aFiles = sorted((f for f in Path(sFolder).glob("*.zip") if reFILE.match(f.name)), reverse=True)[:20] if sFolder and Path(sFolder).is_dir() else []
    for n, f in enumerate(aFiles, 1):
        print(f"  {n}. {f.name}  ({f.stat().st_size / 1048576:.1f} MB)")
    sPick = input("Nomor cadangan, atau alamat lengkap file ZIP: ").strip().strip('"')
    if sPick.isdigit() and 1 <= int(sPick) <= len(aFiles):
        return aFiles[int(sPick) - 1]
    return Path(sPick) if sPick.lower().endswith(".zip") and Path(sPick).is_file() else None


def main() -> int:
    pick_database()
    try:
        vPath = _ask_file()
        if not vPath:
            print("File tidak ditemukan. Tidak ada yang diubah.")
            return 1
        vInfo = read_info(vPath, pFull=True)
        with zipfile.ZipFile(vPath) as vZip:
            aCodes = {v["VPROJCD"]: v["VPROJNM"] for v in read_rows(vZip, sCOL_PROJECTS)}
        print(f"\nIsi cadangan dari {vInfo['Database']}: {vInfo['Counts'].get(sCOL_USERS, 0)} akun, {len(aCodes)} project")
        for sCode, sTitle in sorted(aCodes.items()):
            print(f"  {sCode:<6} {sTitle}")
        for sNo, (sName, _) in vPLACES.items():
            print(f"  {sNo}. {sName.capitalize()}")
        sPlace, sDb = vPLACES.get(input("Kembalikan ke mana? (1/2): ").strip(), ("", ""))
        sPick = input(f"Kode satu project, atau {sALL} (termasuk akun dan password): ").strip().upper() if sPlace else ""
        if sPick not in aCodes and sPick != sALL:
            print("Pilihan tidak dikenal. Tidak ada yang diubah.")
            return 1
        vDb = get_client()[sDb]
        print(f"\nIsi {'SELURUH database' if sPick == sALL else f'project {sPick}'} di {sPlace} diganti dengan isi cadangan. Perubahan setelah cadangan itu dibuat akan hilang.")
        if input(f"Ketik {sPlace} {sPick} untuk melanjutkan: ").strip().upper() != f"{sPlace} {sPick}":
            print("Dibatalkan. Tidak ada yang diubah.")
            return 1
        # Selalu di folder terpisah, jadi tidak ikut dihapus pembersihan cadangan lama
        vSafe, _ = write_backup(vDb, vPath.parent / "Sebelum restore")
        print(f"Isi yang sekarang disimpan di: {vSafe}")
        if not _ready(vDb):
            raise ValueError("Tabel di database tujuan tidak bisa disiapkan.")
        nDone = restore_all(vDb, vPath) if sPick == sALL else restore_project(vDb, vPath, sPick)
    except ValueError as vError:
        print(f"\nDIBATALKAN. {vError}")
        return 1
    except (PyMongoError, OSError) as vError:
        print(f"\nGAGAL: {vError}\nJalankan lagi dengan cadangan yang sama untuk melanjutkan.")
        return 1
    print(f"\nSelesai. {nDone} baris dikembalikan.")
    print("Gambar yang sudah dihapus dari Cloudinary tidak kembali. Ambil dari ZIP Picture backup.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
