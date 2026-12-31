# =========================
# TES TRASH: data, gambar, log, link client, hak akses, hapus permanen sampai tuntas, dan hapus otomatis
# =========================
from datetime import timedelta

import pytest

from core.database import get_client
from core.timeutil import now_utc
from services.trash import trash_files, trash_service
from tests.test_cloud import vCloud  # noqa: F401
from tests.test_files import aPNG, pack
from tests.test_guest import fnLink  # noqa: F401
from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, edit, fnAdd  # noqa: F401

sT = "MYDFMESH_"


@pytest.fixture()
def vWorld(vDb, vAdmin, vCloud, fnProject, fnAdd):  # noqa: F811
    """ONE: 2 SIT (yang pertama bergambar 2), 2 issue. TWO tidak boleh pernah berubah."""
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    aSit = [fnAdd(iOne, Title=f"Skenario {n}")["Row"] for n in (1, 2)]
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    aIss = [add_issue(vAdmin, iOne, Title=f"Masalah {n}") for n in (1, 2)]
    sUrl = f"/api/projects/{iOne}"
    for s in ("PROBLEM", "FIX"):
        aFiles = data(vAdmin.post(f"{sUrl}/records/SIT/{aSit[0]['RowId']}/files?group={s}&name={s.lower()}.png", content=pack()))
    fnAdd(iTwo, Title="Punya TWO")
    return {"iOne": iOne, "iTwo": iTwo, "aSit": aSit, "aIss": aIss, "sUrl": sUrl, "aFiles": [v["FileId"] for v in aFiles]}


def items(pClient, pWorld):
    return {(v["Type"], v["Id"], v["Title"]): v for v in data(pClient.get(f"{pWorld['sUrl']}/trash"))}


def keys(pClient, pWorld):
    return [v["Key"] for v in data(pClient.get(f"{pWorld['sUrl']}/trash"))]


def act(pClient, pWorld, pDo, pKeys):
    return pClient.post(f"{pWorld['sUrl']}/trash/{pDo}", json={"keys": pKeys})


def titles(pClient, pWorld, pLog):
    return [v["Title"] for v in data(pClient.get(f"{pWorld['sUrl']}/records/{pLog}"))["Rows"]]


def dump(pDb, pFind):
    return sorted(repr(v) for s in pDb.list_collection_names() for v in pDb[s].find(pFind))


def test_row_out_and_back(vDb, vAdmin, vWorld):
    sUrl, vRow = vWorld["sUrl"], vWorld["aSit"][0]
    vNode = next(v for v in data(vAdmin.get(f"{sUrl}/master"))["Nodes"])
    data(vAdmin.delete(f"{sUrl}/records/SIT/{vRow['RowId']}"))
    v = items(vAdmin, vWorld)[("SIT", vRow["Id"], "Skenario 1")]
    assert (v["DaysLeft"], v["DeletedBy"], v["Pictures"], v["Purging"]) == (30, "Admin Satu", 2, False)
    assert titles(vAdmin, vWorld, "SIT") == ["Skenario 2"]
    # Nilai Master yang sempat dihapus karena tidak dipakai lagi ikut kembali
    vDb[f"{sT}MSTNODES"].delete_many({"IPROJID": vWorld["iOne"]})
    assert data(act(vAdmin, vWorld, "restore", [v["Key"]])) == {"Done": 1, "Failed": []}
    assert titles(vAdmin, vWorld, "SIT") == ["Skenario 1", "Skenario 2"] and keys(vAdmin, vWorld) == []
    assert vNode["Name"] in [x["Name"] for x in data(vAdmin.get(f"{sUrl}/master"))["Nodes"]]
    assert vAdmin.get(f"{sUrl}/records/SIT/files/{vWorld['aFiles'][0]}").content == aPNG
    vDoc = vDb[f"{sT}TXNSCENARIOS"].find_one({"ISCENID": vRow["RowId"]})
    assert not set(trash_service.aSTAMP) & set(vDoc)
    assert data(act(vAdmin, vWorld, "restore", [v["Key"]]))["Done"] == 0  # sudah tidak di Trash


def test_picture_out_and_back(vDb, vAdmin, vCloud, vWorld):  # noqa: F811
    sLog, (iA, iB) = f"{vWorld['sUrl']}/records/SIT", vWorld["aFiles"]
    data(vAdmin.delete(f"{sLog}/files/{iA}"))
    assert vAdmin.get(f"{sLog}/files/{iA}").status_code == 404 and len(vCloud.vItems) == 2
    (sKey,) = keys(vAdmin, vWorld)
    data(vAdmin.delete(f"{sLog}/{vWorld['aSit'][0]['RowId']}"))
    vFail = data(act(vAdmin, vWorld, "restore", [sKey]))
    assert vFail["Done"] == 0 and vWorld["aSit"][0]["Id"] in vFail["Failed"][0]["Message"]  # datanya dulu
    assert data(act(vAdmin, vWorld, "restore", keys(vAdmin, vWorld)))["Done"] == 2  # bersamaan: urutannya diatur sendiri
    assert data(vAdmin.get(sLog))["Rows"][0]["Files"] == 2 and vAdmin.get(f"{sLog}/files/{iA}").content == aPNG
    # Hapus permanen satu gambar: yang lain, datanya, dan riwayat lain tetap ada
    data(vAdmin.delete(f"{sLog}/files/{iA}"))
    assert data(act(vAdmin, vWorld, "purge", keys(vAdmin, vWorld))) == {"Done": 1, "Left": []}
    assert len(vCloud.vItems) == 1 and vDb[f"{sT}TXNBLOBS"].count_documents({}) == 1 and vAdmin.get(f"{sLog}/files/{iB}").content == aPNG
    sEdits = str(data(vAdmin.get(f"{vWorld['sUrl']}/edits")))
    assert "problem.png" not in sEdits and "fix.png" in sEdits and "Skenario 1" in sEdits


def test_purge_row_leaves_nothing(vDb, vAdmin, vCloud, vWorld):  # noqa: F811
    iOne, iTwo, vRow = vWorld["iOne"], vWorld["iTwo"], vWorld["aSit"][0]
    aTwo, sLog = dump(vDb, {"IPROJID": iTwo}), f"{vWorld['sUrl']}/records/SIT"
    data(vAdmin.delete(f"{sLog}/files/{vWorld['aFiles'][0]}"))  # satu gambarnya dihapus lebih dulu
    data(edit(vAdmin, iOne, vRow, Title="Rahasia lama"))
    data(vAdmin.delete(f"{sLog}/{vRow['RowId']}"))
    vDb[f"{sT}TXNNOTIFS"].insert_one({"INOTIFID": 99, "IPROJID": iOne, "IUSERID": 1, "OARGS": {"Id": vRow["Id"], "Title": "Rahasia lama"}})
    sKey = items(vAdmin, vWorld)[("SIT", vRow["Id"], "Rahasia lama")]["Key"]
    assert data(act(vAdmin, vWorld, "purge", [sKey]))["Left"] == []
    assert vCloud.vItems == {} and vDb[f"{sT}TXNBLOBS"].count_documents({}) == 0 == vDb[f"{sT}TXNTRASH"].count_documents({})
    aAll = str(dump(vDb, {}))
    assert "Rahasia lama" not in aAll and "Skenario 1" not in aAll and "Skenario 2" in aAll
    aNote = [v for v in data(vAdmin.get(f"{vWorld['sUrl']}/edits"))["Rows"] if v["Id"] == vRow["Id"]]
    assert [(v["Field"], v["OldValue"], v["NewValue"]) for v in aNote] == [("Deleted permanently", "", "")]
    assert dump(vDb, {"IPROJID": iTwo}) == aTwo


def test_log_with_contents(vDb, vAdmin, vCloud, vWorld, fnMember):  # noqa: F811
    sUrl, vRow = vWorld["sUrl"], vWorld["aSit"][1]
    data(vAdmin.delete(f"{sUrl}/records/SIT/{vRow['RowId']}"))  # sudah di Trash sendiri sebelum log-nya dihapus
    assert [v["Code"] for v in data(vAdmin.delete(f"{sUrl}/logs/SIT"))] == ["ISS"]
    v = items(vAdmin, vWorld)
    assert (v[("Log", "SIT", "SIT")]["Rows"], v[("Log", "SIT", "SIT")]["Pictures"]) == (1, 2)
    sLog, sRow = v[("Log", "SIT", "SIT")]["Key"], v[("SIT", vRow["Id"], "Skenario 2")]["Key"]
    assert vAdmin.get(f"{sUrl}/records/SIT").status_code == 404
    assert data(act(vAdmin, vWorld, "restore", [sRow]))["Done"] == 0
    assert code(vAdmin.post(f"{sUrl}/logs", json={"name": "SIT baru", "code": "SIT", "type": "SIT"})) == "LOG_CODE_TRASH"
    add_log(vAdmin, vWorld["iOne"], "ST2", "SIT", "SIT")  # nama yang sama, kode lain
    assert data(act(vAdmin, vWorld, "restore", [sLog]))["Done"] == 1
    assert {(x["Code"], x["Name"], x["Total"]) for x in data(vAdmin.get(f"{sUrl}/logs"))} == {("ISS", "List Issue", 2), ("ST2", "SIT", 0), ("SIT", "SIT (2)", 1)}
    assert titles(vAdmin, vWorld, "SIT") == ["Skenario 1"] and keys(vAdmin, vWorld) == [sRow]
    # Sekarang sampai habis, sedikit demi sedikit
    data(vAdmin.delete(f"{sUrl}/logs/SIT"))
    aLeft = [k for k in keys(vAdmin, vWorld) if k != sRow]
    pUser, vProject = {"IUSERID": 1, "VDISPNAME": "A"}, {"IPROJID": vWorld["iOne"], "sAccess": "MANAGE"}
    trash_files_step, trash_files.nSTEP = trash_files.nSTEP, 1
    try:
        nTurns = 0
        while aLeft:
            aLeft = trash_service.purge(vDb, pUser, vProject, aLeft, 0)["Left"]
            nTurns += 1
            assert not aLeft or data(act(vAdmin, vWorld, "restore", aLeft))["Done"] == 0  # yang sudah mulai dihapus tidak bisa kembali
    finally:
        trash_files.nSTEP = trash_files_step
    assert nTurns >= 3 and vCloud.vItems == {} and keys(vAdmin, vWorld) == []
    assert "Skenario" not in str(dump(vDb, {})) and titles(vAdmin, vWorld, "ISS") == ["Masalah 1", "Masalah 2"]
    add_log(vAdmin, vWorld["iOne"], "SIT", "SIT", "SIT lagi")  # kodenya bebas, nomornya tetap lanjut


def test_linked_issues(vAdmin, vWorld):
    sUrl, vA = vWorld["sUrl"], vWorld["aIss"][0]
    add_log(vAdmin, vWorld["iOne"], "TRN", "OTHER", "Training")
    vRow = add_issue(vAdmin, vWorld["iOne"], "TRN", Title="Sama dengan yang lama", DuplicateOf=vA["Id"])
    assert code(vAdmin.delete(f"{sUrl}/records/ISS/{vA['RowId']}")) == "ISS_LINKED" and code(vAdmin.delete(f"{sUrl}/logs/ISS")) == "LOG_LINKED"
    # Log yang menunjuk issue itu di Trash, lalu issue-nya juga
    data(vAdmin.delete(f"{sUrl}/logs/TRN"))
    (sLog,) = keys(vAdmin, vWorld)
    data(vAdmin.delete(f"{sUrl}/records/ISS/{vA['RowId']}"))
    vFail = data(act(vAdmin, vWorld, "restore", [sLog]))
    assert vFail["Done"] == 0 and vA["Id"] in vFail["Failed"][0]["Message"]
    sIssue = next(k for k in keys(vAdmin, vWorld) if k != sLog)
    assert data(act(vAdmin, vWorld, "restore", [sIssue]))["Done"] == 1 == data(act(vAdmin, vWorld, "restore", [sLog]))["Done"]
    # Data yang menunjuk issue itu di Trash
    data(vAdmin.delete(f"{sUrl}/records/TRN/{vRow['RowId']}"))
    (sRow,) = keys(vAdmin, vWorld)
    data(vAdmin.delete(f"{sUrl}/records/ISS/{vA['RowId']}"))
    assert data(act(vAdmin, vWorld, "restore", [sRow]))["Done"] == 0
    # Issue-nya terhapus permanen: datanya tetap bisa kembali, rujukannya dikosongkan
    data(act(vAdmin, vWorld, "purge", [k for k in keys(vAdmin, vWorld) if k != sRow]))
    assert data(act(vAdmin, vWorld, "restore", [sRow]))["Done"] == 1
    assert data(vAdmin.get(f"{sUrl}/records/TRN"))["Rows"][0]["DuplicateOf"] == ""


def test_rights(vAdmin, vWorld, fnMember, fnLink):  # noqa: F811
    sUrl, (vA, vB) = vWorld["sUrl"], vWorld["aSit"]
    _, vEdit = fnMember("edit", vWorld["iOne"])
    _, vMan = fnMember("mana", vWorld["iOne"], pAccess="MANAGE")
    _, vView = fnMember("view", vWorld["iOne"], pAccess="VIEW")
    _, vLain = fnMember("lain", vWorld["iTwo"], pAccess="MANAGE")
    vMine = add_issue(vEdit, vWorld["iOne"], Title="Punya Edit")
    data(vEdit.delete(f"{sUrl}/records/ISS/{vMine['RowId']}"))
    data(vAdmin.delete(f"{sUrl}/records/SIT/{vA['RowId']}"))
    aAll = keys(vMan, vWorld)
    assert len(aAll) == 2 and [v["Id"] for v in data(vEdit.get(f"{sUrl}/trash"))] == [vMine["Id"]]
    assert vEdit.post(f"{sUrl}/trash/purge", json={"keys": aAll}).status_code == 403
    assert data(act(vEdit, vWorld, "restore", aAll))["Done"] == 1  # hanya miliknya, yang lain dianggap tidak ada
    assert [v["Id"] for v in data(vMan.get(f"{sUrl}/trash"))] == [vA["Id"]]
    for c, n in ((vView, 403), (vLain, 404)):
        assert c.get(f"{sUrl}/trash").status_code == n and act(c, vWorld, "restore", aAll).status_code == n and act(c, vWorld, "purge", aAll).status_code == n
    # Kunci milik project lain dipasang di project sendiri
    assert data(vLain.post(f"/api/projects/{vWorld['iTwo']}/trash/purge", json={"keys": aAll}))["Done"] == 0 and len(keys(vMan, vWorld)) == 1
    for aBad in ([], ["X1"], ["S1; drop"], ["S"], ["S" + "9" * 30], ["S1"] * 201):
        assert act(vMan, vWorld, "purge", aBad).status_code == 422, aBad[:2]
    assert vMan.get("/api/trash").status_code == 403
    _, vGuest, sGuest = fnLink(vWorld["iOne"], ["ISS"])
    assert vGuest.get(f"{sGuest}/trash").status_code in (401, 403, 404)


def test_admin_sees_everything(vAdmin, vWorld):
    data(vAdmin.delete(f"{vWorld['sUrl']}/records/SIT/{vWorld['aSit'][0]['RowId']}"))
    data(vAdmin.post(f"/api/projects/{vWorld['iTwo']}/delete", json={"code": "TWO"}))
    a = data(vAdmin.get("/api/trash"))
    assert [(v["Project"], v["Type"], v["Rows"]) for v in a] == [("ONE", "SIT", 0), ("TWO", "Project", 1)] and a[1]["Key"] == f"P{vWorld['iTwo']}"


def test_expired_and_old_data(vDb, vAdmin, vCloud, vWorld, fnClient):  # noqa: F811
    (vA, vB), (vC, vD) = vWorld["aSit"], vWorld["aIss"]
    vScen, vIss = vDb[f"{sT}TXNSCENARIOS"], vDb[f"{sT}TXNISSUES"]
    for v, s in ((vA, "SIT"), (vB, "SIT"), (vC, "ISS")):
        data(vAdmin.delete(f"{vWorld['sUrl']}/records/{s}/{v['RowId']}"))
    vScen.update_one({"ISCENID": vA["RowId"]}, {"$set": {"DDELETED": now_utc() - timedelta(days=30, minutes=1)}})
    vScen.update_one({"ISCENID": vB["RowId"]}, {"$set": {"DDELETED": now_utc() - timedelta(days=29, hours=1)}})
    vIss.update_one({"IISSUEID": vC["RowId"]}, {"$unset": {"DDELETED": "", "VDELETER": "", "IDELETER": ""}, "$set": {"DUPDATED": now_utc() - timedelta(days=200)}})  # dihapus sebelum ada Trash
    # Tempat gambar mati: tidak ada yang hilang setengah, dan dilanjutkan besoknya
    vCloud.bDown = True
    assert fnClient().get("/api/cron/trash").status_code == 200 and vScen.find_one({"ISCENID": vA["RowId"]})["BACTIVE"] == "P"
    vCloud.bDown = False
    fnClient().get("/api/cron/trash")
    assert not vScen.find_one({"ISCENID": vA["RowId"]}) and vCloud.vItems == {}
    assert {(v["Id"], v["DaysLeft"]) for v in data(vAdmin.get(f"{vWorld['sUrl']}/trash"))} == {(vB["Id"], 1), (vC["Id"], 30)}


def test_shared_pictures_are_kept(vDb, vAdmin, vCloud, vWorld):  # noqa: F811
    """Salinan project di database lain memakai gambar yang sama."""
    vFile = vDb[f"{sT}TXNFILES"].find_one({"IFILEID": vWorld["aFiles"][0]})
    get_client()["DBMYDFM"][f"{sT}TXNFILES"].insert_one({"IFILEID": 1, "IPROJID": 9, "VCLOUDID": vFile["VCLOUDID"]})
    data(vAdmin.delete(f"{vWorld['sUrl']}/records/SIT/{vWorld['aSit'][0]['RowId']}"))
    data(act(vAdmin, vWorld, "purge", keys(vAdmin, vWorld)))
    assert list(vCloud.vItems) == [vFile["VCLOUDID"]]


def test_picture_backup_after_log_deleted(vAdmin, vCloud, vWorld):  # noqa: F811
    """Dulu gagal dengan LOG_MISSING."""
    data(vAdmin.delete(f"{vWorld['sUrl']}/logs/SIT"))
    assert data(vAdmin.post(f"{vWorld['sUrl']}/files-purge", json={"ids": vWorld["aFiles"]}))["Files"] == [] and vCloud.vItems == {}


def test_purge_project_with_trash(vDb, vAdmin, vCloud, vWorld):  # noqa: F811
    data(vAdmin.delete(f"{vWorld['sUrl']}/records/SIT/files/{vWorld['aFiles'][0]}"))
    data(vAdmin.delete(f"{vWorld['sUrl']}/logs/ISS"))
    data(vAdmin.post(f"{vWorld['sUrl']}/delete", json={"code": "ONE"}))
    for _ in range(3):
        if data(vAdmin.post(f"/api/projects/trash/{vWorld['iOne']}/purge", json={"code": "ONE"}))["Done"]:
            break
    assert vCloud.vItems == {} and not vDb[f"{sT}TXNBLOBS"].find_one({}) and dump(vDb, {"IPROJID": vWorld["iOne"]}) == []


def test_links_really_go(vDb, vAdmin, vWorld, fnLink, fnClient):  # noqa: F811
    vOne, _, _ = fnLink(vWorld["iOne"], ["ISS"])
    vTwo, _, _ = fnLink(vWorld["iOne"], ["ISS"], pLabel="Tim B")
    vLinks, vAudit = vDb[f"{sT}MSTLINKS"], vDb[f"{sT}LOGAUDITS"]
    assert vAudit.count_documents({"VACTION": "LINK_JOINED"}) == 2
    data(vAdmin.delete(f"{vWorld['sUrl']}/links/{vOne['LinkId']}"))
    assert vLinks.count_documents({}) == 1 == vAudit.count_documents({"VACTION": "LINK_JOINED"})
    vLinks.insert_one({"ILINKID": 90, "IPROJID": vWorld["iOne"], "BACTIVE": "N", "DEXPIRES": now_utc() + timedelta(days=9)})  # sisa cara lama
    vLinks.update_one({"ILINKID": vTwo["LinkId"]}, {"$set": {"DEXPIRES": now_utc() - timedelta(days=29)}})
    fnClient().get("/api/cron/trash")
    assert [v["ILINKID"] for v in vLinks.find({})] == [vTwo["LinkId"]]
    vLinks.update_one({"ILINKID": vTwo["LinkId"]}, {"$set": {"DEXPIRES": now_utc() - timedelta(days=31)}})
    fnClient().get("/api/cron/trash")
    assert vLinks.count_documents({}) == 0 == vAudit.count_documents({"VACTION": "LINK_JOINED"})


def test_guest_quota_counts_trash(vAdmin, vWorld, fnLink, monkeypatch):  # noqa: F811
    monkeypatch.setattr("services.guest.guest_rules.nMAX_DAY", 2)
    _, vGuest, sUrl = fnLink(vWorld["iOne"], ["ISS"])
    sFiles = f"{sUrl}/records/ISS/{vWorld['aIss'][0]['RowId']}/files?group=PROBLEM"
    for _ in range(2):
        iFile = data(vGuest.post(sFiles, content=pack()))[-1]["FileId"]
        assert vGuest.delete(f"{sUrl}/records/ISS/files/{iFile}").status_code == 200
    assert vGuest.post(sFiles, content=pack()).status_code == 429
