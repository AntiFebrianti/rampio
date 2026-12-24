# =========================
# LINK CLIENT (MSTLINKS), dibuat Admin atau Manage. Label link ikut tertulis di riwayat: "Budi (Tim Finance)",
# dan di PIC, Raised By, dan Retest By, supaya tidak tertukar dengan orang internal yang namanya sama.
# =========================
import re
import secrets
from datetime import timedelta

from core.audit import write_audit
from core.database import sCOL_LINKS, sCOL_LOGS, sCOL_PROJECTS
from core.errors import AppError
from core.guest import link_key
from core.sequence import next_seq
from core.timeutil import now_utc
from services.auth.pic_service import team_label
from services.project import edit_log
from services.project.project_service import color_of
from services.record.kinds import sRISK

aDAYS = (7, 30, 90)
nMAX_LABEL, nMAX_NAME = 35, 40  # digabung menjadi 'Budi (Tim Finance)', dan harus muat di daftar PIC (80 huruf)
nMAX_NAMES = 50


def _clean(pText: str, pMax: int) -> str:
    """Koma memisahkan nama di field PIC, dan tanda kurung memisahkan nama dari label."""
    sText = " ".join(re.sub(r"[(),\x00-\x1f]", " ", pText).split())
    if not 2 <= len(sText) <= pMax:
        raise AppError(422, "LINK_TEXT", n=pMax)
    return sText


def link_res(v: dict) -> dict:
    return {"LinkId": v["ILINKID"], "Key": link_key(v), "Label": v["VLABEL"], "Access": v["VACCESS"], "Logs": v["ALOGS"], "ExpiresAt": v["DEXPIRES"],
            "Expired": v["DEXPIRES"] <= now_utc(), "LastUsed": v.get("DLASTUSED"), "Names": v.get("ANAMES") or [], "CreatedBy": v["VCREATOR"]}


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


def _note(pDb, pUser: dict, pProject: dict, pAction: str, pLinkId: int, pOld: str, pNew: str) -> None:
    edit_log.write_edit(pDb, pProject["IPROJID"], pUser, pProject["VPROJCD"], "Client Link", pOld, pNew)
    write_audit(pDb, pUser["IUSERID"], pAction, "LINK", pLinkId)


def _text(v: dict) -> str:
    return f"{v['VLABEL']}: {v['VACCESS']}, {', '.join(v['ALOGS'])}, until {v['DEXPIRES']:%Y-%m-%d}"


def find_link(pDb, pProject: dict, pLinkId: int) -> dict:
    vLink = pDb[sCOL_LINKS].find_one({"ILINKID": pLinkId, "IPROJID": pProject["IPROJID"], "BACTIVE": "Y"})
    if not vLink:
        raise AppError(404, "LINK_MISSING")
    return vLink


def create_link(pDb, pUser: dict, pProject: dict, pLabel: str, pAccess: str, pLogs: list[str], pDays: int) -> None:
    vValues, dNow = _values(pDb, pProject, pLabel, pAccess, pLogs, pDays), now_utc()
    vLink = {"ILINKID": next_seq(pDb, "SE_MSTLINKS"), "IPROJID": pProject["IPROJID"], **vValues, "VNONCE": secrets.token_urlsafe(12), "ANAMES": [],
             "BACTIVE": "Y", "ICREATOR": pUser["IUSERID"], "VCREATOR": pUser["VDISPNAME"], "DCREATED": dNow}
    pDb[sCOL_LINKS].insert_one(vLink)
    _note(pDb, pUser, pProject, "LINK_CREATED", vLink["ILINKID"], "", _text(vLink))


def update_link(pDb, pUser: dict, pProject: dict, pLinkId: int, pLabel: str, pAccess: str, pLogs: list[str], pDays: int | None) -> None:
    """pDays kosong = masa berlakunya tidak diubah. Alamat link tetap sama."""
    vLink = find_link(pDb, pProject, pLinkId)
    vNew = _values(pDb, pProject, pLabel, pAccess, pLogs, pDays, pLinkId)
    pDb[sCOL_LINKS].update_one({"ILINKID": pLinkId}, {"$set": vNew})
    if _text(vLink) != _text({**vLink, **vNew}):
        _note(pDb, pUser, pProject, "LINK_CHANGED", pLinkId, _text(vLink), _text({**vLink, **vNew}))


def renew_link(pDb, pUser: dict, pProject: dict, pLinkId: int) -> None:
    """Alamat baru. Alamat lama dan semua orang yang sedang masuk lewat link ini langsung ditolak."""
    vLink = find_link(pDb, pProject, pLinkId)
    pDb[sCOL_LINKS].update_one({"ILINKID": pLinkId}, {"$set": {"VNONCE": secrets.token_urlsafe(12), "ANAMES": [], "DUPDATED": now_utc()}})
    _note(pDb, pUser, pProject, "LINK_RENEWED", pLinkId, vLink["VLABEL"], "New address")


def close_link(pDb, pUser: dict, pProject: dict, pLinkId: int) -> None:
    vLink = find_link(pDb, pProject, pLinkId)
    pDb[sCOL_LINKS].update_one({"ILINKID": pLinkId}, {"$set": {"BACTIVE": "N", "DUPDATED": now_utc()}})
    _note(pDb, pUser, pProject, "LINK_CLOSED", pLinkId, _text(vLink), "")


# =========================
# SISI CLIENT
# =========================
def guest_res(pDb, pLink: dict, pName: str | None) -> dict:
    """Sebelum mengetik nama, yang terlihat hanya nama project dan label link."""
    vProject = pDb[sCOL_PROJECTS].find_one({"IPROJID": pLink["IPROJID"]})
    vOut = {"Project": vProject["VPROJNM"], "Label": pLink["VLABEL"], "Name": pName}
    return vOut if not pName else {**vOut, "ProjectId": pLink["IPROJID"], "Code": vProject["VPROJCD"], "Color": color_of(vProject), "Access": pLink["VACCESS"]}


def touch(pDb, pLink: dict, pName: str) -> None:
    vSet = {"$set": {"DLASTUSED": now_utc()}}
    if pName not in (pLink.get("ANAMES") or []) and len(pLink.get("ANAMES") or []) < nMAX_NAMES:
        vSet["$addToSet"] = {"ANAMES": pName}
    pDb[sCOL_LINKS].update_one({"ILINKID": pLink["ILINKID"]}, vSet)


def join(pDb, pLink: dict, pName: str) -> str:
    sName = _clean(pName, nMAX_NAME)
    touch(pDb, pLink, sName)
    write_audit(pDb, None, "LINK_JOINED", "LINK", pLink["ILINKID"], {"Name": sName})
    return sName
