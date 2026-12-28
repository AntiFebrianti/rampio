# =========================
# TES GANTI USERNAME: 3 kali untuk user sendiri, tanpa batas untuk Admin, tetap unik, dan tercatat
# =========================
from concurrent.futures import ThreadPoolExecutor

import pytest

from core.database import sCOL_USERS
from tests.conftest import sPASS
from tests.test_records import code, data, fnAdd  # noqa: F401

sURL = "/api/auth/username"


def rename(pClient, pName, pPassword=sPASS):
    return pClient.put(sURL, json={"username": pName, "password": pPassword})


def left(pClient):
    return data(pClient.get("/api/auth/status"))["User"]["RenamesLeft"]


@pytest.fixture()
def vSari(fnProject, fnMember):
    iOne = fnProject("ONE")
    return *fnMember("sari", iOne), iOne


def test_three_times_then_admin(vAdmin, vSari, fnClient, fnLogin, fnAdd):  # noqa: F811
    iUser, c, iOne = vSari
    data(c.put("/api/auth/alias", json={"text": "SR", "fix": False}))
    vRow = fnAdd(iOne)["Row"]
    data(c.put(f"/api/projects/{iOne}/records/SIT/{vRow['RowId']}", json={"changes": {"Title": "Baru"}, "base": {"Title": vRow["Title"]}}))
    assert left(c) == 3
    for n, s in enumerate(("sari.a", "SARI.B", "sari_c"), 1):
        v = data(rename(c, s))["User"]
        assert (v["Username"], v["RenamesLeft"]) == (s.lower(), 3 - n)
    assert code(rename(c, "sari.d")) == "USERNAME_LIMIT"
    # Sesi lama tetap berjalan. Login memakai username baru atau email, username lama tidak lagi
    assert c.get("/api/projects").status_code == 200 and fnLogin("sari_c") and fnLogin("SARI_C") and fnLogin("sari@example.com")
    assert fnClient().post("/api/auth/login", json={"identity": "sari", "password": sPASS}).status_code == 401
    # Admin tanpa batas dan tidak menambah hitungan
    aUsers = data(vAdmin.put(f"/api/users/{iUser}/username", json={"username": "sari.w"}))
    assert next(v for v in aUsers if v["UserId"] == iUser)["Username"] == "sari.w"
    vHist = data(vAdmin.get(f"/api/users/{iUser}/username"))
    assert vHist["Left"] == 0 and [(v["Old"], v["New"], v["By"], v["Count"]) for v in vHist["Rows"]] == [
        ("sari_c", "sari.w", "Admin Satu", 0), ("sari.b", "sari_c", "Sari", 3), ("sari.a", "sari.b", "Sari", 2), ("sari", "sari.a", "Sari", 1)]
    # History project tetap memakai nama orangnya
    assert "Sari" in {v["User"] for v in data(vAdmin.get(f"/api/projects/{iOne}/edits?item={vRow['Id']}"))["Rows"]}


def test_unique_and_old_names_reserved(vAdmin, vSari, fnMember, fnRegister, fnProject):
    iUser, c, _ = vSari
    _, b = fnMember("budi", fnProject("TWO"))
    assert code(rename(c, "BUDI")) == "USERNAME_TAKEN" == code(vAdmin.put(f"/api/users/{iUser}/username", json={"username": "Budi"}))
    assert code(rename(c, "Sari")) == "USERNAME_SAME"
    assert rename(c, "sari.w").status_code == 200
    assert code(rename(b, "sari")) == "USERNAME_TAKEN" and fnRegister("sari").status_code == 409  # username lama tidak bisa diambil orang lain
    assert data(rename(c, "sari"))["User"]["RenamesLeft"] == 1  # pemiliknya boleh kembali
    for s in ("ab", "a b c", "sari@x", "", "x" * 31, "<b>", "sari\u0000"):
        assert code(rename(c, s)) == "USERNAME_INVALID", s


def test_password_and_rights(vAdmin, vSari, fnClient):
    iUser, c, _ = vSari
    assert code(rename(c, "sari.w", "Salah-Besar_1")) == "PW_WRONG" and left(c) == 3
    assert code(rename(c, "kopi")) == "USERNAME_IN_PW" and left(c) == 3
    assert fnClient().put(sURL, json={"username": "x.y.z", "password": sPASS}).status_code == 401
    assert c.get(f"/api/users/{iUser}/username").status_code == 403 == c.put(f"/api/users/{iUser}/username", json={"username": "abc"}).status_code
    assert code(vAdmin.put("/api/users/999/username", json={"username": "abc"})) == "USER_MISSING"
    data(c.put(sURL, json={"username": "sari.x", "password": sPASS, "INAMECNT": -9, "role": "ADMIN"}))  # field tambahan diabaikan
    assert left(c) == 2 and data(c.get("/api/auth/status"))["User"]["Role"] == "MEMBER"


def test_two_at_once_count_once(vDb, vSari):
    iUser, c, _ = vSari
    with ThreadPoolExecutor(4) as vPool:
        aCodes = [r.status_code for r in vPool.map(lambda n: rename(c, f"sari.{n}"), range(4))]
    assert vDb[sCOL_USERS].find_one({"IUSERID": iUser})["INAMECNT"] == aCodes.count(200) <= 3


def test_language_default_is_english(vDb, vSari):
    iUser, c, _ = vSari
    vDb[sCOL_USERS].update_one({"IUSERID": iUser}, {"$unset": {"VLANG": ""}})
    assert data(c.get("/api/auth/status"))["User"]["Lang"] == "EN"
