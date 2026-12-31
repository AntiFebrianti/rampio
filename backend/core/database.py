# =========================
# KONEKSI MONGODB ATLAS
# Client dibuat sekali lalu dipakai ulang (penting untuk serverless Vercel).
# =========================
from pymongo import MongoClient
from pymongo.database import Database

from core.settings import get_settings, sAPP

_vClient: MongoClient | None = None

sCOL_USERS = f"{sAPP}_MSTUSERS"
sCOL_PROJECTS = f"{sAPP}_MSTPROJECTS"
sCOL_MEMBERS = f"{sAPP}_MSTMEMBERS"
sCOL_CONFIGS = f"{sAPP}_MSTCONFIGS"
sCOL_LINKS = f"{sAPP}_MSTLINKS"
sCOL_LOGS = f"{sAPP}_MSTLOGS"
sCOL_NODES = f"{sAPP}_MSTNODES"
sCOL_VALUES = f"{sAPP}_MSTVALUES"
sCOL_SCENARIOS = f"{sAPP}_TXNSCENARIOS"
sCOL_ISSUES = f"{sAPP}_TXNISSUES"
sCOL_FILES = f"{sAPP}_TXNFILES"
sCOL_BLOBS = f"{sAPP}_TXNBLOBS"
sCOL_TRASH = f"{sAPP}_TXNTRASH"
sCOL_PHASES = f"{sAPP}_TXNPHASES"
sCOL_DAILY = f"{sAPP}_TXNDAILY"
sCOL_REPORTS = f"{sAPP}_TXNREPORTS"
sCOL_REPIMGS = f"{sAPP}_TXNREPIMGS"
sCOL_NOTIFS = f"{sAPP}_TXNNOTIFS"
sCOL_EDITING = f"{sAPP}_TXNEDITING"
sCOL_EDITS = f"{sAPP}_LOGEDITS"
sCOL_AUDITS = f"{sAPP}_LOGAUDITS"
sCOL_SEQS = f"{sAPP}_MSTSEQS"


def get_client() -> MongoClient:
    global _vClient
    if _vClient is None:
        _vClient = MongoClient(
            get_settings().MONGODB_URI,
            appname=sAPP,
            serverSelectionTimeoutMS=5000,
            maxPoolSize=20,  # Atlas gratis hanya menerima 500 koneksi dari semua server sekaligus
            maxIdleTimeMS=60_000,
            tz_aware=True,  # tanggal dari database selalu bertimezone (UTC)
        )
    return _vClient


def get_db() -> Database:
    return get_client()[get_settings().MONGODB_DB]
