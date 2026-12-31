# =========================
# NOTIFIKASI (MYDFMESH_TXNNOTIFS). Satu baris untuk satu penerima, kalimatnya disusun browser menurut bahasanya.
#   Akun    : RESET (lupa password), REGISTER (menunggu persetujuan), STORAGE (ruang hampir penuh), PROJASK (anggota mengajukan project), PROJANS (jawabannya, untuk pengaju)
#   Project : NEW (data baru di log issue dan Risk & Issue), FAILED (skenario gagal), REOPEN (yang sudah selesai dibuka lagi), DUE (lewat Due Date), LATE (fase tes lewat, belum dikonfirmasi),
#             CUSTOM (aturan buatan Admin). Role penerimanya diatur di notify_rules.py. Client tidak pernah mendapat notifikasi.
# Kejadian yang sama digabung selama belum dibaca, supaya import 100 baris tidak menjadi 100 notifikasi.
# Gagal membuat notifikasi tidak pernah menggagalkan pekerjaan utamanya.
# =========================
import logging
from datetime import date, timedelta

from core.database import sCOL_ISSUES, sCOL_LOGS, sCOL_MEMBERS, sCOL_NOTIFS, sCOL_PHASES, sCOL_PROJECTS
from core.sequence import next_seq
from core.settings import sAPP
from core.timeutil import now_utc, today
from services.notify import notify_rules
from services.plan import plan_calc, plan_logs
from services.plan.workdays import Calendar
from services.record.kinds import Kind, sRISK, values_of

vLog = logging.getLogger("mydfmesh")
nKEEP_DAYS = 30  # sejak dibaca
nUNREAD_DAYS = 180  # yang belum dibaca. Tetap ada batasnya, karena milik user yang sudah tidak aktif tidak akan pernah dibaca
nJOIN_HOURS = 12  # kejadian yang sama setelah ini menjadi notifikasi baru
nNONE = 0  # tidak terikat project


# =========================
# MENGIRIM
# =========================
def _team(pDb, pProjectId: int, pCode: str) -> list[int]:
    return notify_rules.receivers(notify_rules.people(pDb, pProjectId), pCode, notify_rules.load(pDb)[0][pCode])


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
    _safe(lambda: _send(pDb, [i for i in notify_rules.admins(pDb, pType) if i != pUser["IUSERID"]], pType, str(pUser["IUSERID"]), {"User": pUser["VDISPNAME"], "UserId": pUser["IUSERID"]}, pCount=0))


def project_asked(pDb, pUser: dict, pProject: dict) -> None:
    """Anggota mengajukan project: untuk semua Admin."""
    _safe(lambda: _send(pDb, notify_rules.admins(pDb, "PROJASK"), "PROJASK", str(pProject["IPROJID"]),
                        {"User": pUser["VDISPNAME"], "Id": pProject["IPROJID"], "Code": pProject["VPROJCD"], "Title": pProject["VPROJNM"]}, pCount=0))


def project_answered(pDb, pUserId: int, pProject: dict, pYes: bool, pMore: dict) -> None:
    """Jawabannya, untuk pengajunya saja. Tidak terikat project, karena yang ditolak tidak punya akses."""
    _safe(lambda: _send(pDb, notify_rules.wants(pDb, pUserId, "PROJANS"), "PROJANS", f"{pProject['IPROJID']}-{'Y' if pYes else 'N'}", {"Code": pProject["VPROJCD"], "Title": pProject["VPROJNM"], "Yes": pYes, **pMore}, pCount=0))


def resolve(pDb, pType: str, pUserId: int) -> None:
    """pUserId = nomor user, atau nomor pengajuan project. Sudah ditangani satu Admin: hilang dari daftar belum dibaca Admin lain."""
    _safe(lambda: pDb[sCOL_NOTIFS].update_many({"VTYPE": pType, "VKEY": str(pUserId), "BREAD": False}, {"$set": {"BREAD": True, "DREAD": now_utc()}}))


def event_of(pKind: Kind, pNow: dict | None, pAll: dict) -> str:
    """Aturan bawaan yang cocok. pNow None = data baru. Kosong = tidak perlu dikabarkan.
    Skenario tes baru hanya dihitung bila langsung FAILED: tim menulisnya puluhan sekaligus."""
    if pNow is None and not pKind.bTest:
        return "NEW"
    vOld, sNew = pNow or {}, pAll["Status"]
    sOld = vOld.get("Status") or ""
    if pKind.sType == sRISK:
        return "REOPEN" if sOld == "CLOSED" and sNew != "CLOSED" else ""
    if pKind.bTest:
        if sNew == "FAILED" and sOld != "FAILED":
            return "FAILED"
        return "REOPEN" if pNow and pAll["RetestStatus"] == "REOPENED" and vOld.get("RetestStatus") != "REOPENED" else ""
    return "REOPEN" if sNew == "REOPENED" and sOld != "REOPENED" else ""


def _custom_hit(pRule: dict, pNow: dict | None, pAll: dict) -> bool:
    if pRule["Field"] == notify_rules.sADDED:
        return pNow is None
    return pAll.get(pRule["Field"]) == pRule["Value"] and (pNow or {}).get(pRule["Field"]) != pRule["Value"]


def _tell(pDb, pUser: dict, pProject: dict, pKind: Kind, pRows: list[tuple[str, dict | None, dict]]) -> None:
    """pRows = [(ID, isi lama atau None bila baru, isi baru)]. Kejadian yang cocok dengan dua aturan hanya dikabarkan sekali ke orang yang sama."""
    vRoles, aCustom = notify_rules.load(pDb)
    vHits: dict[str, list] = {}
    for sId, vNow, vAll in pRows:
        sCode = event_of(pKind, vNow, vAll)
        if sCode:
            vHits.setdefault(sCode, []).append((sId, vAll["Title"]))
    vMade = {v["Id"]: v for v in aCustom if v["LogType"] == pKind.sType}
    for sCode, vRule in vMade.items():
        aHit = [(sId, vAll["Title"]) for sId, vNow, vAll in pRows if _custom_hit(vRule, vNow, vAll)]
        if aHit:
            vHits[sCode] = aHit
    if not any(vMade[s]["Roles"] if s in vMade else vRoles[s] for s in vHits):
        return
    aPeople = [v for v in notify_rules.people(pDb, pProject["IPROJID"]) if v["IUSERID"] != pUser["IUSERID"]]
    vTold: dict[int, set] = {}
    for sCode, aHit in vHits.items():
        vRule, aIds = vMade.get(sCode), {s for s, _ in aHit}
        aTo = [i for i in notify_rules.receivers(aPeople, sCode, vRule["Roles"] if vRule else vRoles[sCode]) if not aIds <= vTold.get(i, set())]
        if not aTo:
            continue
        for i in aTo:
            vTold.setdefault(i, set()).update(aIds)
        _send(pDb, aTo, "CUSTOM" if vRule else sCode, f"{pProject['IPROJID']}-{pKind.sKind}-{pUser['IUSERID']}-{pUser['VDISPNAME']}{f'-{sCode}' if vRule else ''}",
              {"User": pUser["VDISPNAME"], "Log": pKind.sKind, "Id": aHit[-1][0], "Title": aHit[-1][1][:200], **({"Value": vRule["Value"], "Field": vRule["Field"]} if vRule else {})},
              pProject["IPROJID"], len(aHit))


def rows_added(pDb, pUser: dict, pProject: dict, pKind: Kind, pDocs: list[dict]) -> None:
    if pDocs:
        _safe(lambda: _tell(pDb, pUser, pProject, pKind, [(v[pKind.sCodeDb], None, values_of(pKind, v)) for v in pDocs]))


def row_changed(pDb, pUser: dict, pProject: dict, pKind: Kind, pRow: dict, pNow: dict, pAll: dict) -> None:
    if any(pNow.get(s) != pAll.get(s) for s in ("Status", "RetestStatus")):
        _safe(lambda: _tell(pDb, pUser, pProject, pKind, [(pRow[pKind.sCodeDb], pNow, pAll)]))


# =========================
# HARIAN (routers/cron.py). Kuncinya memuat tanggal, jadi aman dipanggil berkali-kali
# =========================
def _due(pDb, pProject: dict, pDay: str) -> None:
    vRisk = pDb[sCOL_LOGS].find_one({"IPROJID": pProject["IPROJID"], "VTYPE": sRISK})
    aRows = list(pDb[sCOL_ISSUES].find({"IPROJID": pProject["IPROJID"], "VKIND": vRisk["VLOGCD"], "BACTIVE": "Y", "VTARGETDT": pDay, "VSTATUS": {"$ne": "CLOSED"}})) if vRisk else []
    if aRows:
        _send(pDb, _team(pDb, pProject["IPROJID"], "DUE"), "DUE", f"{pProject['IPROJID']}-{pDay}", {"Log": vRisk["VLOGCD"], "Id": aRows[0]["VISSUECD"], "Title": aRows[0]["VTITLE"][:200]},
              pProject["IPROJID"], len(aRows), True)


def _late(pDb, pProject: dict, pDay: str) -> None:
    vPlan = pProject.get("OPLAN")
    aPhases = list(pDb[sCOL_PHASES].find({"IPROJID": pProject["IPROJID"], "DEND": pDay})) if vPlan else []
    vLinks = plan_logs.linked_logs(pDb, pProject["IPROJID"]) if aPhases else {}
    for p in aPhases:
        v = plan_calc.phase_res(Calendar(vPlan), p, vPlan["VMETHOD"], date.fromisoformat(today()), plan_logs.phase_logs(pDb, p, vLinks.get(p["IPHASEID"], [])))
        if v["Mode"] == "LOG" and v["Progress"] < 100:
            _send(pDb, _team(pDb, pProject["IPROJID"], "LATE"), "LATE", f"{p['IPHASEID']}-{pDay}", {"Title": p["VNAME"], "Percent": v["Progress"]}, pProject["IPROJID"], 1, True)


def storage(pDb, pName: str, pPercent: int, pLevel: str) -> None:
    """Sekali sebulan untuk setiap tingkat."""
    _safe(lambda: _send(pDb, notify_rules.admins(pDb, "STORAGE"), "STORAGE", f"{pName}-{pLevel}-{today()[:7]}", {"Title": pName, "Percent": pPercent}, pOnce=True))


def backup_failed(pDb, pCount: int) -> None:
    """Paling sering sekali sehari."""
    _safe(lambda: _send(pDb, notify_rules.admins(pDb, "BACKUP"), "BACKUP", today(), {"Title": "Backup", "Failed": pCount}, pOnce=True))


def _clean(pDb) -> None:
    """Yang dibaca sebelum DREAD dicatat dihitung sejak dibuat."""
    dNow = now_utc()
    dOld = dNow - timedelta(days=nKEEP_DAYS)
    pDb[sCOL_NOTIFS].delete_many({"BREAD": True, "DREAD": {"$lt": dOld}})
    pDb[sCOL_NOTIFS].delete_many({"BREAD": True, "DREAD": {"$exists": False}, "DCREATED": {"$lt": dOld}})
    pDb[sCOL_NOTIFS].delete_many({"BREAD": False, "DCREATED": {"$lt": dNow - timedelta(days=nUNREAD_DAYS)}})


def daily(pDb) -> None:
    sDay = (date.fromisoformat(today()) - timedelta(days=1)).isoformat()
    for vProject in list(pDb[sCOL_PROJECTS].find({"BACTIVE": "Y"})):
        _safe(lambda v=vProject: _due(pDb, v, sDay))
        _safe(lambda v=vProject: _late(pDb, v, sDay))
    _clean(pDb)


# =========================
# MEMBACA. Project yang aksesnya sudah dicabut atau sudah dihapus tidak pernah tampil lagi
# =========================
def _mine(pDb, pUser: dict) -> tuple[dict, dict[int, dict]]:
    vWhere = {"BACTIVE": "Y"}
    if pUser["VROLE"] != "ADMIN":
        vWhere["IPROJID"] = {"$in": [v["IPROJID"] for v in pDb[sCOL_MEMBERS].find({"IUSERID": pUser["IUSERID"], "BACTIVE": "Y"})]}
    vProjects = {v["IPROJID"]: v for v in pDb[sCOL_PROJECTS].find(vWhere, {"IPROJID": 1, "VPROJCD": 1, "VPROJNM": 1})}
    aTypes = {} if pUser["VROLE"] == "ADMIN" else {"VTYPE": {"$nin": list(notify_rules.aACCOUNT)}}  # bekas Admin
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
    # Hanya yang memang berubah, supaya "Tandai semua dibaca" tidak memundurkan waktu baca yang lama
    vWhere = {"IUSERID": pUser["IUSERID"], "BREAD": not pRead, **({} if pIds is None else {"INOTIFID": {"$in": pIds}})}
    pDb[sCOL_NOTIFS].update_many(vWhere, {"$set": {"BREAD": True, "DREAD": now_utc()}} if pRead else {"$set": {"BREAD": False}, "$unset": {"DREAD": ""}})
    return unread(pDb, pUser)
