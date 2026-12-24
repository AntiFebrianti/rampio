# =========================
# USER & AKSES PROJECT (khusus Admin): setujui, tolak, peran, dan akses user ke project
# =========================
from core.audit import write_audit
from core.auth_deps import member_access
from core.database import sCOL_MEMBERS, sCOL_PROJECTS, sCOL_USERS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc
from services.notify import notify_service

aORDER = ("PENDING", "ACTIVE", "REJECTED")
sNONE = "NONE"
aACCESS = ("VIEW", "EDIT", "MANAGE")


def list_users(pDb) -> list[dict]:
    vAccess: dict[int, dict[int, str]] = {}
    for v in pDb[sCOL_MEMBERS].find({"BACTIVE": "Y"}):
        vAccess.setdefault(v["IUSERID"], {})[v["IPROJID"]] = member_access(v)
    aUsers = [{
        "UserId": v["IUSERID"],
        "Username": v["VUSERNAME"],
        "DisplayName": v["VDISPNAME"],
        "Alias": v.get("VALIAS") or "",
        "Email": v["VEMAIL"],
        "Role": v["VROLE"],
        "Status": v["VSTATUS"],
        "Access": vAccess.get(v["IUSERID"], {}),  # {project: VIEW | EDIT}
        "CreatedAt": v["DCREATED"],
    } for v in pDb[sCOL_USERS].find({"BACTIVE": "Y"})]
    # Yang menunggu persetujuan selalu di atas
    return sorted(aUsers, key=lambda v: (aORDER.index(v["Status"]), v["DisplayName"].lower()))


def _member(pDb, pUserId: int) -> dict:
    vUser = pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "BACTIVE": "Y"})
    if not vUser:
        raise AppError(404, "USER_MISSING")
    if vUser["VROLE"] == "ADMIN":
        raise AppError(409, "USER_IS_ADMIN")
    return vUser


def put_access(pDb, pUserId: int, pProjectId: int, pAccess: str) -> None:
    dNow, vKey = now_utc(), {"IUSERID": pUserId, "IPROJID": pProjectId}
    vNew = {"BACTIVE": "N", "DUPDATED": dNow} if pAccess == sNONE else {"BACTIVE": "Y", "VACCESS": pAccess, "DUPDATED": dNow}
    if not pDb[sCOL_MEMBERS].update_one(vKey, {"$set": vNew}).matched_count and pAccess != sNONE:
        pDb[sCOL_MEMBERS].insert_one({"IMEMBERID": next_seq(pDb, "SE_MSTMEMBERS"), **vKey, **vNew, "DCREATED": dNow})


def set_access(pDb, pAdmin: dict, pUserId: int, pChanges: dict[int, str]) -> list[dict]:
    """Mengubah akses satu user: {project: NONE | VIEW | EDIT | MANAGE}. Hanya project yang dikirim yang berubah,
    jadi dua Admin yang bekerja bersamaan tidak saling menimpa. User PENDING / REJECTED sekaligus disetujui."""
    vUser = _member(pDb, pUserId)
    if any(sAccess not in (sNONE, *aACCESS) for sAccess in pChanges.values()):
        raise AppError(422, "ACCESS_INVALID")
    if pDb[sCOL_PROJECTS].count_documents({"IPROJID": {"$in": list(pChanges)}, "BACTIVE": "Y"}) != len(pChanges):
        raise AppError(404, "PROJECT_MISSING")
    if vUser["VSTATUS"] != "ACTIVE" and not any(s != sNONE for s in pChanges.values()):
        raise AppError(422, "ACCESS_EMPTY")

    dNow = now_utc()
    for iProject, sAccess in pChanges.items():
        put_access(pDb, pUserId, iProject, sAccess)
    if vUser["VSTATUS"] != "ACTIVE":
        pDb[sCOL_USERS].update_one({"IUSERID": pUserId}, {"$set": {"VSTATUS": "ACTIVE", "DUPDATED": dNow}})
        write_audit(pDb, pAdmin["IUSERID"], "USER_APPROVED", "USER", pUserId)
        notify_service.resolve(pDb, "REGISTER", pUserId)
    write_audit(pDb, pAdmin["IUSERID"], "ACCESS_CHANGED", "USER", pUserId, pChanges)
    return list_users(pDb)


def set_role(pDb, pAdmin: dict, pUserId: int, pRole: str) -> list[dict]:
    """Menjadikan Admin atau Member. Peran sendiri tidak bisa diubah, jadi selalu tersisa minimal satu Admin."""
    if pRole not in ("ADMIN", "MEMBER"):
        raise AppError(422, "INVALID_REQUEST")
    if pUserId == pAdmin["IUSERID"]:
        raise AppError(409, "ROLE_SELF")
    vUser = pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "BACTIVE": "Y"})
    if not vUser:
        raise AppError(404, "USER_MISSING")
    if vUser["VSTATUS"] != "ACTIVE":
        raise AppError(409, "ROLE_NOT_ACTIVE")
    if vUser["VROLE"] != pRole:
        dNow = now_utc()
        # Akses per project dikosongkan: Admin tidak memerlukannya, dan bekas Admin harus diberi akses lagi dengan sadar
        pDb[sCOL_MEMBERS].update_many({"IUSERID": pUserId}, {"$set": {"BACTIVE": "N", "DUPDATED": dNow}})
        pDb[sCOL_USERS].update_one({"IUSERID": pUserId}, {"$set": {"VROLE": pRole, "DUPDATED": dNow}})
        write_audit(pDb, pAdmin["IUSERID"], "ROLE_CHANGED", "USER", pUserId, {"Role": pRole})
    return list_users(pDb)


def reject(pDb, pAdmin: dict, pUserId: int) -> list[dict]:
    """Menolak pendaftaran atau mencabut akses user aktif. Semua sesinya langsung berakhir."""
    _member(pDb, pUserId)
    dNow = now_utc()
    pDb[sCOL_USERS].update_one({"IUSERID": pUserId},
                               {"$set": {"VSTATUS": "REJECTED", "DUPDATED": dNow}, "$inc": {"ISESSVER": 1}})
    pDb[sCOL_MEMBERS].update_many({"IUSERID": pUserId}, {"$set": {"BACTIVE": "N", "DUPDATED": dNow}})
    write_audit(pDb, pAdmin["IUSERID"], "USER_REJECTED", "USER", pUserId)
    notify_service.resolve(pDb, "REGISTER", pUserId)
    return list_users(pDb)
