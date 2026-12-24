# TES HAPUS & PULIHKAN PROJECT: semua jalur tertutup seketika, dan semuanya kembali saat dipulihkan
from tests.test_guest import fnLink  # noqa: F401
from tests.test_records import code, data, fnAdd  # noqa: F401


def test_delete_and_restore(vAdmin, fnProject, fnMember, fnAdd, fnLink):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    _, vSari = fnMember("sari", iOne, iTwo, pAccess="MANAGE")
    fnAdd(iOne)
    _, vGuest, sGuest = fnLink(iOne, ["SIT"])
    sFeed = data(vAdmin.post(f"/api/projects/{iOne}/records/SIT/feed"))["Path"]
    sUrl = f"/api/projects/{iOne}"
    assert vAdmin.get(sFeed).status_code == 200 == vGuest.get(f"{sGuest}/records/SIT").status_code
    assert vSari.post(f"{sUrl}/delete", json={"code": "ONE"}).status_code == 403
    assert code(vAdmin.post(f"{sUrl}/delete", json={"code": "TWO"})) == "PROJECT_CODE_WRONG"
    data(vAdmin.post(f"{sUrl}/delete", json={"code": " one "}))
    for c in (vAdmin, vSari):
        assert [v["Code"] for v in data(c.get("/api/projects"))] == ["TWO"]
        assert c.get(f"{sUrl}/records/SIT").status_code == 404
    assert vGuest.get(f"{sGuest}/records/SIT").status_code in (401, 403, 404)
    assert vAdmin.get(sFeed).status_code >= 400
    assert code(vAdmin.post("/api/projects", json={"name": "X", "code": "ONE"})) == "PROJECT_CODE_DELETED"
    aGone = data(vAdmin.get("/api/projects/deleted/list"))
    assert [(v["Code"], v["DeletedBy"]) for v in aGone] == [("ONE", "Admin Satu")]
    assert vSari.get("/api/projects/deleted/list").status_code == 403 == vSari.post(f"/api/projects/deleted/{iOne}/restore").status_code
    data(vAdmin.post(f"/api/projects/deleted/{iOne}/restore"))
    assert len(data(vSari.get(f"{sUrl}/records/SIT"))["Rows"]) == 1 and len(data(vGuest.get(f"{sGuest}/records/SIT"))["Rows"]) == 1
    assert vAdmin.post(f"/api/projects/deleted/{iTwo}/restore").status_code == 404
