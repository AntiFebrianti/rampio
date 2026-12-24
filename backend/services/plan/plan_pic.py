# PIC di aktivitas Timeline: ikut dihitung dan ikut berganti nama bersama Master (dipakai services/master/value_service.py)
from collections import Counter

from core.database import sCOL_PHASES
from services.record.kinds import split_names


def count_pics(pDb, pProjectId: int) -> Counter:
    return Counter(s for v in pDb[sCOL_PHASES].find({"IPROJID": pProjectId}, {"AACTS": 1}) for a in v["AACTS"] for s in split_names(a["VPIC"]))


def rename_pic(pDb, pProjectId: int, pOld: str, pNew: str) -> None:
    for vPhase in pDb[sCOL_PHASES].find({"IPROJID": pProjectId}):
        for v in vPhase["AACTS"]:
            aNames = split_names(v["VPIC"])
            if pOld in aNames:
                sFixed = ", ".join(split_names(", ".join(pNew if s == pOld else s for s in aNames)))
                # Hanya field ini pada aktivitas ini, jadi perubahan lain yang masuk bersamaan tidak tertimpa
                pDb[sCOL_PHASES].update_one({"IPHASEID": vPhase["IPHASEID"], "AACTS": {"$elemMatch": {"IACTID": v["IACTID"], "VPIC": v["VPIC"]}}},
                                            {"$set": {"AACTS.$.VPIC": sFixed}, "$inc": {"IREV": 1}})
