# =========================
# LINK CLIENT (MSTLINKS), dibuat Admin atau Manage. Label link ikut tertulis di riwayat: "Budi (Tim Finance)",
# dan di PIC, Raised By, dan Retest By, supaya tidak tertukar dengan orang internal yang namanya sama.
# =========================
import re
import secrets
from datetime import timedelta

from core.audit import write_audit
from core.database import sCOL_AUDITS, sCOL_LINKS, sCOL_LOGS, sCOL_PROJECTS
from core.errors import AppError
from core.guest import link_key, only_people, person_of
from core.sequence import next_seq
from core.timeutil import now_utc
from services.auth.pic_service import team_label
from services.auth.user_common import clean_email
from services.project import edit_log
from services.project.project_service import color_of
from services.record.kinds import sRISK

aDAYS = (7, 30, 90)
nMAX_LABEL, nMAX_NAME = 35, 40  # digabung menjadi 'Budi (Tim Finance)', dan harus muat di daftar PIC (80 huruf)
nMAX_NAMES, nMAX_PEOPLE = 50, 200
nKEEP_DAYS = 30  # link kedaluwarsa masih bisa diperpanjang selama ini, lalu terhapus


def _clean(pText: str, pMax: int) -> str:
    """Koma memisahkan nama di field PIC, dan tanda kurung memisahkan nama dari label."""
    sText = " ".join(re.sub(r"[(),\x00-\x1f]", " ", pText).split())
    if not 2 <= len(sText) <= pMax:
        raise AppError(422, "LINK_TEXT", n=pMax)
    return sText


def link_res(v: dict) -> dict:
    return {"LinkId": v["ILINKID"], "Key": link_key(v), "Label": v["VLABEL"], "Access": v["VACCESS"], "Logs": v["ALOGS"], "ExpiresAt": v["DEXPIRES"],
            "Expired": v["DEXPIRES"] <= now_utc(), "LastUsed": v.get("DLASTUSED"), "Names": v.get("ANAMES") or [], "CreatedBy": v["VCREATOR"],
            "Mode": "PEOPLE" if only_people(v) else "ANYONE",
            "People": [{"Email": x["VEMAIL"], "Name": x["VNAME"], "LastUsed": x.get("DLASTUSED")} for x in v.get("APEOPLE") or []]}


def list_links(pDb, pProject: dict) -> list[dict]:
    return [link_res(v) for v in pDb[sCOL_LINKS].find({"IPROJID": pProject["IPROJID"], "BACTIVE": "Y"}).sort("ILINKID", 1)]


def _values(pDb, pProject: dict, pLabel: str, pAccess: str, pLogs: list[str], pDays: int | None, pSelf: int = 0) -> dict:
    sLabel = _clean(pLabel, nMAX_LABEL)
    if sLabel.casefold() == team_label(pDb).casefold():
        raise AppError(409, "LINK_TEAM", s=sLabel)
    aHave = [v["VLOGCD"] for v in pDb[sCOL_LOGS].find({"IPROJID": pProject["IPROJID"], "VTYPE": {"$ne": sRISK}}).sort("ILOGID", 1)]
    aLogs = [s for s in aHave if s in pLogs]
    if not aLogs or pAccess not in ("VIEW", "EDIT") or (pDays is not None and pDays not in aDAYS):
        raise AppError(422, "LINK_LOGS" if not aLogs else "INVALID_REQUEST")
    if any(v["VLABEL"].casefold() == sLabel.casefold() and v["ILINKID"] != pSelf
           for v in pDb[sCOL_LINKS].find({"IPROJID": pProject["IPROJID"], "BACTIVE": "Y"})):
        raise AppError(409, "NODE_EXISTS", s=sLabel)
    dNow = now_utc()
    return {"VLABEL": sLabel, "VACCESS": pAccess, "ALOGS": aLogs, "DUPDATED": dNow, **({"DEXPIRES": dNow + timedelta(days=pDays)} if pDays else {})}


def _people(pWho: tuple[str | None, list[tuple[str, str]]], pLink: dict | None = None) -> dict:
    """Siapa yang boleh masuk. Orang yang sudah ada di daftar tetap menyimpan nama dan waktu terakhirnya."""
    sMode, aWho = pWho
    if sMode is None:
        return {} if pLink else {"VMODE": "ANYONE", "APEOPLE": []}
    if sMode == "ANYONE":
        return {"VMODE": sMode, "APEOPLE": []}
    vPeople = {}
    for sEmail, sName in aWho:
        sEmail = clean_email(sEmail)
        sName = " ".join(re.sub(r"[(),\x00-\x1f]", " ", sName).split())[:nMAX_NAME]
        vPeople.setdefault(sEmail, (pLink and person_of(pLink, sEmail)) or {"VEMAIL": sEmail, "VNAME": sName, "DLASTUSED": None})
    if sMode != "PEOPLE" or not vPeople:
        raise AppError(422, "INVALID_REQUEST" if sMode != "PEOPLE" else "LINK_PEOPLE")
    return {"VMODE": sMode, "APEOPLE": list(vPeople.values())}


def _note(pDb, pUser: dict, pProject: dict, pAction: str, pLinkId: int, pOld: str, pNew: str) -> None:
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pProject["VPROJCD"], "Client Link", pOld, pNew)
    write_audit(pDb, pUser["IUSERID"], pAction, "LINK", pLinkId)


def _text(v: dict) -> str:
    # Emailnya tidak ditulis, karena riwayat bisa dibaca semua anggota project
    sWho = f"{len(v['APEOPLE'])} people" if only_people(v) else "anyone with the link"
    return f"{v['VLABEL']}: {v['VACCESS']}, {', '.join(v['ALOGS'])}, until {v['DEXPIRES']:%Y-%m-%d}, {sWho}"


def _changes(pOld: dict, pNew: dict) -> str:
    aOld, aNew = ({x["VEMAIL"] for x in v.get("APEOPLE") or []} for v in (pOld, pNew))
    return f" (+{len(aNew - aOld)} -{len(aOld - aNew)})" if only_people(pOld) and only_people(pNew) and aOld != aNew else ""


def find_link(pDb, pProject: dict, pLinkId: int) -> dict:
    vLink = pDb[sCOL_LINKS].find_one({"ILINKID": pLinkId, "IPROJID": pProject["IPROJID"], "BACTIVE": "Y"})
    if not vLink:
        raise AppError(404, "LINK_MISSING")
    return vLink


def create_link(pDb, pUser: dict, pProject: dict, pLabel: str, pAccess: str, pLogs: list[str], pDays: int, pWho: tuple = (None, [])) -> None:
    vValues, dNow = {**_values(pDb, pProject, pLabel, pAccess, pLogs, pDays), **_people(pWho)}, now_utc()
    vLink = {"ILINKID": next_seq(pDb, "SE_MSTLINKS"), "IPROJID": pProject["IPROJID"], **vValues, "VNONCE": secrets.token_urlsafe(12), "ANAMES": [],
             "BACTIVE": "Y", "ICREATOR": pUser["IUSERID"], "VCREATOR": pUser["VDISPNAME"], "DCREATED": dNow}
    pDb[sCOL_LINKS].insert_one(vLink)
    _note(pDb, pUser, pProject, "LINK_CREATED", vLink["ILINKID"], "", _text(vLink))


def update_link(pDb, pUser: dict, pProject: dict, pLinkId: int, pLabel: str, pAccess: str, pLogs: list[str], pDays: int | None, pWho: tuple = (None, [])) -> None:
    """pDays kosong = masa berlakunya tidak diubah. Alamat link tetap sama."""
    vLink = find_link(pDb, pProject, pLinkId)
    vNew = {**_values(pDb, pProject, pLabel, pAccess, pLogs, pDays, pLinkId), **_people(pWho, vLink)}
    sOld, sNew = _text(vLink), _text({**vLink, **vNew}) + _changes(vLink, {**vLink, **vNew})
    pDb[sCOL_LINKS].update_one({"ILINKID": pLinkId}, {"$set": vNew})
    if sOld != sNew:
        _note(pDb, pUser, pProject, "LINK_CHANGED", pLinkId, sOld, sNew)


def renew_link(pDb, pUser: dict, pProject: dict, pLinkId: int) -> None:
    """Alamat baru. Alamat lama dan semua orang yang sedang masuk lewat link ini langsung ditolak."""
    vLink = find_link(pDb, pProject, pLinkId)
    pDb[sCOL_LINKS].update_one({"ILINKID": pLinkId}, {"$set": {"VNONCE": secrets.token_urlsafe(12), "ANAMES": [], "DUPDATED": now_utc()}})
    _note(pDb, pUser, pProject, "LINK_RENEWED", pLinkId, vLink["VLABEL"], "New address")


def _drop(pDb, pLinkIds: list[int]) -> None:
    """Beserta daftar nama dan email orangnya. Nomornya tidak dipakai ulang, jadi alamat lamanya tidak pernah hidup lagi. Data yang pernah ditulis client tetap ada."""
    pDb[sCOL_LINKS].delete_many({"ILINKID": {"$in": pLinkIds}})
    pDb[sCOL_AUDITS].delete_many({"VACTION": "LINK_JOINED", "VENTITY": "LINK", "IENTITYID": {"$in": pLinkIds}})


def purge_old(pDb) -> None:
    """Harian: link yang sudah nKEEP_DAYS hari kedaluwarsa, dan yang dulu hanya dimatikan."""
    vDue = {"$or": [{"BACTIVE": {"$ne": "Y"}}, {"DEXPIRES": {"$lt": now_utc() - timedelta(days=nKEEP_DAYS)}}]}
    if aIds := [v["ILINKID"] for v in pDb[sCOL_LINKS].find(vDue, {"ILINKID": 1})]:
        _drop(pDb, aIds)


def close_link(pDb, pUser: dict, pProject: dict, pLinkId: int) -> None:
    vLink = find_link(pDb, pProject, pLinkId)
    _drop(pDb, [pLinkId])
    _note(pDb, pUser, pProject, "LINK_CLOSED", pLinkId, _text(vLink), "")


# =========================
# SISI CLIENT
# =========================
def guest_res(pDb, pLink: dict, pName: str | None) -> dict:
    """Sebelum mengetik nama, yang terlihat hanya nama project dan label link."""
    vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": pLink["IPROJID"]})
    vOut = {"Project": vProject["VPROJNM"], "Label": pLink["VLABEL"], "Name": pName, "NeedEmail": only_people(pLink)}
    return vOut if not pName else {**vOut, "ProjectId": pLink["IPROJID"], "Code": vProject["VPROJCD"], "Color": color_of(vProject), "Access": pLink["VACCESS"]}


def touch(pDb, pLink: dict, pName: str, pEmail: str = "") -> None:
    vSet = {"$set": {"DLASTUSED": now_utc()}}
    if pName not in (pLink.get("ANAMES") or []) and len(pLink.get("ANAMES") or []) < nMAX_NAMES:
        vSet["$addToSet"] = {"ANAMES": pName}
    pDb[sCOL_LINKS].update_one({"ILINKID": pLink["ILINKID"]}, vSet)
    if only_people(pLink):
        pDb[sCOL_LINKS].update_one({"ILINKID": pLink["ILINKID"], "APEOPLE.VEMAIL": pEmail}, {"$set": {"APEOPLE.$.DLASTUSED": now_utc(), "APEOPLE.$.VNAME": pName}})


def join(pDb, pLink: dict, pName: str, pEmail: str) -> tuple[str, str]:
    """Email hanya dicocokkan dengan daftar, tidak dibuktikan. Ini keputusan pemilik: tanpa PIN atau kode."""
    sName, sEmail = _clean(pName, nMAX_NAME), pEmail.strip().lower() if only_people(pLink) else ""
    if only_people(pLink) and not person_of(pLink, sEmail):
        raise AppError(403, "LINK_EMAIL")
    touch(pDb, pLink, sName, sEmail)
    write_audit(pDb, None, "LINK_JOINED", "LINK", pLink["ILINKID"], {"Name": sName, **({"Email": sEmail} if sEmail else {})})
    return sName, sEmail
