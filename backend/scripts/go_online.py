# =========================
# MENYIAPKAN DATABASE ONLINE (DBMYDFM), dan menambah project dari laptop kapan saja. Dari folder backend:  python -m scripts.go_online
# 1. Membuat tabel online   2. Menyalin akun dan project pilihan dari laptop   3. Menulis .env.vercel untuk ditempel di Vercel
# Database laptop (DVMYDFM) hanya dibaca, tidak pernah diubah.
# =========================
import re
import secrets
import sys
from collections import Counter
from pathlib import Path

from pymongo.errors import PyMongoError

from core.database import (get_client, sCOL_BLOBS, sCOL_CONFIGS, sCOL_EDITS, sCOL_FILES, sCOL_ISSUES, sCOL_LOGS, sCOL_MEMBERS, sCOL_NODES, sCOL_PHASES, sCOL_PROJECTS,
                           sCOL_SCENARIOS, sCOL_SEQS, sCOL_USERS, sCOL_VALUES)
from core.sequence import next_seq
from core.settings import get_settings, pick_database
from scripts.dummy_content import vPROJECTS
from scripts.init_db import setup_collections
from services.record.kinds import aTEST_TYPES

sLAPTOP, sONLINE = "DVMYDFM", "DBMYDFM"
sWEB = "https://rampio.vercel.app"  # diperbaiki oleh scripts.set_address bila alamatnya berbeda
vFILE = Path(__file__).resolve().parent.parent / ".env.vercel"
# Tabel milik project dan nomor uniknya. Link client tidak ikut, karena alamatnya berbeda.
vIDS = {sCOL_LOGS: "ILOGID", sCOL_NODES: "INODEID", sCOL_VALUES: "IVALUEID", sCOL_SCENARIOS: "ISCENID", sCOL_ISSUES: "IISSUEID", sCOL_FILES: "IFILEID",
        sCOL_EDITS: "IEDITID", sCOL_PHASES: "IPHASEID"}
aBY_PROJECT = (*vIDS, sCOL_PROJECTS)
nBATCH = 500


def _insert(pTo, sCol: str, pRows: list[dict]) -> None:
    for i in range(0, len(pRows), nBATCH):
        pTo[sCol].insert_many(pRows[i:i + nBATCH])


def _new_ids(pTo, sCol: str, pOld: list[int]) -> dict[int, int]:
    """{nomor di laptop: nomor baru di online}. Selalu nomor baru, jadi tidak pernah bentrok dengan data online yang sudah ada."""
    if not pOld:
        return {}
    iFirst = next_seq(pTo, f"SE_{sCol.split('_', 1)[1]}", len(pOld))
    return {i: iFirst + n for n, i in enumerate(sorted(pOld))}


def copy_users(pFrom, pTo) -> dict[int, int]:
    """Akun aktif beserta password-nya. Yang sudah ada di online tidak diubah. Dicocokkan lewat email dulu, karena username bisa sudah diganti."""
    aUsers = list(pFrom[sCOL_USERS].find({"VSTATUS": "ACTIVE", "BACTIVE": "Y"}))
    aHave = list(pTo[sCOL_USERS].find({}))
    vHave = {**{s: v["IUSERID"] for v in aHave for s in (*(v.get("AOLDNAMES") or []), v["VUSERNAME"])}, **{v["VEMAIL"]: v["IUSERID"] for v in aHave}}
    fnFind = lambda v: vHave.get(v["VEMAIL"]) or vHave.get(v["VUSERNAME"])
    aNew = [v for v in aUsers if not fnFind(v)]
    vMap = {**{v["IUSERID"]: fnFind(v) for v in aUsers if fnFind(v)}, **_new_ids(pTo, sCOL_USERS, [v["IUSERID"] for v in aNew])}
    _insert(pTo, sCOL_USERS, [{**_bare(v), "IUSERID": vMap[v["IUSERID"]]} for v in aNew])
    return vMap


def _bare(p: dict) -> dict:
    return {s: v for s, v in p.items() if s not in ("_id", "VFEED", "DFEEDUSED")}  # link sync dibuat baru di online


def copy_project(pFrom, pTo, pProject: dict, pUsers: dict[int, int]) -> dict[str, int]:
    """Project ditulis paling akhir: kalau terhenti di tengah, tidak ada project setengah jadi yang terlihat. ID data (ABC-SIT-0001) tetap sama."""
    iOld = pProject["IPROJID"]
    iNew = next_seq(pTo, "SE_MSTPROJECTS")
    # Isi Trash tidak ikut
    vRows = {s: list(pFrom[s].find({"IPROJID": iOld, **({"BACTIVE": "Y"} if s in (sCOL_SCENARIOS, sCOL_ISSUES) else {})})) for s in vIDS}
    aLive = {(v["VKIND"], v[vIDS[s]]) for s in (sCOL_SCENARIOS, sCOL_ISSUES) for v in vRows[s]}
    vRows[sCOL_FILES] = [v for v in vRows[sCOL_FILES] if (v["VKIND"], v["IROWID"]) in aLive]
    vMap = {s: _new_ids(pTo, s, [v[sId] for v in vRows[s]]) for s, sId in vIDS.items()}
    aTests = {v["VLOGCD"] for v in vRows[sCOL_LOGS] if v["VTYPE"] in aTEST_TYPES}
    for sCol, sId in vIDS.items():
        aOut = []
        for v in vRows[sCol]:
            vNew = {**_bare(v), "IPROJID": iNew, sId: vMap[sCol][v[sId]]}
            for sBy in ("ICREATOR", "IACTORID"):
                if sBy in v:
                    vNew[sBy] = pUsers.get(v[sBy], 0)  # 0 = akunnya tidak ikut; namanya tetap tertulis
            if sCol == sCOL_NODES and v["IPARENTID"]:
                vNew["IPARENTID"] = vMap[sCol].get(v["IPARENTID"], 0)
            if sCol == sCOL_LOGS and v.get("IPHASEID"):
                vNew["IPHASEID"] = vMap[sCOL_PHASES].get(v["IPHASEID"], 0)
            if sCol == sCOL_FILES:
                vNew["IROWID"] = vMap[sCOL_SCENARIOS if v["VKIND"] in aTests else sCOL_ISSUES].get(v["IROWID"], 0)
            aOut.append(vNew)
        _insert(pTo, sCol, aOut)
    for iFile, iFileNew in vMap[sCOL_FILES].items():  # satu per satu, karena isinya bisa besar
        if vBlob := pFrom[sCOL_BLOBS].find_one({"IFILEID": iFile}):
            pTo[sCOL_BLOBS].insert_one({**_bare(vBlob), "IFILEID": iFileNew})
    aMembers = [v for v in pFrom[sCOL_MEMBERS].find({"IPROJID": iOld}) if v["IUSERID"] in pUsers]
    vMembers = _new_ids(pTo, sCOL_MEMBERS, [v["IMEMBERID"] for v in aMembers])
    _insert(pTo, sCOL_MEMBERS, [{**_bare(v), "IPROJID": iNew, "IMEMBERID": vMembers[v["IMEMBERID"]], "IUSERID": pUsers[v["IUSERID"]]} for v in aMembers])
    for v in pFrom[sCOL_SEQS].find({"VSEQNM": {"$regex": f"^SE_[A-Z0-9]+_{iOld}$"}}):  # nomor urut ID per log
        pTo[sCOL_SEQS].update_one({"VSEQNM": v["VSEQNM"].rsplit("_", 1)[0] + f"_{iNew}"}, {"$set": {"ISEQVAL": v["ISEQVAL"]}}, upsert=True)
    # Kategori dan nomornya milik database masing-masing: dipilih lagi di online
    pTo[sCOL_PROJECTS].insert_one({**{s: v for s, v in _bare(pProject).items() if s not in ("VCATID", "ONUMBERS")}, "IPROJID": iNew})
    return {s: len(a) for s, a in vRows.items()}


def copy_data(pFrom, pTo, pCodes: list[str]) -> dict[str, int]:
    """Bisa dijalankan berkali-kali untuk menambah project. Project yang kodenya sudah ada di online tidak disentuh."""
    aTaken = {v["VPROJCD"] for v in pTo[sCOL_PROJECTS].find({"VPROJCD": {"$in": pCodes}})}
    if aTaken:
        raise ValueError(f"Sudah ada di online: {', '.join(sorted(aTaken))}. Hapus dulu dengan scripts.reset_data kalau ingin mengganti isinya.")
    vUsers, vOut = copy_users(pFrom, pTo), Counter()
    if not pTo[sCOL_CONFIGS].find_one({}):
        _insert(pTo, sCOL_CONFIGS, [_bare(v) for v in pFrom[sCOL_CONFIGS].find({"VCONFCD": {"$not": {"$regex": "^INVITE_"}}})])  # undangan dibuat baru di online
    for vProject in list(pFrom[sCOL_PROJECTS].find({"VPROJCD": {"$in": pCodes}, "BACTIVE": "Y"})):
        vOut.update(copy_project(pFrom, pTo, vProject, vUsers))
        vOut[sCOL_PROJECTS] += 1
    return {**{s.split("_", 1)[1]: vOut[s] for s in aBY_PROJECT}, "MSTUSERS": len(vUsers)}


def _ask_codes(pDb, pOnline: set[str]) -> list[str]:
    aAll = list(pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"}).sort("VPROJCD", 1))
    print("\nProject di laptop:")
    for v in aAll:
        nRows = sum(pDb[s].count_documents({"IPROJID": v["IPROJID"], "BACTIVE": "Y"}) for s in (sCOL_SCENARIOS, sCOL_ISSUES))
        print(f"  {v['VPROJCD']:<6} {v['VPROJNM']}  ({nRows} data){'  <- sudah online' if v['VPROJCD'] in pOnline else '  <- pernah diisi data dummy' if v['VPROJCD'] in vPROJECTS else ''}")
    aHave = {v["VPROJCD"] for v in aAll}
    while True:
        aPick = [s for s in re.split(r"[,\s]+", input("\nKode project yang ikut online, pisahkan dengan koma. Kosong = tidak ada: ").upper()) if s]
        aBad = [s for s in aPick if s not in aHave]
        if not aBad:
            return aPick
        print(f"Tidak ditemukan: {', '.join(aBad)}")


def write_env() -> bool:
    """Berisi rahasia, dan sudah diblokir .gitignore. Kuncinya baru, berbeda dari laptop. Tidak pernah ditulis ulang."""
    if vFILE.exists():
        return False
    vCfg = get_settings()
    vFILE.write_text("\n".join([
        "APP_ENV=production", f"MONGODB_URI={vCfg.MONGODB_URI}", f"MONGODB_DB={sONLINE}", f"JWT_SECRET_KEY={secrets.token_urlsafe(64)}",
        f"FRONTEND_ORIGIN={sWEB}", f"FILES_MAX_MB={vCfg.FILES_MAX_MB}", f"CLOUDINARY_URL={vCfg.CLOUDINARY_URL}",
        *(f"{s}={v}" for s in ("IMAGE_STORE", "IMAGE_STORE_URL", "BACKUP_STORE_URL", "BACKUP_KEY") if (v := getattr(vCfg, s))), ""]), encoding="utf-8")
    return True


def main() -> int:
    pick_database()
    vClient = get_client()
    vLaptop, vOnline = vClient[sLAPTOP], vClient[sONLINE]
    try:
        vClient.admin.command("ping")
        print(f"--- 1. Tabel di {sONLINE} ---")
        if not setup_collections(vOnline):
            return 1
        print("\n--- 2. Menyalin dari laptop ---")
        aCodes = _ask_codes(vLaptop, {v["VPROJCD"] for v in vOnline[sCOL_PROJECTS].find({})})
        print(f"\nYang disalin: akun aktif yang belum ada beserta password-nya, dan {len(aCodes)} project ({', '.join(aCodes) or '-'}).")
        if input("Lanjutkan? (y/n): ").strip().lower() not in ("y", "ya"):
            print("Dibatalkan. Tidak ada yang disalin.")
            return 1
        vDone = copy_data(vLaptop, vOnline, aCodes)
        print(f"  {vDone['MSTUSERS']} akun, {vDone['MSTPROJECTS']} project, {vDone['TXNSCENARIOS'] + vDone['TXNISSUES']} data, {vDone['TXNFILES']} gambar")
    except ValueError as vError:
        print(f"\nDIBATALKAN. {vError}")
        return 1
    except PyMongoError as vError:
        print(f"\nGAGAL: {vError}\nPeriksa internet dan hak user database di Atlas (harus bisa menulis ke {sONLINE}).")
        return 1
    print("\n--- 3. Pengaturan untuk Vercel ---")
    print("  + dibuat    : backend/.env.vercel" if write_env() else "  = sudah ada : backend/.env.vercel, tidak diubah")
    if not get_settings().CLOUDINARY_URL:
        print("  ! CLOUDINARY_URL masih kosong. Jalankan scripts.connect_cloud dulu, lalu isi juga di .env.vercel.")
    print("\nSelesai. File .env.vercel berisi rahasia: jangan dikirim ke siapa pun.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
