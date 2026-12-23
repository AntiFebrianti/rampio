# =========================
# TES AKSES & PERAN: lebih dari satu Admin, View / Edit per project
# =========================


def code(pResp) -> str:
    return pResp.json()["Data"]["Code"]


def user_of(pResp, pUserId: int) -> dict:
    return next(v for v in pResp.json()["Data"] if v["UserId"] == pUserId)


def test_view_and_edit_per_project(vDb, vAdmin, fnProject, fnMember):
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    iUser, vSari = fnMember("sari", iOne)
    vResp = vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iTwo: "VIEW"}})
    # Sel yang tidak dikirim tidak berubah (dua Admin tidak saling menimpa)
    assert user_of(vResp, iUser)["Access"] == {str(iOne): "EDIT", str(iTwo): "VIEW"}
    assert {v["Code"]: v["Access"] for v in vSari.get("/api/projects").json()["Data"]} == {"ONE": "EDIT", "TWO": "VIEW"}
    assert vSari.get(f"/api/projects/{iTwo}").json()["Data"]["Access"] == "VIEW"
    vResp = vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "NONE", iTwo: "NONE"}})
    assert user_of(vResp, iUser)["Access"] == {} and user_of(vResp, iUser)["Status"] == "ACTIVE"
    assert vSari.get("/api/projects").json()["Data"] == []
    assert vSari.get(f"/api/projects/{iOne}").status_code == 404
    assert code(vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "OWNER"}})) == "ACCESS_INVALID"


def test_access_before_matrix_counts_as_edit(vDb, vAdmin, fnProject, fnMember):
    iProject = fnProject("ONE")
    iUser, vSari = fnMember("sari", iProject)
    vDb["MYDFMESH_MSTMEMBERS"].update_one({"IUSERID": iUser}, {"$unset": {"VACCESS": ""}})
    assert vSari.get(f"/api/projects/{iProject}").json()["Data"]["Access"] == "EDIT"


def test_more_than_one_admin(vDb, vAdmin, fnProject, fnMember):
    iOne = fnProject("ONE")
    fnProject("TWO")
    iUser, vSari = fnMember("sari", iOne)
    iFirst = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": "admin1"})["IUSERID"]
    assert user_of(vAdmin.put(f"/api/users/{iUser}/role", json={"role": "ADMIN"}), iUser)["Role"] == "ADMIN"
    assert len(vSari.get("/api/projects").json()["Data"]) == 2  # berlaku langsung tanpa masuk ulang
    assert vSari.get("/api/users").status_code == 200
    # Peran sendiri tidak bisa diubah, tetapi Admin lain bisa
    assert code(vSari.put(f"/api/users/{iUser}/role", json={"role": "MEMBER"})) == "ROLE_SELF"
    assert vSari.put(f"/api/users/{iFirst}/role", json={"role": "MEMBER"}).status_code == 200
    assert vAdmin.get("/api/users").status_code == 403
    assert vAdmin.get("/api/projects").json()["Data"] == []  # bekas Admin mulai tanpa akses


def test_role_rules(vDb, vAdmin, fnProject, fnRegister, fnMember):
    iUser, vSari = fnMember("sari", fnProject("ONE"))
    fnRegister("budi")
    iBudi = vDb["MYDFMESH_MSTUSERS"].find_one({"VUSERNAME": "budi"})["IUSERID"]
    assert code(vAdmin.put(f"/api/users/{iBudi}/role", json={"role": "ADMIN"})) == "ROLE_NOT_ACTIVE"
    assert vAdmin.put(f"/api/users/{iUser}/role", json={"role": "OWNER"}).status_code == 422
    assert vAdmin.put("/api/users/999/role", json={"role": "ADMIN"}).status_code == 404
    assert vSari.put(f"/api/users/{iUser}/role", json={"role": "ADMIN"}).status_code == 403
