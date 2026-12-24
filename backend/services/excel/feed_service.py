# =========================
# SYNC KE EXCEL / GOOGLE SHEETS, satu arah. Tiap log punya satu link CSV yang dibaca Excel tanpa login, jadi link ini diperlakukan seperti kunci:
# hanya Admin dan Manage yang bisa membuat, melihat, dan mematikannya. Kuncinya dihitung dari JWT_SECRET_KEY dan VFEED di MSTLOGS.
# =========================
import base64
import csv
import hashlib
import hmac
import re
import secrets
from io import StringIO

from core.audit import write_audit
from core.database import sCOL_LOGS, sCOL_PROJECTS
from core.errors import AppError
from core.settings import get_settings
from core.timeutil import now_utc
from services.excel.columns import id_label, ordered_fields
from services.excel.export_service import auto_columns, rows_of
from services.project import edit_log
from services.record.kinds import kind_of, values_of

nMAX_BYTES = 4_300_000  # Vercel menolak jawaban di atas 4,5 MB
sNAME = "Excel Sync"
_reFILE = re.compile(r"^(\d{1,12})-([A-Za-z0-9_-]{24})\.csv$")


def _key(pLog: dict) -> str:
    aSign = hmac.new(get_settings().JWT_SECRET_KEY.encode(), f"feed:{pLog['ILOGID']}:{pLog['VFEED']}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(aSign[:18]).decode()


# =========================
# MENGATUR LINK (Admin dan Manage)
# =========================
def feed_res(pLog: dict, pProject: dict) -> dict:
    """Dates dan Numbers dipakai kode Excel supaya tanggal dan angka tidak terbaca sebagai teks."""
    aColumns = _columns(pLog, pProject)
    return {"Path": f"/api/data/{pLog['ILOGID']}-{_key(pLog)}.csv" if pLog.get("VFEED") else "", "LastUsed": pLog.get("DFEEDUSED"),
            "Dates": [s for s, sType, _ in aColumns if sType == "DATE"], "Numbers": [s for s, sType, _ in aColumns if sType == "NUMBER"]}


def renew_feed(pDb, pUser: dict, pProject: dict, pLog: dict) -> dict:
    """Membuat link, atau menggantinya. Link lama langsung mati."""
    vSet = {"VFEED": secrets.token_urlsafe(12), "DFEEDUSED": None}
    pDb[sCOL_LOGS].update_one({"ILOGID": pLog["ILOGID"]}, {"$set": vSet})
    _note(pDb, pUser, pProject, pLog, "On (new link)" if pLog.get("VFEED") else "On")
    return feed_res({**pLog, **vSet}, pProject)


def close_feed(pDb, pUser: dict, pProject: dict, pLog: dict) -> dict:
    pDb[sCOL_LOGS].update_one({"ILOGID": pLog["ILOGID"]}, {"$unset": {"VFEED": "", "DFEEDUSED": ""}})
    if pLog.get("VFEED"):
        _note(pDb, pUser, pProject, pLog, "Off")
    return feed_res({**pLog, "VFEED": "", "DFEEDUSED": None}, pProject)


def _note(pDb, pUser: dict, pProject: dict, pLog: dict, pNew: str) -> None:
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pLog["VLOGCD"], sNAME, "On" if pLog.get("VFEED") else "Off", pNew)
    write_audit(pDb, pUser["IUSERID"], "FEED_CHANGED", "PROJECT", pProject["IPROJID"], {"Log": pLog["VLOGCD"], "Now": pNew})


# =========================
# ISI LINK
# =========================
def _columns(pLog: dict, pProject: dict) -> list[tuple[str, str, object]]:
    """(judul, jenis, isi). Urutannya sama dengan file Export, tanpa field yang disembunyikan."""
    vKind = kind_of(pLog)
    aFields = [(vKind.vFields[s].sLabel, vKind.vFields[s].sType, lambda v, x, s=s: x[s]) for s in ordered_fields(vKind) if s not in vKind.aHidden]
    aAuto = [(sHead, sType, lambda v, x, fn=fn: fn(v)) for sHead, sType, fn in auto_columns(vKind, pProject)]
    return [(id_label(vKind), "LINE", lambda v, x: v[vKind.sCodeDb]), *aFields, *aAuto]


def _safe(pType: str, pValue) -> str:
    """Spasi di depan mencegah isian seperti '=HYPERLINK(...)' dijalankan sebagai rumus bila file CSV-nya dibuka langsung."""
    sText = pValue[1] if isinstance(pValue, tuple) else str(pValue or "")
    return f" {sText}" if pType != "NUMBER" and sText[:1] in ("=", "+", "-", "@", "\t", "\r") else sText


def read_feed(pDb, pFile: str) -> bytes:
    vMatch = _reFILE.match(pFile)
    vLog = pDb[sCOL_LOGS].find_one({"ILOGID": int(vMatch[1])}) if vMatch else None
    if not vLog or not vLog.get("VFEED") or not hmac.compare_digest(_key(vLog), vMatch[2]):
        raise AppError(404, "NOT_FOUND")
    vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": vLog["IPROJID"], "BACTIVE": "Y"})
    if not vProject:
        raise AppError(404, "NOT_FOUND")

    vKind, aColumns, vOut = kind_of(vLog), _columns(vLog, vProject), StringIO()
    vCsv = csv.writer(vOut)
    vCsv.writerow([_safe("LINE", s) for s, _, _ in aColumns])
    for v in rows_of(pDb, vProject, vKind):
        vValues = values_of(vKind, v)
        vCsv.writerow([_safe(sType, fn(v, vValues)) for _, sType, fn in aColumns])
    aBytes = vOut.getvalue().encode("utf-8")
    if len(aBytes) > nMAX_BYTES:
        raise AppError(413, "FEED_BIG")
    pDb[sCOL_LOGS].update_one({"ILOGID": vLog["ILOGID"]}, {"$set": {"DFEEDUSED": now_utc()}})
    return aBytes
