# =========================
# MEMBANGUN ULANG DATABASE YANG HILANG dari backup otomatis terakhir. Kalau website masih bisa dibuka, pakai halaman Backup, bukan ini.
# Dari folder backend:  .venv\Scripts\python -m scripts.rebuild
# Database tujuan harus kosong. Perlu BACKUP_STORE_URL dan BACKUP_KEY yang sama dengan saat backup dibuat. Link client dibuat baru setelahnya.
# =========================
import sys

from pymongo.errors import PyMongoError

from core.database import get_client, sCOL_PROJECTS, sCOL_SEQS, sCOL_USERS
from core.errors import AppError
from core.settings import pick_database, sAPP
from scripts.go_online import sLAPTOP, sONLINE
from scripts.init_db import aSCHEMA, setup_collections
from services.backup import backup_store

vPLACES = {"1": ("ONLINE", sONLINE), "2": ("LAPTOP", sLAPTOP)}
nBATCH = 500


def rebuild(pDb, pItems: dict[int, dict]) -> tuple[int, list[str]]:
    """pItems = {nomor project: backup yang dipakai}. Hasil: (jumlah baris, kode project). Semua file dibuka dulu, baru database diisi."""
    if pDb[sCOL_USERS].find_one({}) or pDb[sCOL_PROJECTS].find_one({}):
        raise ValueError(f"{pDb.name} masih berisi akun atau project. Hanya database kosong yang bisa dibangun ulang.")
    aAll = [backup_store.load(pDb.name, i, v["Name"]) for i, v in sorted(pItems.items())]
    if not setup_collections(pDb):
        raise ValueError("Tabel tidak bisa disiapkan.")
    nRows, aCodes = 0, []
    for vAll in aAll:
        for sCol, aRows in vAll["Tables"].items():
            if sCol == sCOL_SEQS:
                for v in aRows:
                    pDb[sCOL_SEQS].update_one({"VSEQNM": v["VSEQNM"]}, {"$max": {"ISEQVAL": v["ISEQVAL"]}}, upsert=True)
                continue
            for i in range(0, len(aRows), nBATCH):
                pDb[sCol].insert_many(aRows[i:i + nBATCH])
            nRows += len(aRows)
        aCodes += [v["VPROJCD"] for v in vAll["Tables"].get(sCOL_PROJECTS, [])]
    # Backup project dibuat satu per satu, jadi isinya bisa lebih baru daripada nomor urut di backup akun
    for sIdent, sId, _, bSeq, _ in aSCHEMA:
        vTop = pDb[f"{sAPP}_{sIdent}"].find_one({}, sort=[(sId, -1)]) if bSeq else None
        if vTop:
            pDb[sCOL_SEQS].update_one({"VSEQNM": f"SE_{sIdent}"}, {"$max": {"ISEQVAL": vTop[sId]}}, upsert=True)
    return nRows, aCodes


def main() -> int:
    pick_database()
    if not backup_store.is_on():
        print("BACKUP_STORE_URL atau BACKUP_KEY belum diisi. Jalankan scripts.connect_storage, dan pakai BACKUP_KEY yang lama.")
        return 1
    for sNo, (sName, _) in vPLACES.items():
        print(f"  {sNo}. {sName.capitalize()}")
    sPlace, sDb = vPLACES.get(input("Bangun ulang yang mana? (1/2): ").strip(), ("", ""))
    if not sPlace:
        print("Pilih 1 atau 2. Tidak ada yang diubah.")
        return 1
    try:
        vItems = {i: a[0] for i, a in backup_store.list_all(sDb).items() if a}
        if backup_store.nSYSTEM not in vItems:
            print("Backup akun tidak ditemukan. Tidak ada yang diubah.")
            return 1
        print(f"\nDitemukan backup {len(vItems) - 1} project dan akun, terakhir {max(v['At'] for v in vItems.values()):%Y-%m-%d %H:%M} UTC.")
        if input(f"Ketik {sPlace} untuk mengisi {sDb}: ").strip().upper() != sPlace:
            print("Dibatalkan. Tidak ada yang diubah.")
            return 1
        vDb = get_client()[sDb]
        nRows, aCodes = rebuild(vDb, vItems)
    except ValueError as vError:
        print(f"\nDIBATALKAN. {vError}")
        return 1
    except AppError as vError:
        print(f"\nGAGAL: {vError.sCode}. BACKUP_KEY berbeda, atau tempat penyimpanan tidak menjawab.")
        return 1
    except PyMongoError as vError:
        print(f"\nGAGAL: {vError}\nKosongkan database itu, lalu jalankan lagi.")
        return 1
    print(f"\nSelesai. {nRows} baris, project: {', '.join(aCodes) or '-'}. Password akun sama seperti sebelumnya.")
    print("Gambar kembali terbuka bila disimpan di Cloudinary atau S3. Link client perlu dibuat baru.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
