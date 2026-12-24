# =========================
# IMPORT DARI EXCEL. Selalu diperiksa dulu (check), baru disimpan (save) dengan pemeriksaan yang sama persis.
# - Tanpa ID        : data baru. Judul yang sudah ada dianggap DUPLICATE, dan dilewati kecuali dicentang.
# - ID project ini  : memperbarui data. Sel kosong diabaikan, jadi import tidak pernah mengosongkan isi.
# - Diubah di website setelah file diexport: CONFLICT, dilewati kecuali dicentang.
# =========================
import re
from collections import Counter

from core.audit import write_audit
from core.errors import AppError
from core.i18n import tr
from services.excel.columns import sID, sSTAMP
from services.excel.values import split_status, tidy
from services.master.preview import Preview
from services.master.value_service import learn
from services.plan.plan_logs import check_open
from services.record import date_rules, link_service
from services.record.flow import apply_flow
from services.record.kinds import aLEVELS, Kind, values_of
from services.record.record_service import clean_one, insert, store


aSTATUS_KEYS = ("Status", "RetestStatus")
aSTATUS_MORE = ("IN PROGRESS", "DONE", "REOPENED")  # di log tes dibaca sebagai FAILED + Retest Status


def choices_of(pKind: Kind, pKey: str) -> tuple[str, ...]:
    return (*pKind.vChoices[pKey], *(aSTATUS_MORE if pKind.bTest and pKey == "Status" else ()))


def _values(pKind: Kind, pCells: dict[str, str], pPairs: dict[str, dict[str, str]], pSeen: dict) -> tuple[dict, list[str], list[str]]:
    """(nilai yang terisi, error, catatan). pPairs = pasangan nilai yang dipilih user: {"Priority": {"Major": "High"}}. '' = kosongkan.
    pSeen mengumpulkan nilai Excel yang perlu dilihat user: {(field, tulisan di Excel): [jumlah, nilai website | None]}"""
    vOut, aErrors, aNotes = {}, [], []
    for sKey, sText in pCells.items():
        if sKey in (sID, sSTAMP):
            continue
        vField = pKind.vFields.get(sKey)
        if not vField:
            raise AppError(422, "INVALID_REQUEST")
        sRaw = " ".join(sText.split())
        bPaired = sRaw in pPairs.get(sKey, {})
        sValue = tidy(pKind, sKey, pPairs[sKey][sRaw] if bPaired else sText)
        if sRaw and sKey in pKind.vChoices:
            bKnown = not sValue or sValue in choices_of(pKind, sKey)
            # Status selalu ditanyakan: "CLOSED" di Excel biasanya berarti selesai, sedangkan di website berarti tidak dikerjakan
            if sKey in aSTATUS_KEYS or bPaired or not bKnown:
                pSeen.setdefault((sKey, sRaw), [0, sValue if bKnown else None])[0] += 1
        if sValue:
            vOut[sKey] = sValue
    if split_status(pKind, vOut):
        aNotes.append(tr("IMP_STATUS", s=vOut["RetestStatus"]))
    for sKey, sText in list(vOut.items()):
        vField = pKind.vFields[sKey]
        sValue = clean_one(vField.sType, sText)
        if sValue is None:
            aErrors.append(f"{tr(f'{vField.sType}_INVALID', s=vField.sLabel)}: \"{sText[:60]}\"")
        elif len(sValue) > vField.nMax:
            aErrors.append(tr("REC_LONG", s=vField.sLabel, n=vField.nMax))
        elif sKey in pKind.vChoices and sValue not in pKind.vChoices[sKey]:
            aErrors.append(tr("IMP_CHOICE", s=vField.sLabel, v=sValue[:60]))
        else:
            vOut[sKey] = sValue
    return vOut, aErrors, aNotes


aSAME = ("Title", "Application", "Module")
aSAME_FILE = (*aSAME, "Section", "Tab", "Description", "Steps", "Expected", "Actual")


def _key(pValues: dict, pKeys: tuple[str, ...] = aSAME) -> tuple[str, ...]:
    return tuple(" ".join((pValues.get(s) or "").split()).casefold() for s in pKeys)


class _Plan:
    """Memeriksa semua baris terhadap isi log saat ini. Tidak menulis apa pun."""

    def __init__(self, pDb, pProject: dict, pLog: dict, pKind: Kind, pDefaults: dict[str, str], pPairs: dict):
        self.pKind, self.vPairs, self.vSeen, self.vMissing = pKind, pPairs, {}, Counter()
        self.vDefaults = pDefaults
        aRows = list(pDb[pKind.sCol].find({"IPROJID": pProject["IPROJID"], "VKIND": pKind.sKind, "BACTIVE": "Y"}))
        self.vById = {v[pKind.sCodeDb]: v for v in aRows}
        self.vTitles = {_key(values_of(pKind, v)): v[pKind.sCodeDb] for v in aRows}
        self.reOwn = re.compile(rf"^{re.escape(pProject['VPROJCD'])}-{re.escape(pKind.sKind)}-\d+$")
        self.aSources = {v["Id"] for v in link_service.list_sources(pDb, pProject, pLog)} if "SourceId" in pKind.vFields else set()
        self.aIssues = {v["Id"] for v in link_service.list_issues(pDb, pProject)}
        self.aSeen: set[str] = set()
        self.vInFile: dict[tuple, int] = {}

    def _links(self, pValues: dict, pSelf: str) -> list[str]:
        aErrors = []
        for sKey, aAllowed in (("SourceId", self.aSources), ("DuplicateOf", self.aIssues - {pSelf})):
            if pValues.get(sKey):
                pValues[sKey] = pValues[sKey].upper()
                if pValues[sKey] not in aAllowed:
                    aErrors.append(tr("IMP_LINK", s=self.pKind.vFields[sKey].sLabel, v=pValues[sKey]))
        return aErrors

    def _finish(self, pNow: dict, pAll: dict, pErrors: list[str], pNotes: list[str], pRounds: list[dict]) -> tuple[dict, dict | None]:
        """Field wajib yang kosong = error. Wajib bersyarat hanya catatan, karena data lama sering belum lengkap."""
        vKind = self.pKind
        aEmpty = [s for s in vKind.aRequired if not pAll.get(s)]
        if pAll.get("Tab") and not pAll.get("Module") and "Module" not in aEmpty:
            aEmpty.append("Module")
        if aEmpty:
            self.vMissing.update(aEmpty)
            pErrors.append(tr("REC_REQUIRED", s=", ".join(vKind.vFields[s].sLabel for s in aEmpty)))
        if pErrors:
            return {}, None
        if vKind.bTest and pAll["RetestStatus"] and pAll["Status"] != "FAILED":
            pNotes.append(tr("IMP_RETEST", s=pAll["RetestStatus"]))
        tFlow = apply_flow(vKind, pNow, pAll, "", False)
        pErrors += dict.fromkeys(sText for _, sText in date_rules.problems(vKind, pNow, pAll, pRounds))
        aLater = [vKind.vFields[s].sLabel for s, fnNeed in vKind.vNeeds.items() if not pAll.get(s) and fnNeed(pAll)]
        if aLater:
            pNotes.append(tr("IMP_LATER", s=", ".join(aLater)))
        return tFlow

    def row(self, pNo: int, pCells: dict[str, str]) -> dict:
        vKind = self.pKind
        vValues, aErrors, aNotes = _values(vKind, pCells, self.vPairs, self.vSeen)
        sId, sStamp = " ".join(pCells.get(sID, "").split()).upper(), pCells.get(sSTAMP, "").strip()
        vRow = self.vById.get(sId)
        sState, aChanges, vNow = "NEW", [], dict.fromkeys(vKind.vFields, "")
        if vRow:
            vNow = values_of(vKind, vRow)
            sState = "UPDATE"
            if sId in self.aSeen:
                aErrors.append(tr("IMP_TWICE", s=sId))
            self.aSeen.add(sId)
        elif self.reOwn.match(sId):
            aErrors.append(tr("IMP_GONE", s=sId))
        else:
            vValues = {**{s: v for s, v in self.vDefaults.items() if v}, **vValues}
            if sId:
                aNotes.append(tr("IMP_OLDID", s=sId[:30]))
        aErrors += self._links({s: v for s, v in vValues.items() if v != vNow[s]}, sId)
        for sKey in ("SourceId", "DuplicateOf"):
            if sKey in vValues:
                vValues[sKey] = vValues[sKey].upper()
        vAll = {**vNow, **vValues}
        if vRow and vAll == vNow and not aErrors:
            return {"No": pNo, "State": "SAME", "Id": sId, "Title": vNow["Title"], "Errors": [], "Notes": [], "Changes": []}
        vAll["Status"] = vAll["Status"] or "OPEN"
        vExtra, vRound = self._finish(vNow, vAll, aErrors, aNotes, (vRow or {}).get("AROUNDS") or [])
        if aErrors:
            return self._bad(pNo, sId, vAll, aErrors)
        if vRow:
            aChanges = [{"Field": vKind.vFields[s].sLabel, "Old": vNow[s][:200], "New": vAll[s][:200]} for s in vKind.vFields if vAll[s] != vNow[s]]
            if sStamp != vRow["DUPDATED"].isoformat():
                sState = "CONFLICT"
                aNotes.insert(0, tr("IMP_NEWER" if sStamp else "IMP_NOSTAMP"))
        else:
            # Terhadap website cukup judulnya. Di dalam satu file, isinya juga harus sama: satu skenario bisa punya beberapa masalah.
            nTwin = self.vInFile.setdefault(_key(vAll, aSAME_FILE), pNo)
            if sSame := self.vTitles.get(_key(vAll)):
                sState = "DUPLICATE"
                aNotes.insert(0, tr("IMP_SAME", s=sSame))
            elif nTwin != pNo:
                sState = "DUPLICATE"
                aNotes.insert(0, tr("IMP_TWIN", n=nTwin))
        return {"No": pNo, "State": sState, "Id": sId if vRow else "", "Title": vAll["Title"], "Errors": [], "Notes": aNotes, "Changes": aChanges,
                "tWork": (vRow, vNow, vAll, vExtra, vRound)}

    @staticmethod
    def _bad(pNo: int, pId: str, pValues: dict, pErrors: list[str]) -> dict:
        return {"No": pNo, "State": "ERROR", "Id": pId, "Title": pValues.get("Title") or "", "Errors": pErrors, "Notes": [], "Changes": []}


def _run(pDb, pProject: dict, pLog: dict, pKind: Kind, pRows: list[dict], pDefaults: dict[str, str], pPairs: dict) -> tuple[list[dict], _Plan]:
    vDefaults, aErrors, _ = _values(pKind, pDefaults, {}, {})
    if aErrors:
        raise AppError(422, "IMP_DEFAULT", s="; ".join(aErrors))
    vPlan = _Plan(pDb, pProject, pLog, pKind, vDefaults, pPairs)
    return [vPlan.row(v["No"], v["Cells"]) for v in pRows], vPlan


def check(pDb, pProject: dict, pLog: dict, pKind: Kind, pRows: list[dict], pDefaults: dict[str, str], pPairs: dict) -> dict:
    aRows, vPlan = _run(pDb, pProject, pLog, pKind, pRows, pDefaults, pPairs)
    vPreview = Preview(pDb, pProject["IPROJID"], pKind)
    for v in aRows:
        if v["State"] in ("NEW", "UPDATE"):
            vPreview.add(v["tWork"][2])
        v.pop("tWork", None)
    return {"Rows": aRows, "Added": vPreview.aAdded, "Missing": [{"Key": s, "Count": n} for s, n in vPlan.vMissing.most_common()], "Values": [
        {"Key": s, "Label": pKind.vFields[s].sLabel, "Value": sRaw, "Count": n, "To": sTo, "Choices": choices_of(pKind, s), "Required": s in pKind.aRequired}
        for (s, sRaw), (n, sTo) in sorted(vPlan.vSeen.items(), key=lambda x: (x[1][1] is not None, -x[1][0]))[:60]]}


def _learn(pDb, pProjectId: int, pValues: dict, pKind: Kind, pCache: dict) -> None:
    """Sama dengan learn() di form, tetapi kombinasi yang sudah pernah dilihat tidak ditanyakan lagi ke database."""
    for aKeys in (aLEVELS, *((s,) for s in pKind.vLists)):
        tKey = (aKeys, tuple(pValues.get(s) or "" for s in aKeys))
        if tKey not in pCache:
            vPart = dict(zip(*tKey))
            learn(pDb, pProjectId, vPart, pKind)
            pCache[tKey] = vPart
        pValues.update(pCache[tKey])


def save(pDb, pUser: dict, pProject: dict, pLog: dict, pKind: Kind, pRows: list[dict], pDefaults: dict[str, str], pPairs: dict,
         pForce: list[int]) -> dict:
    """pForce = nomor baris CONFLICT / DUPLICATE yang dicentang user. Baris bermasalah dilewati dan dilaporkan."""
    aNew, nUpdated, aSkipped, vCache = [], 0, [], {}
    fnTaken = lambda v: v["State"] in ("NEW", "UPDATE") or v["No"] in pForce and v["State"] in ("CONFLICT", "DUPLICATE")
    aRows = _run(pDb, pProject, pLog, pKind, pRows, pDefaults, pPairs)[0]
    if any(fnTaken(v) and not v["tWork"][0] for v in aRows):
        check_open(pDb, pProject, pKind.sKind)  # ditolak sebelum ada yang tersimpan, bukan setengah jalan
    for v in aRows:
        if not fnTaken(v):
            if v["State"] != "SAME":
                aSkipped.append({"No": v["No"], "State": v["State"], "Title": v["Title"], "Errors": v["Errors"] or v["Notes"]})
            continue
        vRow, vNow, vAll, vExtra, vRound = v["tWork"]
        _learn(pDb, pProject["IPROJID"], vAll, pKind, vCache)
        if not vRow:
            aNew.append((vAll, vExtra))
            continue
        try:
            store(pDb, pUser, pProject, pKind, vRow, vNow, vAll, vExtra, vRound, "IMPORT")
            nUpdated += 1
        except AppError as vError:  # diubah orang lain tepat di saat yang sama
            aSkipped.append({"No": v["No"], "State": "CONFLICT", "Title": v["Title"], "Errors": [tr(vError.sCode, **vError.vArgs)]})
    if aNew:
        insert(pDb, pUser, pProject, pKind, aNew, "IMPORT")
    write_audit(pDb, pUser["IUSERID"], "IMPORTED", "PROJECT", pProject["IPROJID"], {"Log": pKind.sKind, "New": len(aNew), "Updated": nUpdated, "Skipped": len(aSkipped)})
    return {"New": len(aNew), "Updated": nUpdated, "Skipped": aSkipped}
