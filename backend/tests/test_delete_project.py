# TES HAPUS & PULIHKAN PROJECT: semua jalur tertutup seketika, dan semuanya kembali saat dipulihkan
from datetime import timedelta

from core.database import get_client, sCOL_BLOBS, sCOL_FILES, sCOL_PROJECTS, sCOL_SEQS
from core.errors import AppError
from core.timeutil import now_utc
from scripts import go_online
from services.project import trash
from tests.test_guest import fnLink  # noqa: F401
from tests.test_files import pack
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
    aGone = data(vAdmin.get("/api/projects/trash/list"))
    assert [(v["Code"], v["DeletedBy"]) for v in aGone] == [("ONE", "Admin Satu")]
    assert vSari.get("/api/projects/trash/list").status_code == 403 == vSari.post(f"/api/projects/trash/{iOne}/restore").status_code
    data(vAdmin.post(f"/api/projects/trash/{iOne}/restore"))
    assert len(data(vSari.get(f"{sUrl}/records/SIT"))["Rows"]) == 1 and len(data(vGuest.get(f"{sGuest}/records/SIT"))["Rows"]) == 1
    assert vAdmin.post(f"/api/projects/trash/{iTwo}/restore").status_code == 404


# =========================
# HAPUS PERMANEN
# =========================
def _days_ago(pDb, pProjectId: int, pDays: float):
    pDb[sCOL_PROJECTS].update_one({"IPROJID": pProjectId}, {"$set": {"DDELETED": now_utc() - timedelta(days=pDays)}})


def _fill(pDb, vAdmin, fnAdd, pProjectId: int, pRefs: list[str]) -> None:
    vRow = fnAdd(pProjectId)["Row"]
    for s in pRefs:
        aFiles = data(vAdmin.post(f"/api/projects/{pProjectId}/records/SIT/{vRow['RowId']}/files?group=PROBLEM", content=pack()))
        pDb[sCOL_FILES].update_one({"IFILEID": aFiles[-1]["FileId"]}, {"$set": {"VCLOUDID": s}})


def _left(pDb, pProjectId: int) -> list[str]:
    """Tabel yang masih memuat baris project ini, tabel apa pun"""
    return [s for s in pDb.list_collection_names() if pDb[s].find_one({"IPROJID": pProjectId})]


def test_purge_by_hand(vDb, vAdmin, fnProject, fnMember, fnAdd, fnLink, monkeypatch):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    _, vSari = fnMember("sari", iOne, iTwo, pAccess="MANAGE")
    fnLink(iOne, ["SIT"])
    _fill(vDb, vAdmin, fnAdd, iOne, ["a.png", "b.png", "c.png"])
    _fill(vDb, vAdmin, fnAdd, iTwo, ["z.png"])
    get_client()["DBMYDFM"][sCOL_FILES].insert_one({"IFILEID": 1, "IPROJID": 9, "VCLOUDID": "b.png"})  # salinan online memakai gambar yang sama
    sPurge = f"/api/projects/trash/{iOne}/purge"
    assert code(vAdmin.post(sPurge, json={"code": "ONE"})) == "PROJECT_MISSING"  # harus lewat Trash dulu
    data(vAdmin.post(f"/api/projects/{iOne}/delete", json={"code": "ONE"}))
    assert vSari.post(sPurge, json={"code": "ONE"}).status_code == 403 and code(vAdmin.post(sPurge, json={"code": "TWO"})) == "PROJECT_CODE_WRONG"
    aCloud = []
    monkeypatch.setattr(trash, "nSTEP", 2)
    monkeypatch.setattr(trash.cloud, "is_on", lambda: True)

    def down(_):
        raise AppError(503, "CLOUD_DOWN")
    monkeypatch.setattr(trash.cloud, "delete", down)
    assert code(vAdmin.post(sPurge, json={"code": "ONE"})) == "CLOUD_DOWN" and vDb[sCOL_FILES].count_documents({"IPROJID": iOne}) == 3
    # Sudah mulai dihapus: tidak bisa dipulihkan, hanya bisa dilanjutkan
    assert vAdmin.post(f"/api/projects/trash/{iOne}/restore").status_code == 404
    monkeypatch.setattr(trash.cloud, "delete", aCloud.append)
    assert [data(vAdmin.post(sPurge, json={"code": "one"})) for _ in range(3)] == [{"Done": False, "Left": 1}, {"Done": False, "Left": 0}, {"Done": True, "Left": 0}]
    assert sorted(aCloud) == ["a.png", "c.png"]
    assert _left(vDb, iOne) == [] and len(_left(vDb, iTwo)) >= 6 and vDb[sCOL_FILES].count_documents({}) == 1 == vDb[sCOL_BLOBS].count_documents({})
    assert not vDb[sCOL_SEQS].find_one({"VSEQNM": {"$regex": f"_{iOne}$"}})
    assert data(vAdmin.get("/api/projects/trash/list")) == [] and len(data(vSari.get(f"/api/projects/{iTwo}/records/SIT"))["Rows"]) == 1
    assert fnProject("ONE") not in (iOne, iTwo)  # kodenya bebas lagi


def test_purge_after_30_days(vDb, vAdmin, fnProject, fnAdd, fnClient):  # noqa: F811
    aIds = [fnProject(s) for s in ("ONE", "TWO", "TRI")]
    for i, s in zip(aIds[:2], ("ONE", "TWO")):
        fnAdd(i)
        data(vAdmin.post(f"/api/projects/{i}/delete", json={"code": s}))
    assert [v["DaysLeft"] for v in data(vAdmin.get("/api/projects/trash/list"))] == [30, 30]
    _days_ago(vDb, aIds[0], 30.01)
    _days_ago(vDb, aIds[1], 29.5)
    vReply = fnClient().get("/api/cron/trash")  # Vercel memanggil tanpa login
    assert vReply.status_code == 200 and vReply.json()["Data"] is None
    assert _left(vDb, aIds[0]) == [] and [(v["Code"], v["DaysLeft"]) for v in data(vAdmin.get("/api/projects/trash/list"))] == [("TWO", 1)]
    assert [v["Code"] for v in data(vAdmin.get("/api/projects"))] == ["TRI"]
    # Dipulihkan pada hari terakhir: tidak pernah ikut terhapus
    data(vAdmin.post(f"/api/projects/trash/{aIds[1]}/restore"))
    fnClient().get("/api/cron/trash")
    assert len(data(vAdmin.get(f"/api/projects/{aIds[1]}/records/SIT"))["Rows"]) == 1


def test_tables_match_go_online():
    assert set(go_online.aBY_PROJECT) - {sCOL_PROJECTS} <= set(trash.aTABLES)
