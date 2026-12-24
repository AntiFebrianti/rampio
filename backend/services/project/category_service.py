# =========================
# KATEGORI PROJECT (Admin): Finance = FNC, Sales = SLS, ... Disimpan satu baris di MSTCONFIGS.
# Project Category ID (FNC-00001) disusun dari kode kategori + nomor urut, jadi kode kategori terkunci selama masih dipakai project (termasuk yang di Trash). Namanya selalu bisa diubah.
# Nomor disimpan per kategori di project (ONUMBERS): tidak pernah dipakai project lain, dan project yang kembali ke kategori lamanya mendapat nomor lamanya.
# =========================
import re
import secrets

from core.audit import write_audit
from core.database import sCOL_CONFIGS, sCOL_PROJECTS, sCOL_SEQS
from core.errors import AppError
from core.sequence import next_seq
from core.timeutil import now_utc

sCONFIG = "PROJECT_CATEGORIES"
nMAX = 50
_reCODE = re.compile(r"^[A-Z][A-Z0-9]{1,4}$")
# Id tetap selamanya. Name selalu bisa diubah Admin, Code hanya selama belum ada project-nya
aDEFAULTS = [{"Id": s, "Code": s, "Name": sName} for s, sName in (
    ("INV", "Inventory"), ("FNC", "Finance"), ("SLS", "Sales"), ("LOG", "Logistics"), ("ADM", "Administration"), ("PRC", "Purchasing"), ("OTH", "Others"))]


def load(pDb) -> list[dict]:
    v = pDb[sCOL_CONFIGS].find_one({"VCONFCD": sCONFIG})
    return v["AVALUES"] if v else aDEFAULTS


def _seq(pId: str) -> str:
    return f"SE_PROJCAT_{pId}"


def _full(pCode: str, pNumber: int) -> str:
    return f"{pCode}-{pNumber:05d}"


def category_res(pCats: list[dict], pProject: dict) -> dict:
    """Kosong = belum dikategorikan (project dari sebelum kategori ada)."""
    for i, v in enumerate(pCats):
        if v["Id"] == pProject.get("VCATID"):
            return {"Category": {**v, "Order": i}, "CategoryId": _full(v["Code"], pProject["ONUMBERS"][v["Id"]])}
    return {"Category": None, "CategoryId": ""}


def assign(pDb, pProject: dict, pId: str) -> dict:
    """Isian project untuk kategori ini. Kategori kosong = tanpa kategori."""
    if not pId:
        return {"VCATID": ""}
    if not any(v["Id"] == pId for v in load(pDb)):
        raise AppError(422, "CAT_GONE")
    vNumbers = dict(pProject.get("ONUMBERS") or {})
    while pId not in vNumbers:
        iNumber = next_seq(pDb, _seq(pId))
        if not pDb[sCOL_PROJECTS].find_one({f"ONUMBERS.{pId}": iNumber}, {"IPROJID": 1}):  # bisa sudah terpakai project yang dipulihkan dari cadangan
            vNumbers[pId] = iNumber
    return {"VCATID": pId, "ONUMBERS": vNumbers}


def list_categories(pDb, pUser: dict | None = None) -> list[dict]:
    """Next = perkiraan ID project berikutnya. Used termasuk project di Trash, karena bisa dipulihkan."""
    aCats = load(pDb)
    if pUser and pUser["VROLE"] != "ADMIN":  # jumlah project di kategori lain bukan urusan anggota
        return aCats
    vSeqs = {v["VSEQNM"]: v["ISEQVAL"] for v in pDb[sCOL_SEQS].find({"VSEQNM": {"$in": [_seq(v["Id"]) for v in aCats]}})}
    aUsed = [v["VCATID"] for v in pDb[sCOL_PROJECTS].find({"VCATID": {"$nin": [None, ""]}}, {"VCATID": 1})]
    return [{**v, "Next": _full(v["Code"], vSeqs.get(_seq(v["Id"]), 0) + 1), "Used": aUsed.count(v["Id"])} for v in aCats]


def save(pDb, pAdmin: dict, pItems: list[dict]) -> list[dict]:
    """Daftar lengkap sesuai urutannya. Tanpa Id = kategori baru. Yang tidak dikirim = dihapus, dan hanya boleh bila tidak dipakai."""
    vHave = {v["Id"]: v for v in list_categories(pDb)}
    aNew = []
    for v in pItems:
        sName, sCode = " ".join(v["name"].split()), v["code"].strip().upper()
        if not 1 <= len(sName) <= 30:
            raise AppError(422, "CAT_NAME")
        if not _reCODE.match(sCode):
            raise AppError(422, "CAT_CODE")
        if v["id"] and v["id"] not in vHave:
            raise AppError(409, "CAT_GONE")
        if v["id"] and vHave[v["id"]]["Used"] and sCode != vHave[v["id"]]["Code"]:
            raise AppError(409, "CAT_LOCKED", s=vHave[v["id"]]["Name"], n=vHave[v["id"]]["Used"])
        aNew.append({"Id": v["id"] or f"K{secrets.token_hex(4)}", "Code": sCode, "Name": sName})
    for sKey in ("Id", "Code", "Name"):
        aAll = [v[sKey].casefold() for v in aNew]
        if len(set(aAll)) < len(aAll):
            raise AppError(409, "CAT_SAME")
    aIds = {v["Id"] for v in aNew}
    for v in vHave.values():
        if v["Id"] not in aIds and v["Used"]:
            raise AppError(409, "CAT_USED", s=v["Name"], n=v["Used"])
    pDb[sCOL_CONFIGS].update_one({"VCONFCD": sCONFIG}, {"$set": {"AVALUES": aNew, "DUPDATED": now_utc()}}, upsert=True)
    write_audit(pDb, pAdmin["IUSERID"], "CATEGORIES_CHANGED", "CONFIG", None, {"Codes": ", ".join(v["Code"] for v in aNew)})
    return list_categories(pDb)
