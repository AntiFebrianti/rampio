# =========================
# ATURAN NOTIFIKASI: kejadian apa yang dikabarkan, dan ke role apa. Diatur Admin, berlaku di semua project (MSTCONFIGS, satu baris).
#   vROLES    : aturan bawaan dan role awalnya. Admin mengatur aplikasi, jadi awalnya tidak menerima kabar project
#   aCUSTOM   : aturan buatan Admin, "log jenis X, saat Y"
#   vACCOUNT  : urusan akun, selalu hanya untuk Admin
# Setiap orang bisa mematikan miliknya sendiri (ANOTIFOFF di MSTUSERS), kecuali sLOCKED.
# =========================
import secrets

from core.auth_deps import member_access
from core.audit import write_audit
from core.database import sCOL_CONFIGS, sCOL_MEMBERS, sCOL_USERS
from core.errors import AppError
from core.timeutil import now_utc
from services.record.kinds import aISSUE_TYPES, aTEST_TYPES, base_kind, sRISK

sCONFIG = "NOTIFY_RULES"
aROLES = ("VIEW", "EDIT", "MANAGE", "ADMIN")
aTEAM = ["VIEW", "EDIT", "MANAGE"]
vROLES = {"FAILED": aTEAM, "REOPEN": aTEAM, "NEW": aTEAM, "DUE": aTEAM, "LATE": aTEAM}
aACCOUNT = ("RESET", "REGISTER", "PROJASK", "STORAGE", "BACKUP")
sANSWER = "PROJANS"  # pengajuan project disetujui atau ditolak, untuk yang boleh mengajukan
sLOCKED = "RESET"  # permintaan lupa password tidak terlihat di tempat lain, jadi tidak boleh terlewat
sADDED = "ADDED"
nMAX_CUSTOM = 30


def load(pDb) -> tuple[dict[str, list[str]], list[dict]]:
    v = pDb[sCOL_CONFIGS].find_one({"VCONFCD": sCONFIG}) or {}
    return {**vROLES, **{s: a for s, a in (v.get("OROLES") or {}).items() if s in vROLES}}, v.get("ACUSTOM") or []


def choices() -> dict[str, list[dict]]:
    """Kejadian yang bisa dipilih untuk tiap jenis log, mengikuti pilihan Status-nya."""
    vAll = {}
    for sType in dict.fromkeys((*aTEST_TYPES, *aISSUE_TYPES, sRISK)):
        vKind = base_kind("X", sType)
        vAll[sType] = [{"Field": sADDED, "Value": ""}] + [{"Field": f, "Value": s} for f in ("Status", "RetestStatus") for s in vKind.vChoices.get(f, ())]
    return vAll


# =========================
# SIAPA YANG MENERIMA
# =========================
def people(pDb, pProjectId: int) -> list[dict]:
    """User aktif di project ini beserta role-nya. Admin tetap Admin, walaupun dulu pernah menjadi anggota."""
    vAccess = {v["IUSERID"]: member_access(v) for v in pDb[sCOL_MEMBERS].find({"IPROJID": pProjectId, "BACTIVE": "Y"})}
    aUsers = pDb[sCOL_USERS].find({"VSTATUS": "ACTIVE", "BACTIVE": "Y", "$or": [{"VROLE": "ADMIN"}, {"IUSERID": {"$in": list(vAccess)}}]}, {"IUSERID": 1, "VROLE": 1, "ANOTIFOFF": 1})
    return [{"IUSERID": v["IUSERID"], "Role": "ADMIN" if v["VROLE"] == "ADMIN" else vAccess[v["IUSERID"]], "Off": v.get("ANOTIFOFF") or []} for v in aUsers]


def receivers(pPeople: list[dict], pCode: str, pRoles: list[str]) -> list[int]:
    return [v["IUSERID"] for v in pPeople if v["Role"] in pRoles and pCode not in v["Off"]]


def wants(pDb, pUserId: int, pCode: str) -> list[int]:
    """Satu user, kosong bila ia mematikannya."""
    return [pUserId] if pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "VSTATUS": "ACTIVE", "BACTIVE": "Y", "ANOTIFOFF": {"$ne": pCode}}, {"IUSERID": 1}) else []


def admins(pDb, pCode: str) -> list[int]:
    return [v["IUSERID"] for v in pDb[sCOL_USERS].find({"VROLE": "ADMIN", "VSTATUS": "ACTIVE", "BACTIVE": "Y"}, {"IUSERID": 1, "ANOTIFOFF": 1})
            if pCode == sLOCKED or pCode not in (v.get("ANOTIFOFF") or [])]


# =========================
# MENGATUR
# =========================
def _my_roles(pDb, pUser: dict) -> set[str]:
    if pUser["VROLE"] == "ADMIN":
        return {"ADMIN"}
    return {member_access(v) for v in pDb[sCOL_MEMBERS].find({"IUSERID": pUser["IUSERID"], "BACTIVE": "Y"})}


def read(pDb, pUser: dict) -> dict:
    """Mine = yang bisa sampai ke user ini. Selain Admin tidak melihat aturan lain."""
    bAdmin = pUser["VROLE"] == "ADMIN"
    vRoles, aCustom = load(pDb)
    aMine, aOff = _my_roles(pDb, pUser), (pDb[sCOL_USERS].find_one({"IUSERID": pUser["IUSERID"]}) or {}).get("ANOTIFOFF") or []
    aRules = [{"Code": s, "Roles": a} for s, a in vRoles.items()] + [{"Code": v["Id"], "Roles": v["Roles"], "Custom": {s: v[s] for s in ("LogType", "Field", "Value")}} for v in aCustom]
    aShown = [*([{"Code": s, "Roles": ["ADMIN"], "Locked": s == sLOCKED} for s in aACCOUNT] if bAdmin else [{"Code": sANSWER, "Roles": ["MANAGE"]}] if "MANAGE" in aMine else []), *(v for v in aRules if aMine & set(v["Roles"]))]
    return {"Mine": [{**v, "On": v["Code"] == sLOCKED or v["Code"] not in aOff} for v in aShown], **({"Rules": aRules, "Choices": choices()} if bAdmin else {})}


def switch(pDb, pUser: dict, pCode: str, pOn: bool) -> dict:
    _, aCustom = load(pDb)
    if pCode == sLOCKED or pCode not in (*vROLES, *aACCOUNT, sANSWER, *(v["Id"] for v in aCustom)):
        raise AppError(422, "INVALID_REQUEST")
    pDb[sCOL_USERS].update_one({"IUSERID": pUser["IUSERID"]}, {"$pull" if pOn else "$addToSet": {"ANOTIFOFF": pCode}})
    return read(pDb, pUser)


def _save(pDb, pAdmin: dict, pChange: dict, pWhat: dict, pWhere: dict | None = None) -> dict:
    vSaved = pDb[sCOL_CONFIGS].update_one({"VCONFCD": sCONFIG, **(pWhere or {})}, {**pChange, "$set": {**pChange.get("$set", {}), "DUPDATED": now_utc()}}, upsert=not pWhere)
    if pWhere and not vSaved.matched_count:
        raise AppError(404, "NTF_GONE")
    write_audit(pDb, pAdmin["IUSERID"], "NOTIFY_RULES", "CONFIG", None, pWhat)
    return read(pDb, pAdmin)


def set_roles(pDb, pAdmin: dict, pCode: str, pRoles: list[str]) -> dict:
    """Tanpa role = tidak dikabarkan ke siapa pun."""
    aRoles = [s for s in aROLES if s in pRoles]
    if pCode in vROLES:
        return _save(pDb, pAdmin, {"$set": {f"OROLES.{pCode}": aRoles}}, {pCode: aRoles})
    iRule = next((i for i, v in enumerate(load(pDb)[1]) if v["Id"] == pCode), None)
    if iRule is None:
        raise AppError(404, "NTF_GONE")
    return _save(pDb, pAdmin, {"$set": {f"ACUSTOM.{iRule}.Roles": aRoles}}, {pCode: aRoles}, {f"ACUSTOM.{iRule}.Id": pCode})  # dicek lagi, bila urutannya baru saja berubah


def add(pDb, pAdmin: dict, pLogType: str, pField: str, pValue: str, pRoles: list[str]) -> dict:
    vNew = {"LogType": pLogType, "Field": pField, "Value": pValue}
    if {"Field": pField, "Value": pValue} not in choices().get(pLogType, []) or not pRoles:
        raise AppError(422, "INVALID_REQUEST")
    _, aCustom = load(pDb)
    if any(all(v[s] == vNew[s] for s in vNew) for v in aCustom):
        raise AppError(409, "NTF_SAME")
    if len(aCustom) >= nMAX_CUSTOM:
        raise AppError(422, "NTF_MANY", n=nMAX_CUSTOM)
    vNew = {"Id": f"C{secrets.token_hex(4)}", **vNew, "Roles": [s for s in aROLES if s in pRoles]}
    return _save(pDb, pAdmin, {"$push": {"ACUSTOM": vNew}}, vNew)


def remove(pDb, pAdmin: dict, pCode: str) -> dict:
    vRule = next((v for v in load(pDb)[1] if v["Id"] == pCode), None)
    if not vRule:
        raise AppError(404, "NTF_GONE")
    vLeft = _save(pDb, pAdmin, {"$pull": {"ACUSTOM": vRule}}, {"Removed": pCode}, {"ACUSTOM.Id": pCode})
    pDb[sCOL_USERS].update_many({"ANOTIFOFF": pCode}, {"$pull": {"ANOTIFOFF": pCode}})
    return vLeft
