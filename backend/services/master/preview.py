# =========================
# NILAI BARU YANG AKAN MASUK MASTER bila data ini disimpan. Hanya membaca, dipakai pratinjau import.
# =========================
from core.database import sCOL_NODES, sCOL_VALUES
from services.master.node_service import key_of
from services.master.value_service import near, vLABELS
from services.record.kinds import aLEVELS, Kind, split_names


class Preview:
    def __init__(self, pDb, pProjectId: int, pKind: Kind):
        self.pKind, self.aAdded = pKind, []
        self.vNodes: dict[tuple, dict] = {}  # {(induk, level): {kunci: (id, nama)}}
        for v in pDb[sCOL_NODES].find({"IPROJID": pProjectId}):
            self.vNodes.setdefault((v["IPARENTID"], v["ILEVEL"]), {})[v["VKEY"]] = (v["INODEID"], v["VNAME"])
        self.vValues: dict[str, dict[str, str]] = {}
        for v in pDb[sCOL_VALUES].find({"IPROJID": pProjectId}):
            self.vValues.setdefault(v["VLIST"], {})[v["VKEY"]] = v["VVALUE"]

    def _new(self, pLabel: str, pName: str, pOthers) -> None:
        self.aAdded.append({"Label": pLabel, "Value": pName, "Near": near(pName, list(pOthers))})

    def add(self, pValues: dict) -> None:
        vParent = 0
        for nLevel, sLevel in enumerate(aLEVELS):
            if not (sName := pValues.get(sLevel) or ""):
                continue
            vSame = self.vNodes.setdefault((vParent, nLevel), {})
            if key_of(sName) not in vSame:
                self._new(sLevel, sName, (v[1] for v in vSame.values()))
                vSame[key_of(sName)] = (("NEW", vParent, nLevel, key_of(sName)), sName)
            vParent = vSame[key_of(sName)][0]
        for sKey, sList in self.pKind.vLists.items():
            for sName in split_names(pValues.get(sKey) or "") if self.pKind.vFields[sKey].sType == "MULTI" else [pValues.get(sKey) or ""]:
                vSame = self.vValues.setdefault(sList, {})
                if sName and key_of(sName) not in vSame:
                    self._new(vLABELS[sList], sName, vSame.values())
                    vSame[key_of(sName)] = sName
