# =========================
# NOTIFIKASI (MYDFMESH_TXNNOTIFS). Satu baris untuk satu penerima, kalimatnya disusun browser menurut bahasanya.
#   Admin      : RESET (lupa password), REGISTER (menunggu persetujuan), STORAGE (ruang hampir penuh)
#   Edit ke atas: NEW (data baru di log issue dan Risk & Issue), FAILED (skenario gagal, oleh siapa pun), REOPEN (yang sudah selesai dibuka lagi), DUE (lewat Due Date), LATE (fase tes lewat, belum dikonfirmasi)
# Kejadian yang sama digabung selama belum dibaca, supaya import 100 baris tidak menjadi 100 notifikasi.
# Gagal membuat notifikasi tidak pernah menggagalkan pekerjaan utamanya.
# =========================
import logging
from datetime import date, timedelta

from core.auth_deps import member_access
from core.database import sCOL_ISSUES, sCOL_LOGS, sCOL_MEMBERS, sCOL_NOTIFS, sCOL_PHASES, sCOL_PROJECTS, sCOL_USERS
from core.parallel import together
from core.sequence import next_seq
from core.settings import sAPP
from core.timeutil import now_utc, today
from services.plan import plan_calc, plan_logs
from services.plan.workdays import Calendar
from services.record.kinds import Kind, sRISK

vLog = logging.getLogger("mydfmesh")
nKEEP_DAYS = 30
nJOIN_HOURS = 12  # kejadian yang sama setelah ini menjadi notifikasi baru
nNONE = 0  # tidak terikat project


# =========================
# MENGIRIM
# =========================
def _admins(pDb) -> list[int]:
    return [v["IUSERID"] for v in pDb[sCOL_USERS].find({"VROLE": "ADMIN", "VSTATUS": "ACTIVE", "BACTIVE": "Y"}, {"IUSERID": 1})]


def _team(pDb, pProjectId: int) -> list[int]:
    """Admin, dan anggota yang boleh mengisi. View dan client tidak mendapat notifikasi."""
    aAdmins, aMembers = together(lambda: _admins(pDb), lambda: list(pDb[sCOL_MEMBERS].find({"IPROJID": pProjectId, "BACTIVE": "Y"})))
    return sorted({*aAdmins, *(v["IUSERID"] for v in aMembers if member_access(v) in ("EDIT", "MANAGE"))})


def _send(pDb, pUsers: list[int], pType: str, pKey: str, pArgs: dict, pProjectId: int = nNONE, pCount: int = 1, pOnce: bool = False) -> None:
    """pOnce: kunci yang sama tidak pernah dikirim dua kali, juga setelah dibaca (untuk pekerjaan harian)."""
    dNow = now_utc()
    vSame = {"VTYPE": pType, "VKEY": pKey}
    aHave = {v["IUSERID"]: v for v in pDb[sCOL_NOTIFS].find({**vSame, "IUSERID": {"$in": pUsers}, **({} if pOnce else {"BREAD": False, "DCREATED": {"$gt": dNow - timedelta(hours=nJOIN_HOURS)}})})}
    if aHave and not pOnce:
        pDb[sCOL_NOTIFS].update_many({"INOTIFID": {"$in": [v["INOTIFID"] for v in aHave.values()]}}, {"$set": {"OARGS": pArgs, "DCREATED": dNow}, "$inc": {"ICOUNT": pCount}})
    aNew = [i for i in pUsers if i not in aHave]
    if aNew:
        iFirst = next_seq(pDb, "SE_TXNNOTIFS", len(aNew))
        pDb[sCOL_NOTIFS].insert_many([{"INOTIFID": iFirst + n, "IUSERID": i, "IPROJID": pProjectId, **vSame, "OARGS": pArgs, "ICOUNT": pCount, "BREAD": False, "DCREATED": dNow}
                                      for n, i in enumerate(aNew)])


def _safe(fnWork) -> None:
    try:
        fnWork()
    except Exception as vError:  # noqa: BLE001 - datanya sudah tersimpan, jadi user tidak boleh melihat error
        vLog.error(f"{sAPP} | Notifikasi | {type(vError).__name__}: {vError}")


def user_event(pDb, pType: str, pUser: dict) -> None:
    """RESET atau REGISTER, untuk semua Admin selain orangnya sendiri."""
    _safe(lambda: _send(pDb, [i for i in _admins(pDb) if i != pUser["IUSERID"]], pType, str(pUser["IUSERID"]), {"User": pUser["VDISPNAME"], "UserId": pUser["IUSERID"]}, pCount=0))


def resolve(pDb, pType: str, pUserId: int) -> None:
    """Sudah ditangani satu Admin: hilang dari daftar belum dibaca Admin lain."""
    _safe(lambda: pDb[sCOL_NOTIFS].update_many({"VTYPE": pType, "VKEY": str(pUserId), "BREAD": False}, {"$set": {"BREAD": True}}))


def _row_event(pDb, pUser: dict, pProject: dict, pKind: Kind, pType: str, pId: str, pTitle: str, pCount: int) -> None:
    aTo = [i for i in _team(pDb, pProject["IPROJID"]) if i != pUser["IUSERID"]]
    if aTo:
        _send(pDb, aTo, pType, f"{pProject['IPROJID']}-{pKind.sKind}-{pUser['IUSERID']}-{pUser['VDISPNAME']}",
              {"User": pUser["VDISPNAME"], "Log": pKind.sKind, "Id": pId, "Title": pTitle[:200]}, pProject["IPROJID"], pCount)


def rows_added(pDb, pUser: dict, pProject: dict, pKind: Kind, pDocs: list[dict]) -> None:
    """Skenario tes hanya dihitung bila langsung FAILED: tim menulisnya puluhan sekaligus, dan sisanya tidak perlu ditindaklanjuti."""
    aTell = [v for v in pDocs if v["VSTATUS"] == "FAILED"] if pKind.bTest else pDocs
    if aTell:
        _safe(lambda: _row_event(pDb, pUser, pProject, pKind, "FAILED" if pKind.bTest else "NEW", aTell[-1][pKind.sCodeDb], aTell[-1]["VTITLE"], len(aTell)))


def event_of(pKind: Kind, pNow: dict, pAll: dict) -> str:
    """FAILED = skenario baru saja gagal. REOPEN = yang sudah dianggap selesai ternyata belum. Kosong = tidak perlu dikabarkan."""
    sOld, sNew = pNow.get("Status") or "", pAll["Status"]
    if pKind.sType == sRISK:
        return "REOPEN" if sOld == "CLOSED" and sNew != "CLOSED" else ""
    if pKind.bTest:
        if sNew == "FAILED" and sOld != "FAILED":
            return "FAILED"
        return "REOPEN" if pAll["RetestStatus"] == "REOPENED" and pNow.get("RetestStatus") != "REOPENED" else ""
    return "REOPEN" if sNew == "REOPENED" and sOld != "REOPENED" else ""


def row_changed(pDb, pUser: dict, pProject: dict, pKind: Kind, pRow: dict, pNow: dict, pAll: dict) -> None:
    sEvent = event_of(pKind, pNow, pAll)
    if sEvent:
        _safe(lambda: _row_event(pDb, pUser, pProject, pKind, sEvent, pRow[pKind.sCodeDb], pAll["Title"], 1))


# =========================
# HARIAN (routers/cron.py). Kuncinya memuat tanggal, jadi aman dipanggil berkali-kali
# =========================
def _due(pDb, pProject: dict, pDay: str) -> None:
    vRisk = pDb[sCOL_LOGS].find_one({"IPROJID": pProject["IPROJID"], "VTYPE": sRISK})
    aRows = list(pDb[sCOL_ISSUES].find({"IPROJID": pProject["IPROJID"], "VKIND": vRisk["VLOGCD"], "BACTIVE": "Y", "VTARGETDT": pDay, "VSTATUS": {"$ne": "CLOSED"}})) if vRisk else []
    if aRows:
        _send(pDb, _team(pDb, pProject["IPROJID"]), "DUE", f"{pProject['IPROJID']}-{pDay}", {"Log": vRisk["VLOGCD"], "Id": aRows[0]["VISSUECD"], "Title": aRows[0]["VTITLE"][:200]},
              pProject["IPROJID"], len(aRows), True)


def _late(pDb, pProject: dict, pDay: str) -> None:
    vPlan = pProject.get("OPLAN")
    aPhases = list(pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"], "DEND": pDay})) if vPlan else []
    vLinks = plan_logs.linked_logs(pDb, pProject["IPROJID"]) if aPhases else {}
    for p in aPhases:
        v = plan_calc.phase_res(Calendar(vPlan), p, vPlan["VMETHOD"], date.fromisoformat(today()), plan_logs.phase_logs(pDb, p, vLinks.get(p["IPHASEID"], [])))
        if v["Mode"] == "LOG" and v["Progress"] < 100:
            _send(pDb, _team(pDb, pProject["IPROJID"]), "LATE", f"{p['IPHASEID']}-{pDay}", {"Title": p["VNAME"], "Percent": v["Progress"]}, pProject["IPROJID"], 1, True)


def storage(pDb, pName: str, pPercent: int, pLevel: str) -> None:
    """Sekali sebulan untuk setiap tingkat."""
    _safe(lambda: _send(pDb, _admins(pDb), "STORAGE", f"{pName}-{pLevel}-{today()[:7]}", {"Title": pName, "Percent": pPercent}, pOnce=True))


def daily(pDb) -> None:
    sDay = (date.fromisoformat(today()) - timedelta(days=1)).isoformat()
    for vProject in list(pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"})):
        _safe(lambda v=vProject: _due(pDb, v, sDay))
        _safe(lambda v=vProject: _late(pDb, v, sDay))
    pDb[sCOL_NOTIFS].delete_many({"DCREATED": {"$lt": now_utc() - timedelta(days=nKEEP_DAYS)}})


# =========================
# MEMBACA. Project yang aksesnya sudah dicabut atau sudah dihapus tidak pernah tampil lagi
# =========================
def _mine(pDb, pUser: dict) -> tuple[dict, dict[int, dict]]:
    vWhere = {"BACTIVE": "Y"}
    if pUser["VROLE"] != "ADMIN":
        vWhere["IPROJID"] = {"$in": [v["IPROJID"] for v in pDb[sCOL_MEMBERS].find({"IUSERID": pUser["IUSERID"], "BACTIVE": "Y"}) if member_access(v) != "VIEW"]}
    vProjects = {v["IPROJID"]: v for v in pDb[sCOL_PROJECTS].find(vWhere, {"IPROJID": 1, "VPROJCD": 1, "VPROJNM": 1})}
    aTypes = {} if pUser["VROLE"] == "ADMIN" else {"VTYPE": {"$nin": ["RESET", "REGISTER", "STORAGE"]}}  # bekas Admin
    return {"IUSERID": pUser["IUSERID"], "IPROJID": {"$in": [nNONE, *vProjects]}, **aTypes}, vProjects


def unread(pDb, pUser: dict) -> int:
    return pDb[sCOL_NOTIFS].count_documents({**_mine(pDb, pUser)[0], "BREAD": False})


def list_mine(pDb, pUser: dict, pFilter: str, pOffset: int, pLimit: int) -> dict:
    vMine, vProjects = _mine(pDb, pUser)
    vWhere = {**vMine, **({} if pFilter == "ALL" else {"BREAD": pFilter == "READ"})}
    aRows = list(pDb[sCOL_NOTIFS].find(vWhere).sort([("DCREATED", -1), ("INOTIFID", -1)]).skip(pOffset).limit(pLimit))
    return {"Total": pDb[sCOL_NOTIFS].count_documents(vWhere), "Unread": pDb[sCOL_NOTIFS].count_documents({**vMine, "BREAD": False}), "Rows": [{
        "NotifId": v["INOTIFID"], "Type": v["VTYPE"], "Args": v["OARGS"], "Count": v["ICOUNT"], "Read": v["BREAD"], "At": v["DCREATED"],
        "Project": vProjects[v["IPROJID"]]["VPROJCD"] if v["IPROJID"] else "", "ProjectName": vProjects[v["IPROJID"]]["VPROJNM"] if v["IPROJID"] else ""} for v in aRows]}


def mark_read(pDb, pUser: dict, pIds: list[int] | None, pRead: bool) -> int:
    """pIds None = semuanya. Hanya milik sendiri. Hasil: sisa yang belum dibaca"""
    pDb[sCOL_NOTIFS].update_many({"IUSERID": pUser["IUSERID"], **({} if pIds is None else {"INOTIFID": {"$in": pIds}})}, {"$set": {"BREAD": pRead}})
    return unread(pDb, pUser)
