# =========================
# CADANGAN DATABASE ONLINE ke satu file ZIP di laptop. Database hanya dibaca. Dari folder backend:  python -m scripts.backup
#   --jadwal : dijalankan sendiri setiap hari oleh Windows      --auto : dipakai oleh jadwal itu (tanpa pertanyaan)
# Mengembalikannya: python -m scripts.restore
# File gambar di Cloudinary tidak ikut. Cadangannya: Properties > Picture backup.
# =========================
import json
import os
import re
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from bson import json_util
from pymongo.errors import PyMongoError

from core.database import get_client, sCOL_CONFIGS, sCOL_EDITING, sCOL_PROJECTS, sCOL_SEQS
from core.settings import get_settings, pick_database, sAPP, sNAME
from core.timeutil import now_utc
from scripts.go_online import sONLINE
from services.project.backup_status import sBACKUP

vROOT = Path(__file__).resolve().parent.parent
vENV = vROOT / ".env"
reFILE = re.compile(rf"^{sNAME}-(\d{{8}})-\d{{6}}\.zip$")
nKEEP_DAYS, nKEEP_MONTHS = 14, 12  # 14 hari terakhir, ditambah satu per bulan selama 12 bulan
sTASK = f"{sNAME} Backup"
sHOUR = "12:00"


# =========================
# MENULIS & MEMERIKSA FILE
# =========================
def _names(pDb) -> list[str]:
    """Semua tabel aplikasi, termasuk yang ditambahkan nanti. Nomor urut dibaca terakhir, jadi tidak pernah lebih kecil dari isi tabelnya."""
    return sorted((s for s in pDb.list_collection_names() if s.startswith(f"{sAPP}_") and s != sCOL_EDITING), key=lambda s: (s == sCOL_SEQS, s))


def _skip(pName: str) -> dict:
    # Undangan yang sudah terpakai tidak boleh hidup lagi saat cadangan dikembalikan
    return {"VCONFCD": {"$not": {"$regex": "^INVITE_"}}} if pName == sCOL_CONFIGS else {}


def write_backup(pDb, pFolder: Path) -> tuple[Path, dict]:
    """Ditulis sebagai .part, diperiksa, baru diberi nama asli. Jadi file .zip selalu utuh."""
    pFolder.mkdir(parents=True, exist_ok=True)
    vPath = pFolder / f"{sNAME}-{datetime.now():%Y%m%d-%H%M%S}.zip"
    vPart = vPath.with_suffix(".part")
    vInfo = {"App": sAPP, "Database": pDb.name, "CreatedAt": now_utc().isoformat(), "Counts": {}}
    try:
        with zipfile.ZipFile(vPart, "w", zipfile.ZIP_DEFLATED) as vZip:
            for sName in _names(pDb):
                nRows = 0
                with vZip.open(f"{sName}.jsonl", "w", force_zip64=True) as vOut:
                    for vRow in pDb[sName].find(_skip(sName)):
                        vOut.write(json_util.dumps(vRow, json_options=json_util.CANONICAL_JSON_OPTIONS).encode("utf-8") + b"\n")
                        nRows += 1
                vInfo["Counts"][sName] = nRows
            vZip.writestr("info.json", json.dumps(vInfo, indent=2))
        read_info(vPart, pFull=True)
        vPart.replace(vPath)
    finally:
        vPart.unlink(missing_ok=True)
    return vPath, vInfo


def read_rows(pZip: zipfile.ZipFile, pName: str):
    with pZip.open(f"{pName}.jsonl") as vFile:
        for aLine in vFile:
            yield json_util.loads(aLine, json_options=json_util.CANONICAL_JSON_OPTIONS.with_options(tz_aware=True))


def read_info(pPath: Path, pFull: bool = False) -> dict:
    """pFull: setiap baris dibaca ulang dan jumlahnya dicocokkan. ValueError kalau file ini bukan cadangan yang utuh."""
    try:
        with zipfile.ZipFile(pPath) as vZip:
            vInfo = json.loads(vZip.read("info.json"))
            if vInfo["App"] != sAPP:
                raise ValueError("Bukan cadangan aplikasi ini.")
            if pFull:
                for sName, nRows in vInfo["Counts"].items():
                    if (nFound := sum(1 for _ in read_rows(vZip, sName))) != nRows:
                        raise ValueError(f"{sName}: tercatat {nRows}, terbaca {nFound}.")
        return vInfo
    except (zipfile.BadZipFile, KeyError, TypeError, OSError, json.JSONDecodeError) as vError:
        raise ValueError(f"File cadangan rusak atau tidak lengkap ({type(vError).__name__}).") from vError


def clean_old(pFolder: Path) -> int:
    """Hanya menghapus file dengan nama buatan skrip ini."""
    aFiles = sorted((f for f in pFolder.iterdir() if reFILE.match(f.name)), key=lambda f: f.name, reverse=True)
    vKeep, aDays, aMonths = set(), [], []
    for f in aFiles:  # terbaru dulu: yang disimpan adalah file terakhir di hari / bulan itu
        sDay = reFILE.match(f.name)[1]
        for aSeen, sPart, nMax in ((aDays, sDay, nKEEP_DAYS), (aMonths, sDay[:6], nKEEP_MONTHS)):
            if sPart not in aSeen and len(aSeen) < nMax:
                aSeen.append(sPart)
                vKeep.add(f)
    aOld = [f for f in aFiles if f not in vKeep]
    for f in aOld:
        f.unlink(missing_ok=True)
    return len(aOld)


# =========================
# FOLDER & JADWAL
# =========================
def save_env(pKey: str, pValue: str) -> None:
    sSafe = pValue.replace("\\", "\\\\")  # di dalam tanda petik, .env membaca dua garis miring sebagai satu
    sText, sLine = vENV.read_text(encoding="utf-8"), f"{pKey}='{sSafe}'"
    sNew, nFound = re.subn(rf"(?m)^{pKey}=.*$", lambda _: sLine, sText)
    vENV.write_text(sNew if nFound else f"{sText.rstrip()}\n{sLine}\n", encoding="utf-8")


def ask_folder() -> Path | None:
    vDefault = Path.home() / f"{sNAME} Backup"
    print("Cadangan berisi semua data client dan password yang sudah diacak. Simpan di tempat yang hanya bisa dibuka oleh Anda.")
    print("Folder Google Drive atau OneDrive pribadi lebih aman daripada folder biasa, karena tetap ada kalau laptop rusak.")
    sText = input(f"Folder cadangan [{vDefault}]: ").strip().strip('"')
    vFolder = Path(sText) if sText else vDefault
    if not vFolder.is_absolute() or "'" in str(vFolder) or vROOT.parent in (vFolder, *vFolder.parents):
        print("Tulis alamat lengkap (misalnya D:\\Cadangan), tanpa tanda petik, dan jangan di dalam folder project.")
        return None
    return vFolder


def task_script(pPython: Path) -> str:
    """Perintah PowerShell. StartWhenAvailable: kalau laptop mati pada jamnya, dijalankan saat menyala."""
    fnQuote = lambda s: "'" + str(s).replace("'", "''") + "'"
    return (f"$a = New-ScheduledTaskAction -Execute {fnQuote(pPython)} -Argument '-m scripts.backup --auto' -WorkingDirectory {fnQuote(vROOT)}; "
            f"$t = New-ScheduledTaskTrigger -Daily -At '{sHOUR}'; "
            "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RunOnlyIfNetworkAvailable; "
            f"Register-ScheduledTask -TaskName {fnQuote(sTASK)} -Action $a -Trigger $t -Settings $s -Force -ErrorAction Stop | Out-Null")


def schedule() -> bool:
    if os.name != "nt":
        print("Jadwal otomatis hanya untuk Windows.")
        return False
    vPython = Path(sys.executable).with_name("pythonw.exe")  # tanpa jendela hitam
    vRun = subprocess.run(["powershell", "-NoProfile", "-Command", task_script(vPython if vPython.exists() else Path(sys.executable))], capture_output=True, text=True)
    if vRun.returncode:
        print(f"Jadwal GAGAL dibuat:\n{vRun.stderr.strip()[:600]}")
        return False
    print(f"Jadwal dibuat: setiap hari jam {sHOUR}, atau begitu laptop menyala setelahnya. Namanya \"{sTASK}\" di Task Scheduler.")
    return True


# =========================
# MENJALANKAN
# =========================
def run_backup(pFolder: Path) -> str:
    vDb = get_client()[sONLINE]
    if not vDb[sCOL_PROJECTS].find_one({}, {"_id": 1}):
        raise ValueError(f"{sONLINE} tidak berisi project. Tidak ada cadangan yang dibuat, dan cadangan lama tidak disentuh.")
    vPath, vInfo = write_backup(vDb, pFolder)
    vDb[sCOL_CONFIGS].update_one({"VCONFCD": sBACKUP}, {"$set": {"DUPDATED": now_utc()}}, upsert=True)  # dibaca website untuk mengingatkan Admin
    nOld = clean_old(pFolder)
    return (f"OK  {vPath.name}  {vPath.stat().st_size / 1048576:.1f} MB, {vInfo['Counts'][sCOL_PROJECTS]} project, {sum(vInfo['Counts'].values())} baris"
            + (f", {nOld} cadangan lama dihapus" if nOld else ""))


def write_log(pFolder: Path, pText: str) -> None:
    vLog = pFolder / "backup.log"
    aOld = vLog.read_text(encoding="utf-8").splitlines()[-199:] if vLog.exists() else []
    vLog.write_text("\n".join([*aOld, f"{datetime.now():%Y-%m-%d %H:%M}  {pText}", ""]), encoding="utf-8")


def main() -> int:
    bAuto, bPlan = "--auto" in sys.argv, "--jadwal" in sys.argv
    pick_database()
    sFolder = get_settings().BACKUP_DIR
    if not sFolder and bAuto:
        return 1
    bFirst = not sFolder
    vFolder = Path(sFolder) if sFolder else ask_folder()
    if not vFolder:
        return 1
    print(f"Mencadangkan {sONLINE} ke {vFolder} ...")
    try:
        sDone = run_backup(vFolder)
    except (PyMongoError, OSError, ValueError) as vError:
        sDone = f"GAGAL  {vError}"
    print(sDone)
    if vFolder.is_dir():
        write_log(vFolder, sDone)
    if sDone.startswith("GAGAL"):
        return 1
    if bFirst:
        save_env("BACKUP_DIR", str(vFolder))
    if not bAuto and (bPlan or (bFirst and input("\nJalankan sendiri setiap hari? (y/n): ").strip().lower() in ("y", "ya"))):
        return 0 if schedule() else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
