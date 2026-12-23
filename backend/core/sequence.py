# =========================
# SEQUENCE (SE_xxx), disimpan di MYDFMESH_MSTSEQS: { VSEQNM: "SE_MSTUSERS", ISEQVAL: 5 }
# =========================
from pymongo import ReturnDocument
from pymongo.database import Database

from core.database import sCOL_SEQS


def next_seq(pDb: Database, pSeqName: str, pCount: int = 1) -> int:
    """Mengambil pCount nomor sekaligus dan mengembalikan nomor PERTAMA-nya."""
    # Atomik: aman walaupun dua request mengambil nomor bersamaan
    vDoc = pDb[sCOL_SEQS].find_one_and_update(
        {"VSEQNM": pSeqName},
        {"$inc": {"ISEQVAL": pCount}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(vDoc["ISEQVAL"]) - pCount + 1
