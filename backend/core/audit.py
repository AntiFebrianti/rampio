# =========================
# AUDIT LOG (MYDFMESH_LOGAUDITS): kejadian akun & keamanan, hanya ditambah, tidak pernah diubah.
# Riwayat isi project ada di MYDFMESH_LOGEDITS (services/project/edit_log.py).
# =========================
import json

from core.database import sCOL_AUDITS
from core.sequence import next_seq
from core.timeutil import now_utc


def write_audit(pDb, pActorId: int | None, pAction: str, pEntity: str, pEntityId=None, pDetail=None) -> None:
    pDb[sCOL_AUDITS].insert_one({
        "IAUDITID": next_seq(pDb, "SE_LOGAUDITS"),
        "DLOGDT": now_utc(),
        "IACTORID": pActorId,
        "VACTION": pAction,
        "VENTITY": pEntity,
        "IENTITYID": pEntityId,
        "VDETAIL": json.dumps(pDetail, default=str) if pDetail is not None else None,
    })
