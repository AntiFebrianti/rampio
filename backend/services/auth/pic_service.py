# =========================
# NAMA ANGGOTA DI FIELD PIC: alias (atau nama lengkap bila kosong) + label tim, misalnya "AS (TOP)".
# Riwayat, Created By, dan daftar user tetap memakai nama lengkap.
# =========================
import re

from core.audit import write_audit
from core.database import sCOL_CONFIGS, sCOL_LINKS, sCOL_PROJECTS, sCOL_USERS, sCOL_VALUES
from core.errors import AppError
from core.timeutil import now_utc
from services.master.node_service import key_of
from services.master.value_service import rename_value

nMAX = 20
sTEAM = "TEAM_LABEL"


def _clean(pText: str) -> str:
    """Koma memisahkan beberapa PIC, dan tanda kurung memisahkan nama dari label."""
    sText = " ".join(re.sub(r"[(),\x00-\x1f]", " ", pText).split())
    if len(sText) > nMAX:
        raise AppError(422, "ALIAS_LONG", n=nMAX)
    return sText


def team_label(pDb) -> str:
    return (pDb[sCOL_CONFIGS].find_one({"VCONFCD": sTEAM}) or {}).get("VVALUE") or ""


def join_name(pUser: dict, pLabel: str) -> str:
    sName = pUser.get("VALIAS") or pUser["VDISPNAME"].replace(",", " ")
    return f"{sName} ({pLabel})" if pLabel else sName


def pic_name(pDb, pUser: dict) -> str:
    """Nama yang terisi otomatis di PIC Testing, PIC Solving, dan Retest By. Nama client sudah berisi label link-nya."""
    return pUser["VDISPNAME"] if "sGuest" in pUser else join_name(pUser, team_label(pDb))


def _fix_old(pDb, pUser: dict, pNames: dict[str, str]) -> None:
    """Mengganti nama lama di Master dan semua data. Hanya nama yang persis sama. pNames = {lama: baru}
    Kalau nama barunya sudah dipakai di sebuah project, hanya Admin yang boleh menggabungkannya, karena tidak bisa dipisahkan lagi."""
    for sOld, sNew in pNames.items():
        if sOld == sNew:
            continue
        for v in list(pDb[sCOL_VALUES].find({"VLIST": "PIC", "VKEY": key_of(sOld)})):
            vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": v["IPROJID"]})
            try:
                rename_value(pDb, pUser, vProject, v["IVALUEID"], sNew, pUser["VROLE"] == "ADMIN")
            except AppError as vError:
                if vError.sCode != "NODE_EXISTS":
                    raise


def set_alias(pDb, pBy: dict, pUserId: int, pAlias: str, pFix: bool) -> None:
    vUser = pDb[sCOL_USERS].find_one({"IUSERID": pUserId, "BACTIVE": "Y"})
    if not vUser:
        raise AppError(404, "USER_MISSING")
    sAlias, sLabel = _clean(pAlias), team_label(pDb)
    if sAlias and any(sAlias.casefold() in ((v.get("VALIAS") or "").casefold(), v["VDISPNAME"].casefold())
                      for v in pDb[sCOL_USERS].find({"BACTIVE": "Y", "IUSERID": {"$ne": pUserId}})):
        raise AppError(409, "ALIAS_TAKEN", s=sAlias)
    pDb[sCOL_USERS].update_one({"IUSERID": pUserId}, {"$set": {"VALIAS": sAlias, "DUPDATED": now_utc()}})
    write_audit(pDb, pBy["IUSERID"], "ALIAS_CHANGED", "USER", pUserId, {"Alias": sAlias})
    sOld = join_name(vUser, sLabel)
    # Dua user dengan nama yang sama persis: tidak diketahui data mana milik siapa, jadi data lama dibiarkan
    bShared = any(join_name(v, sLabel).casefold() == sOld.casefold() for v in pDb[sCOL_USERS].find({"BACTIVE": "Y", "IUSERID": {"$ne": pUserId}}))
    if pFix and not bShared:
        _fix_old(pDb, pBy, {sOld: join_name({**vUser, "VALIAS": sAlias}, sLabel)})


def set_team(pDb, pAdmin: dict, pLabel: str, pFix: bool) -> dict:
    sLabel, sOld = _clean(pLabel), team_label(pDb)
    # Label yang sama dengan link client membuat keduanya tidak bisa dibedakan lagi
    if sLabel and any(v["VLABEL"].casefold() == sLabel.casefold() for v in pDb[sCOL_LINKS].find({"BACTIVE": "Y"}, {"VLABEL": 1})):
        raise AppError(409, "TEAM_TAKEN", s=sLabel)
    pDb[sCOL_CONFIGS].update_one({"VCONFCD": sTEAM}, {"$set": {"VVALUE": sLabel, "DUPDATED": now_utc()}}, upsert=True)
    write_audit(pDb, pAdmin["IUSERID"], "TEAM_CHANGED", "CONFIG", None, {"Label": sLabel})
    if pFix:
        _fix_old(pDb, pAdmin, {join_name(v, sOld): join_name(v, sLabel) for v in pDb[sCOL_USERS].find({"BACTIVE": "Y", "VSTATUS": "ACTIVE"})})
    return {"Label": sLabel}
