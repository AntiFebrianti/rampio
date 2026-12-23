# =========================
# TES ALIAS & LABEL TIM: field PIC memakai "AS (TOP)", riwayat tetap nama lengkap
# =========================
from tests.test_records import code, data, edit, fnAdd  # noqa: F401


def pics(pClient, pProject) -> list[str]:
    return [v["Pic"] for v in data(pClient.get(f"/api/projects/{pProject}/records/SIT"))["Rows"]]


def test_alias_and_team(vAdmin, fnProject, fnMember, fnAdd):  # noqa: F811
    iOne = fnProject("ONE")
    iSari, vSari = fnMember("sari", iOne)
    v = fnAdd(iOne)["Row"]
    data(edit(vSari, iOne, v, Status="PASSED"))
    fnAdd(iOne, Title="Bersama", Status="PASSED", Pic="Sari, Sari Dewi")
    assert pics(vAdmin, iOne) == ["Sari", "Sari, Sari Dewi"]
    assert data(vAdmin.get("/api/users/team")) == {"Label": ""} and vSari.put("/api/users/team", json={"text": "TOP"}).status_code == 403
    # Tanpa fix: data lama tetap, isian baru memakai label
    assert data(vAdmin.put("/api/users/team", json={"text": " TOP "})) == {"Label": "TOP"}
    v = fnAdd(iOne, Title="Tiga")["Row"]
    v = data(edit(vSari, iOne, v, Status="FAILED", Actual="x"))["Row"]
    assert v["Pic"] == "Sari (TOP)" and pics(vAdmin, iOne)[0] == "Sari"
    # Dengan fix: hanya nama yang persis sama yang ikut berganti
    aUsers = data(vAdmin.put(f"/api/users/{iSari}/alias", json={"text": "SR", "fix": True}))
    assert next(u for u in aUsers if u["UserId"] == iSari)["Alias"] == "SR"
    assert pics(vAdmin, iOne) == ["Sari", "Sari, Sari Dewi", "SR (TOP)"]
    data(vAdmin.put("/api/users/team", json={"text": "IT", "fix": True}))
    assert pics(vAdmin, iOne)[2] == "SR (IT)"
    v = data(edit(vSari, iOne, {**v, "Pic": "SR (IT)"}, RetestStatus="DONE", Solution="ok"))["Row"]
    assert v["PicSolving"] == "SR (IT)"
    aEdits = data(vAdmin.get(f"/api/projects/{iOne}/edits?item={v['Id']}"))["Rows"]
    assert {e["User"] for e in aEdits} == {"Sari", "Admin Satu"} and v["CreatedBy"] == "Admin Satu"


def test_first_label_updates_old_names(vAdmin, fnProject, fnMember, fnAdd):  # noqa: F811
    iOne = fnProject("ONE")
    _, vSari = fnMember("sari", iOne)
    data(edit(vSari, iOne, fnAdd(iOne)["Row"], Status="PASSED"))
    fnAdd(iOne, Title="Bersama", Status="PASSED", Pic="Sari, Sari Dewi")
    data(vAdmin.put("/api/users/team", json={"text": "TOP", "fix": True}))
    assert pics(vAdmin, iOne) == ["Sari (TOP)", "Sari (TOP), Sari Dewi"]


def test_names_never_collide(vAdmin, fnProject, fnMember):
    iOne = fnProject("ONE")
    iSari, _ = fnMember("sari", iOne)
    iBudi, _ = fnMember("budi", iOne)
    data(vAdmin.put(f"/api/users/{iSari}/alias", json={"text": "AS"}))
    assert code(vAdmin.put(f"/api/users/{iBudi}/alias", json={"text": "as"})) == "ALIAS_TAKEN" == code(vAdmin.put(f"/api/users/{iBudi}/alias", json={"text": "Sari"}))
    assert code(vAdmin.put(f"/api/users/{iBudi}/alias", json={"text": "x" * 21})) == "ALIAS_LONG"
    data(vAdmin.put(f"/api/users/{iSari}/alias", json={"text": ""}))
    # Label tim dan label link client tidak boleh sama
    data(vAdmin.put("/api/users/team", json={"text": "TOP"}))
    vLink = {"label": "top", "access": "EDIT", "logs": ["SIT"]}
    assert code(vAdmin.post(f"/api/projects/{iOne}/links", json=vLink)) == "LINK_TEAM"
    data(vAdmin.post(f"/api/projects/{iOne}/links", json={**vLink, "label": "Finance"}))
    assert code(vAdmin.put("/api/users/team", json={"text": "FINANCE"})) == "TEAM_TAKEN"


def test_member_sets_own_alias(vAdmin, fnProject, fnMember, fnAdd):  # noqa: F811
    iOne = fnProject("ONE")
    _, vSari = fnMember("sari", iOne)
    _, vBudi = fnMember("budi", iOne)
    data(edit(vSari, iOne, fnAdd(iOne)["Row"], Status="PASSED"))
    data(vAdmin.put("/api/users/team", json={"text": "TOP", "fix": True}))
    data(vSari.put("/api/auth/alias", json={"text": "SR", "fix": True}))
    assert data(vSari.get("/api/auth/alias")) == {"Alias": "SR", "Team": "TOP"} and pics(vAdmin, iOne) == ["SR (TOP)"]
    assert code(vBudi.put("/api/auth/alias", json={"text": "sr"})) == "ALIAS_TAKEN"
    # Nama yang sudah dipakai di data tidak bisa digabung oleh Member
    fnAdd(iOne, Title="Dua", Status="PASSED", Pic="Dewi (TOP)")
    data(vSari.put("/api/auth/alias", json={"text": "Dewi", "fix": True}))
    assert pics(vAdmin, iOne) == ["SR (TOP)", "Dewi (TOP)"]


def test_reset_password(vDb, vAdmin, fnProject, fnMember, fnClient, fnLogin):
    iSari, vSari = fnMember("sari", fnProject("ONE"))
    iAdmin = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": "admin1"})["IUSERID"]
    assert vSari.post(f"/api/users/{iSari}/reset-link").status_code == 403
    assert code(vAdmin.post(f"/api/users/{iAdmin}/reset-link")) == "RESET_NOT_ACTIVE"
    sKey, sOther = (data(vAdmin.post(f"/api/users/{iSari}/reset-link"))["Key"] for _ in range(2))
    vAny = fnClient()
    assert data(vAny.post("/api/auth/reset/check", json={"key": sKey})) == {"Username": "sari"}
    iUser, sUntil, sSign = sKey.split("-", 2)
    for sBad in ("x", f"{iAdmin}-{sUntil}-{sSign}", f"{iUser}-{int(sUntil) + 9}-{sSign}", f"{iUser}-1000000000-{sSign}"):
        assert code(vAny.post("/api/auth/reset", json={"key": sBad, "password": "Teh-Manis_99"})) == "RESET_INVALID"
    assert vAny.post("/api/auth/reset", json={"key": sKey, "password": "pendek"}).status_code == 422
    data(vAny.post("/api/auth/reset", json={"key": sKey, "password": "Teh-Manis_99"}))
    # Sekali pakai, link lain ikut mati, perangkat lama keluar, dan password lama ditolak
    assert code(vAny.post("/api/auth/reset/check", json={"key": sKey})) == "RESET_INVALID" == code(vAny.post("/api/auth/reset/check", json={"key": sOther}))
    assert vSari.get("/api/projects").status_code == 401 and fnLogin("sari", "Teh-Manis_99").get("/api/projects").status_code == 200
    assert code(vAny.post("/api/auth/login", json={"identity": "sari", "password": "Kopi-Susu_77"})) == "LOGIN_FAILED"
