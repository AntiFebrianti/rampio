# =========================
# INISIALISASI DATABASE RAMPIO (MYDFMESH): membuat collection, index, dan sequence.
# Aman dijalankan berulang kali: yang sudah ada tidak diubah.
# Dari folder backend:  python -m scripts.init_db            (database percobaan DVMYDFM)
#                       python -m scripts.init_db --online   (database asli DBMYDFM)
# =========================
import sys

from pymongo import ASCENDING, IndexModel
from pymongo.errors import OperationFailure, PyMongoError

from core.database import get_db, sCOL_SEQS, sCOL_USERS
from core.settings import get_settings, pick_database, sAPP
from scripts.migrate_logs import migrate


def _ix(pName: str, pFields: list[str], **pOpts) -> IndexModel:
    return IndexModel([(sField, ASCENDING) for sField in pFields], name=pName, **pOpts)


# (identifikasi tabel, field PK, nama index PK, pakai sequence?, index tambahan)
aSCHEMA = [
    ("MSTUSERS", "IUSERID", "MFMUSER_PK", True, [
        _ix("MFMUSER_UK_1", ["VUSERNAME"], unique=True),
        _ix("MFMUSER_UK_2", ["VEMAIL"], unique=True),
        _ix("IX_MSTUSERS_FMESH_1", ["VSTATUS"]),
    ]),
    ("MSTPROJECTS", "IPROJID", "MFMPROJ_PK", True, [
        _ix("MFMPROJ_UK_1", ["VPROJCD"], unique=True),
    ]),
    ("MSTMEMBERS", "IMEMBERID", "MFMMEMBR_PK", True, [
        _ix("MFMMEMBR_UK_1", ["IUSERID", "IPROJID"], unique=True),
    ]),
    ("MSTLOGS", "ILOGID", "MFMLOG_PK", True, [
        _ix("MFMLOG_UK_1", ["IPROJID", "VLOGCD"], unique=True),
    ]),
    ("MSTLINKS", "ILINKID", "MFMLINK_PK", True, [
        _ix("IX_MSTLINKS_FMESH_1", ["IPROJID"]),
    ]),
    ("MSTNODES", "INODEID", "MFMNODE_PK", True, [
        _ix("MFMNODE_UK_1", ["IPROJID", "IPARENTID", "ILEVEL", "VKEY"], unique=True),
    ]),
    ("MSTVALUES", "IVALUEID", "MFMVALUE_PK", True, [
        _ix("MFMVALUE_UK_1", ["IPROJID", "VLIST", "VKEY"], unique=True),
    ]),
    ("TXNSCENARIOS", "ISCENID", "XFMSCEN_PK", True, [
        _ix("XFMSCEN_UK_1", ["IPROJID", "VKIND", "INUMBER"], unique=True),
        _ix("IX_TXNSCENARIOS_FMESH_1", ["IPROJID", "VKIND", "ISCENID"]),
        _ix("IX_TXNSCENARIOS_FMESH_2", ["IPROJID", "VKIND", "DUPDATED"]),
    ]),
    ("TXNISSUES", "IISSUEID", "XFMISSUE_PK", True, [
        _ix("XFMISSUE_UK_2", ["IPROJID", "VKIND", "INUMBER"], unique=True),
        _ix("IX_TXNISSUES_FMESH_1", ["IPROJID", "VKIND", "IISSUEID"]),
        _ix("IX_TXNISSUES_FMESH_2", ["IPROJID", "VKIND", "DUPDATED"]),
        _ix("IX_TXNISSUES_FMESH_3", ["IPROJID", "VISSUECD"]),
    ]),
    ("TXNFILES", "IFILEID", "XFMFILE_PK", True, [
        _ix("IX_TXNFILES_FMESH_1", ["IPROJID", "VKIND", "IROWID"]),
    ]),
    ("TXNBLOBS", "IFILEID", "XFMBLOB_PK", False, []),
    ("TXNTRASH", "ITRASHID", "XFMTRASH_PK", True, [
        _ix("IX_TXNTRASH_FMESH_1", ["IPROJID", "VTYPE"]),
    ]),
    ("TXNPHASES", "IPHASEID", "XFMPHASE_PK", True, [
        _ix("IX_TXNPHASES_FMESH_1", ["IPROJID", "DSTART"]),
    ]),
    ("TXNDAILY", "VDAYCD", "XFMDAILY_PK", False, [
        _ix("IX_TXNDAILY_FMESH_1", ["IPROJID", "DDAY"]),
    ]),
    ("TXNREPORTS", "IREPID", "XFMREPORT_PK", True, [
        _ix("XFMREPORT_UK_1", ["IPROJID", "VTYPE", "DFROM", "DTO", "IREV"], unique=True),
    ]),
    ("TXNREPIMGS", "IIMGID", "XFMREPIMG_PK", True, [
        _ix("IX_TXNREPIMGS_FMESH_1", ["IPROJID"]),
    ]),
    ("TXNNOTIFS", "INOTIFID", "XFMNOTIF_PK", True, [
        _ix("IX_TXNNOTIFS_FMESH_1", ["IUSERID", "DCREATED"]),
        _ix("IX_TXNNOTIFS_FMESH_2", ["VTYPE", "VKEY"]),
        _ix("IX_TXNNOTIFS_FMESH_3", ["IPROJID"]),
    ]),
    ("TXNEDITING", "VCLIENTID", "XFMEDITG_PK", False, [
        _ix("IX_TXNEDITING_FMESH_1", ["IPROJID", "DEXPIRES"]),
    ]),
    ("LOGEDITS", "IEDITID", "LFMEDIT_PK", True, [
        _ix("IX_LOGEDITS_FMESH_1", ["IPROJID", "IEDITID"]),
        _ix("IX_LOGEDITS_FMESH_2", ["IPROJID", "DLOGDT"]),
        _ix("IX_LOGEDITS_FMESH_3", ["IPROJID", "VITEMID", "IEDITID"]),
    ]),
    ("LOGAUDITS", "IAUDITID", "LFMAUDIT_PK", True, [
        _ix("IX_LOGAUDITS_FMESH_1", ["DLOGDT"]),
    ]),
    ("MSTCONFIGS", "VCONFCD", "MFMCONF_PK", False, []),
    ("MSTSEQS", "VSEQNM", "MFMSEQ_PK", False, []),
]


def _drop_old_indexes(pDb) -> None:
    """XFMISSUE_UK_1 hanya mengizinkan satu log issue per project; diganti XFMISSUE_UK_2."""
    vIssues = pDb[f"{sAPP}_TXNISSUES"]
    if "XFMISSUE_UK_1" in vIssues.index_information():
        vIssues.drop_index("XFMISSUE_UK_1")


def setup_collections(pDb) -> bool:
    bOk = True
    aExisting = set(pDb.list_collection_names())
    if f"{sAPP}_TXNISSUES" in aExisting:
        _drop_old_indexes(pDb)
    for sIdent, sPkField, sPkIndex, bUseSeq, aIndexes in aSCHEMA:
        sName = f"{sAPP}_{sIdent}"
        if sName in aExisting:
            print(f"  = sudah ada : {sName}")
        else:
            pDb.create_collection(sName)
            aExisting.add(sName)
            print(f"  + dibuat    : {sName}")
        try:
            pDb[sName].create_indexes([_ix(sPkIndex, [sPkField], unique=True), *aIndexes])
        except OperationFailure as vError:
            bOk = False
            print(f"  ! index {sName} GAGAL: {(vError.details or {}).get('errmsg', vError)}")
        if bUseSeq:
            pDb[sCOL_SEQS].update_one({"VSEQNM": f"SE_{sIdent}"}, {"$setOnInsert": {"ISEQVAL": 0}}, upsert=True)
            aExisting.add(sCOL_SEQS)
    return bOk


def main() -> int:
    pick_database()
    vCfg = get_settings()
    print(f"Database tujuan: {vCfg.MONGODB_DB} ({vCfg.APP_ENV})")
    try:
        vDb = get_db()
        vDb.command("ping")
        print("Koneksi        : OK\n")
        bOk = setup_collections(vDb)
        for sProject in migrate(vDb):
            print(f"  > data disesuaikan: {sProject}")
    except PyMongoError as vError:
        print(f"\nGAGAL terhubung ke MongoDB: {vError}")
        print("Cek MONGODB_URI di .env, password user database, dan Network Access di Atlas.")
        return 1
    bHasUser = vDb[sCOL_USERS].find_one({}) is not None
    sNext = "" if bHasUser else " Berikutnya: python -m scripts.create_admin"
    print(f"\nSelesai.{sNext}" if bOk else "\nSelesai dengan peringatan. Lihat baris bertanda !")
    return 0 if bOk else 1


if __name__ == "__main__":
    sys.exit(main())
