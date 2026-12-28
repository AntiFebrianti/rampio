# =========================
# LAPORAN BERKALA (MYDFMESH_TXNREPORTS). Isinya dari Timeline dan Risk & Issue, ditambah tulisan tim.
#   IREV -1 = konsep, satu per jenis dan periode, terus bisa diubah
#   IREV 0  = terkirim pertama kali, IREV 1 dan seterusnya = perbaikan. Yang terkirim tidak pernah diubah lagi: gambarnya (BSLIDES) disimpan persis seperti yang dikirim.
# =========================
import json
import re
import zlib
from datetime import date, timedelta

from bson import Binary
from pymongo.errors import DuplicateKeyError

from core.database import sCOL_ISSUES, sCOL_LOGS, sCOL_PROJECTS, sCOL_REPORTS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc, to_wib, today
from services.plan import plan_daily
from services.plan.plan_service import get_plan
from services.project import edit_log
from services.record.kinds import kind_of, sRISK, values_of
from services.report import report_images

aTYPES = ("DAILY", "WEEKLY", "MONTHLY", "YEARLY", "CUSTOM")
nDRAFT = -1
nMAX_DAYS, nMAX_CONTENT, nMAX_SLIDES, nMAX_JSON = 800, 200_000, 120, 4_000_000
nWEDNESDAY = 2
_d = date.fromisoformat


# =========================
# DAFTAR & PENGATURAN
# =========================
def _res(v: dict) -> dict:
    return {"ReportId": v["IREPID"], "Type": v["VTYPE"], "From": v["DFROM"], "To": v["DTO"], "Rev": v["IREV"], "Name": v["VNAME"], "SentBy": v["VSENDER"], "SentAt": v["DSENT"]}


def overview(pDb, pProject: dict) -> dict:
    """Pengaturan, daftar yang sudah terkirim, dan pilihan terakhir (template, halaman, kutipan) untuk laporan berikutnya."""
    vWhere = {"IPROJID": pProject["IPROJID"]}
    aSent = [_res(v) for v in pDb[sCOL_REPORTS].find({**vWhere, "IREV": {"$gt": nDRAFT}}, {"BSLIDES": 0, "OCONTENT": 0}).sort("DSENT", -1)]
    vLast = next(iter(pDb[sCOL_REPORTS].find({**vWhere, "OCONTENT": {"$exists": True}}, {"OCONTENT": 1}).sort("DUPDATED", -1).limit(1)), None)
    vSet = pProject.get("OREPORT") or {}
    return {"Today": today(), "MeetingDay": vSet.get("IMEETDAY", nWEDNESDAY), "Images": report_images.current(pDb, pProject), "Templates": report_images.shown(pDb), "Sent": aSent,
            "LastOptions": vLast["OCONTENT"].get("Options") if vLast else None}


def save_meeting_day(pDb, pUser: dict, pProject: dict, pDay: int) -> dict:
    aDays = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    vSet = pProject.get("OREPORT") or {}
    nOld = vSet.get("IMEETDAY", nWEDNESDAY)
    vNew = {**vSet, "IMEETDAY": pDay}
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProject["IPROJID"]}, {"$set": {"OREPORT.IMEETDAY": pDay}})
    if nOld != pDay:
        edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Report", "Meeting Day", aDays[nOld], aDays[pDay])
    return overview(pDb, {**pProject, "OREPORT": vNew})


# =========================
# ISI OTOMATIS SATU PERIODE
# =========================
def _period(pType: str, pFrom: date, pTo: date) -> dict:
    if pType not in aTYPES or pTo < pFrom or (pTo - pFrom).days > nMAX_DAYS or not 2000 <= pFrom.year <= pTo.year <= 2100:
        raise AppError(422, "REP_PERIOD")
    return {"VTYPE": pType, "DFROM": pFrom.isoformat(), "DTO": pTo.isoformat()}


def _past(pPlan: dict, pRecord: dict) -> None:
    """Persen project dan fase diganti dengan catatan malam itu. Persen tiap aktivitas tidak dicatat, jadi tetap yang sekarang."""
    pPlan["Summary"].update(Progress=pRecord["Progress"], Planned=pRecord["Planned"])
    vGroups: dict[str, list] = {}
    for p in pPlan["Phases"]:
        nDone = pRecord["Phases"].get(p["PhaseId"], p["Progress"])
        if nDone != p["Progress"]:
            sToday = pPlan["Today"]
            p.update(Progress=nDone, Status="DONE" if nDone >= 100 else "LATE" if p["End"] < sToday else "PROGRESS" if nDone or p["Start"] <= sToday else "UPCOMING")
        vGroups.setdefault(p["Group"], []).append(p)
    for g in pPlan["Groups"]:
        a = vGroups[g["Name"]]
        nDone = sum(p["Progress"] * max(1, p["Days"]) for p in a) // sum(max(1, p["Days"]) for p in a)
        g.update(Progress=nDone, Status="DONE" if nDone >= 100 else "LATE" if any(p["Status"] == "LATE" for p in a) else "PROGRESS" if nDone or g["Start"] <= pPlan["Today"] else "UPCOMING")
    pPlan["Summary"]["Current"] = [p["Name"] for p in pPlan["Phases"] if p["Status"] in ("PROGRESS", "LATE")]


def _risks(pDb, pProject: dict, pFrom: str, pTo: str) -> list[dict]:
    """Yang masih terbuka di periode ini, dan yang ditutup di periode ini. Yang ditutup sebelumnya tidak tampil lagi; yang baru ditutup sesudahnya masih terbuka saat itu.
    Field yang disembunyikan di pengaturan log tidak ikut."""
    vLog = pDb[sCOL_LOGS].find_one({"IPROJID": pProject["IPROJID"], "VTYPE": sRISK})
    if not vLog:
        return []
    vKind, aOut = kind_of(vLog), []
    for v in pDb[sCOL_ISSUES].find({"IPROJID": pProject["IPROJID"], "VKIND": vLog["VLOGCD"], "BACTIVE": "Y"}).sort("INUMBER", 1):
        vRow = {s: "" if s in vKind.aHidden else x for s, x in values_of(vKind, v).items()}
        sEnd = v.get("VENDDT") or to_wib(v["DUPDATED"]).date().isoformat() if vRow["Status"] == "CLOSED" else ""
        if sEnd > pTo:
            vRow["Status"], sEnd = "OPEN", ""
        if (vRow["RaisedDate"] or "0") <= pTo and (not sEnd or sEnd >= pFrom):
            aOut.append({"Id": v["VISSUECD"], **{s: vRow[s] for s in ("RiskType", "Title", "Description", "AssignedParty", "RaisedParty", "RaisedDate", "TargetDate", "Impact", "Solution",
                                                                      "Priority", "Status", "PicSolving", "Remarks")}, "EndDate": sEnd})
    return aOut


def build(pDb, pProject: dict, pType: str, pFrom: date, pTo: date) -> dict:
    vKey, sToday = _period(pType, pFrom, pTo), today()
    vWhere = {"IPROJID": pProject["IPROJID"], **vKey}
    # Keadaan pada pagi setelah periode berakhir. Periodenya masih berjalan, atau catatan malam itu tidak ada: keadaan hari ini,
    # supaya persen dan rencananya selalu dari hari yang sama
    sNext = (pTo + timedelta(days=1)).isoformat()
    vRecord = plan_daily.progress_at(pDb, pProject["IPROJID"], vKey["DTO"]) if sNext < sToday else None
    bNone = sNext < sToday and not vRecord
    sDay = sNext if vRecord else sToday
    vPlan = get_plan(pDb, pProject, sDay)
    vBefore = plan_daily.progress_at(pDb, pProject["IPROJID"], (pFrom - timedelta(days=1)).isoformat())
    vPlan["Today"] = sDay
    if vRecord and vPlan["Phases"]:
        _past(vPlan, vRecord)
    vDraft = pDb[sCOL_REPORTS].find_one({**vWhere, "IREV": nDRAFT})
    aSent = list(pDb[sCOL_REPORTS].find({**vWhere, "IREV": {"$gt": nDRAFT}}, {"BSLIDES": 0, "OCONTENT": 0}).sort("IREV", 1))
    return {"Type": pType, "From": vKey["DFROM"], "To": vKey["DTO"], "Plan": vPlan, "Before": vBefore["Progress"] if vBefore else None, "BeforeDay": vBefore["Day"] if vBefore else "",
            "RecordDay": vRecord["Day"] if vRecord else "", "NoRecord": bNone, "FirstRecord": plan_daily.first_day(pDb, pProject["IPROJID"]) if bNone else "", "Risks": _risks(pDb, pProject, vKey["DFROM"], vKey["DTO"]),
            "Content": vDraft["OCONTENT"] if vDraft else None, "Ver": vDraft["IVER"] if vDraft else 0, "DraftBy": vDraft["VEDITOR"] if vDraft else "", "Sent": [_res(v) for v in aSent], "SentTemplates": _sent_templates(pDb, vWhere)}


# =========================
# KONSEP & TERKIRIM (Edit ke atas)
# =========================
def _clean_content(pContent: dict) -> dict:
    if len(json.dumps(pContent)) > nMAX_CONTENT:
        raise AppError(422, "REP_SLIDES")
    if pContent.get("Rag") and not str(pContent.get("RagReason") or "").strip():
        raise AppError(422, "REP_REASON")
    return pContent


def _check_template(pDb, pWhere: dict, pContent: dict) -> None:
    """Template yang disembunyikan Admin hanya boleh untuk memperbaiki laporan terkirim yang memang memakainya."""
    sTemplate = (pContent.get("Options") or {}).get("Template") if isinstance(pContent.get("Options"), dict) else None
    if sTemplate and sTemplate not in report_images.shown(pDb) and sTemplate not in _sent_templates(pDb, pWhere):
        raise AppError(409, "REP_TEMPLATE")


def _sent_templates(pDb, pWhere: dict) -> list[str]:
    aRows = pDb[sCOL_REPORTS].find({**pWhere, "IREV": {"$gt": nDRAFT}}, {"OCONTENT.Options.Template": 1})
    return sorted({s for v in aRows if (s := ((v.get("OCONTENT") or {}).get("Options") or {}).get("Template")) in report_images.aTEMPLATES})


def save_draft(pDb, pUser: dict, pProject: dict, pType: str, pFrom: date, pTo: date, pContent: dict, pVer: int) -> dict:
    vKey = {"IPROJID": pProject["IPROJID"], **_period(pType, pFrom, pTo), "IREV": nDRAFT}
    if len(json.dumps(pContent)) > nMAX_CONTENT:
        raise AppError(422, "REP_SLIDES")
    _check_template(pDb, {s: v for s, v in vKey.items() if s != "IREV"}, pContent)
    vSet = {"OCONTENT": pContent, "IVER": pVer + 1, "IEDITOR": pUser["IUSERID"], "VEDITOR": pUser["VDISPNAME"], "DUPDATED": now_utc()}
    if pVer:
        if not pDb[sCOL_REPORTS].update_one({**vKey, "IVER": pVer}, {"$set": vSet}).matched_count:
            raise AppError(409, "REP_CHANGED")
    else:
        if pDb[sCOL_REPORTS].find_one(vKey, {"_id": 1}):
            raise AppError(409, "REP_CHANGED")
        try:
            pDb[sCOL_REPORTS].insert_one({"IREPID": next_seq(pDb, "SE_TXNREPORTS"), **vKey, **vSet})
        except DuplicateKeyError as vError:  # dua orang mulai bersamaan
            raise AppError(409, "REP_CHANGED") from vError
    return {"Ver": pVer + 1}


_reCOLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_aKINDS = ("rect", "diamond", "line", "text", "para", "path", "image")


def _shape(v) -> bool:
    """Hanya bentuk yang dikenal, dengan isi angka, teks pendek, atau daftar. Yang tersimpan digambar lagi di layar orang lain."""
    if not isinstance(v, dict) or v.get("sKind") not in _aKINDS or len(v) > 20:
        return False
    if any(s in v and not (isinstance(v[s], str) and _reCOLOR.match(v[s])) for s in ("fill", "color", "stroke")):
        return False
    if v["sKind"] == "image" and not isinstance(v.get("iImage"), int):
        return False
    fnPlain = lambda x: x is None or isinstance(x, (bool, int, float)) or (isinstance(x, str) and len(x) <= 1000)
    return all(fnPlain(x) or (isinstance(x, list) and len(x) <= 200 and all(fnPlain(y) or (isinstance(y, list) and len(y) <= 8 and all(map(fnPlain, y))) for y in x)) for x in v.values())


def _pack(pSlides: list) -> tuple[Binary, list[int]]:
    if not 1 <= len(pSlides) <= nMAX_SLIDES or not all(isinstance(a, list) and len(a) <= 3000 and all(map(_shape, a)) for a in pSlides):
        raise AppError(422, "REP_SLIDES")
    aText = json.dumps(pSlides, separators=(",", ":")).encode()
    if len(aText) > nMAX_JSON:
        raise AppError(422, "REP_SLIDES")
    return Binary(zlib.compress(aText, 6)), sorted({v["iImage"] for a in pSlides for v in a if v["sKind"] == "image"})


def send(pDb, pUser: dict, pProject: dict, pType: str, pFrom: date, pTo: date, pContent: dict, pSlides: list, pName: str, pRev: int) -> dict:
    """pRev = nomor revisi yang tertulis di laporannya. Berbeda dengan urutan di database berarti orang lain baru saja mengirim periode yang sama."""
    vKey, pContent = {"IPROJID": pProject["IPROJID"], **_period(pType, pFrom, pTo)}, _clean_content(pContent)
    _check_template(pDb, vKey, pContent)
    aData, aImages = _pack(pSlides)
    report_images.check(pDb, pProject, aImages)
    sName = " ".join(re.sub(r"[^\w .-]", "", pName).split())[:120]
    if not sName or pRev != pDb[sCOL_REPORTS].count_documents({**vKey, "IREV": {"$gt": nDRAFT}}):
        raise AppError(409, "REP_CHANGED")
    dNow = now_utc()
    try:
        pDb[sCOL_REPORTS].insert_one({"IREPID": next_seq(pDb, "SE_TXNREPORTS"), **vKey, "IREV": pRev, "VNAME": sName, "OCONTENT": pContent, "BSLIDES": aData, "AIMAGES": aImages,
                                      "ISENDER": pUser["IUSERID"], "VSENDER": pUser["VDISPNAME"], "DSENT": dNow, "DUPDATED": dNow})
    except DuplicateKeyError as vError:
        raise AppError(409, "REP_CHANGED") from vError
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, "Report", "Sent", "", sName)
    return overview(pDb, pProject)


def read_sent(pDb, pProject: dict, pReportId: int) -> dict:
    v = pDb[sCOL_REPORTS].find_one({"IREPID": pReportId, "IPROJID": pProject["IPROJID"], "IREV": {"$gt": nDRAFT}})
    if not v:
        raise AppError(404, "REP_MISSING")
    return {**_res(v), "Slides": json.loads(zlib.decompress(v["BSLIDES"])), "Images": v["AIMAGES"]}
