# =========================
# TES BACKUP DI DALAM APLIKASI dan penyimpanan S3, memakai tiruan S3 di memori yang menyimpan versi lama seperti Backblaze
# =========================
import base64
import urllib.parse
from datetime import timedelta
from xml.sax.saxutils import escape

import pytest

from core import cloud, images, s3
from core.settings import get_settings
from core.timeutil import now_utc
from scripts import connect_storage, env_file, move_pictures, rebuild
from services.backup import backup_service, backup_store
from services.project import trash
from tests.conftest import sPASS
from tests.test_files import aPNG, pack
from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, fnAdd  # noqa: F401

sURL = "s3://005kunci:K005/ab+cd@s3.us-east-005.backblazeb2.com/rampio-uji"


class FakeS3:
    """Hapus tanpa versionId hanya menambah penanda, seperti Backblaze. bVersions=False: seperti Cloudflare R2."""

    def __init__(self, pVersions=True):
        self.aItems, self.bVersions, self.nVersion, self.nStatus = [], pVersions, 0, 0

    def live(self):
        vOut = {}
        for sKey, _, aBody in self.aItems:
            vOut[sKey] = aBody
        return {s: a for s, a in vOut.items() if a is not None}

    def http(self, pMethod, pUrl, pHeaders, pBody=None):
        if self.nStatus:
            return self.nStatus, b""
        vUrl = urllib.parse.urlsplit(pUrl)
        vAsk = dict(urllib.parse.parse_qsl(vUrl.query, keep_blank_values=True))
        assert vUrl.netloc == "s3.us-east-005.backblazeb2.com" and vAsk["X-Amz-Credential"].startswith("005kunci/") and "K005" not in pUrl
        sKey = urllib.parse.unquote(vUrl.path).removeprefix("/rampio-uji").lstrip("/")
        if pMethod == "PUT":
            self.nVersion += 1
            self.aItems.append((sKey, f"v{self.nVersion}", pBody))
            return 200, b""
        if pMethod == "DELETE":
            if "versionId" in vAsk:
                self.aItems = [v for v in self.aItems if (v[0], v[1]) != (sKey, vAsk["versionId"])]
            elif self.bVersions:
                self.nVersion += 1
                self.aItems.append((sKey, f"v{self.nVersion}", None))
            else:
                self.aItems = [v for v in self.aItems if v[0] != sKey]
            return 204, b""
        if sKey:
            return (200, self.live()[sKey]) if sKey in self.live() else (404, b"")
        if "versions" in vAsk:
            if not self.bVersions:
                return 501, b""
            aRows = [v for v in self.aItems if v[0].startswith(vAsk["prefix"])]
            sBody = "".join(f"<{s}><Key>{escape(k)}</Key><VersionId>{i}</VersionId></{s}>" for k, i, a in aRows for s in ["DeleteMarker" if a is None else "Version"])
            return 200, f'<ListVersionsResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false</IsTruncated>{sBody}</ListVersionsResult>'.encode()
        aKeys = sorted(s for s in self.live() if s.startswith(vAsk["prefix"]))  # dua per halaman, supaya halaman berikutnya ikut diuji
        iFrom = int(vAsk.get("continuation-token", 0))
        sBody = "".join(f"<Contents><Key>{escape(s)}</Key><Size>{len(self.live()[s])}</Size></Contents>" for s in aKeys[iFrom:iFrom + 2])
        bMore = iFrom + 2 < len(aKeys)
        sNext = f"<NextContinuationToken>{iFrom + 2}</NextContinuationToken>" if bMore else ""
        return 200, f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>{str(bMore).lower()}</IsTruncated>{sBody}{sNext}</ListBucketResult>'.encode()


@pytest.fixture()
def vS3(monkeypatch):
    vFake = FakeS3()
    monkeypatch.setattr(cloud, "http", vFake.http)
    monkeypatch.setattr(get_settings(), "BACKUP_STORE_URL", sURL)
    monkeypatch.setattr(get_settings(), "BACKUP_KEY", base64.b64encode(b"k" * 32).decode())
    monkeypatch.setattr(backup_service, "nWAIT_SECONDS", 0)
    return vFake


@pytest.fixture()
def vWorld(vDb, vAdmin, vS3, fnProject, fnAdd):  # noqa: F811
    """Project ONE: 2 SIT (satu bergambar), 1 issue, 1 fase. Project TWO tidak boleh pernah berubah."""
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    aRows = [fnAdd(iOne, Title="Satu")["Row"], fnAdd(iOne, Title="Dua")["Row"]]
    fnAdd(iTwo, Title="Lain")
    data(vAdmin.post(f"/api/projects/{iOne}/records/SIT/{aRows[0]['RowId']}/files?group=PROBLEM", content=pack()))
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    vIssue = add_issue(vAdmin, iOne)
    return {"iOne": iOne, "iTwo": iTwo, "aRows": aRows, "vIssue": vIssue, "sUrl": f"/api/projects/{iOne}/backups"}


def rows(pDb, pProject):
    return {v.get("VSCENCD") or v["VISSUECD"]: v["VTITLE"] for s in ("SCENARIOS", "ISSUES") for v in pDb[f"MYDFMESH_TXN{s}"].find({"IPROJID": pProject, "BACTIVE": "Y"})}


def dump(pDb, pProject):
    return sorted(repr(v) for s in pDb.list_collection_names() for v in pDb[s].find({"IPROJID": pProject}))


def restore(pClient, pWorld, pName, pMode, **pMore):
    return pClient.post(f"{pWorld['sUrl']}/{pName}/restore", json={"mode": pMode, "code": "one", "password": sPASS, **pMore})


def test_parse_url():
    v = s3.parse(sURL)
    assert (v.sKey, v.sSecret, v.sHost, v.sBucket) == ("005kunci", "K005/ab+cd", "s3.us-east-005.backblazeb2.com", "rampio-uji")
    assert [s3._region(s) for s in (v.sHost, "s3.ap-southeast-1.amazonaws.com", "x.r2.cloudflarestorage.com")] == ["us-east-005", "ap-southeast-1", "auto"]
    assert not any(map(s3.parse, ("", "s3://a@b/c", "s3://a:b@host", "http://a:b@host/c", None)))


@pytest.mark.parametrize("bVersions", [True, False])
def test_delete_leaves_nothing(monkeypatch, bVersions):
    vFake, vStore = FakeS3(bVersions), s3.parse(sURL)
    monkeypatch.setattr(cloud, "http", vFake.http)
    for s in ("a/1", "a/1", "a/10", "b/1", "a/2"):
        s3.put(vStore, s, b"x")
    s3.delete(vStore, "a/1")
    assert set(vFake.live()) == {"a/10", "b/1", "a/2"} and not any(v[0] == "a/1" for v in vFake.aItems)
    s3.delete_all(vStore, "a/")
    assert [v[0] for v in vFake.aItems] == ["b/1"]


def test_off_until_connected(vAdmin, fnProject):
    iOne = fnProject("ONE")
    assert data(vAdmin.get(f"/api/projects/{iOne}/backups")) == {"On": False, "Auto": False, "CanRestore": False, "Items": []}
    assert data(vAdmin.get("/api/backups"))["On"] is False
    assert code(vAdmin.post(f"/api/projects/{iOne}/backups")) == "BACKUP_OFF"
    assert vAdmin.get("/api/cron/daily").status_code == 200


def test_make_list_and_secrecy(vDb, vAdmin, vS3, vWorld, fnMember):
    v = data(vAdmin.post(vWorld["sUrl"]))["Items"][0]
    assert (v["Kind"], v["User"], v["Rows"], v["Logs"]) == ("MANUAL", "Admin Satu", 3, 2) and v["Size"] > 0
    aRaw = b"".join(vS3.live().values())
    assert b"Satu" not in aRaw and b"IPROJID" not in aRaw and aRaw[:2] != b"\x1f\x8b"
    assert all(s.startswith(f"Rampio-backup/Laptop/{vWorld['iOne']}/") for s in vS3.live())
    vAll = data(vAdmin.get("/api/backups"))
    assert vAll["Place"] == "Backblaze B2" and [(x["Code"], x["State"], x["Count"]) for x in vAll["Projects"]] == [("ONE", "OK", 1), ("TWO", "NONE", 0)]
    assert "K005" not in vAdmin.get("/api/backups").text
    # Manage boleh membuat dan melihat, tetapi tidak boleh restore
    _, vBudi = fnMember("budi", vWorld["iOne"], pAccess="MANAGE")
    vList = data(vBudi.post(vWorld["sUrl"]))
    assert not vList["CanRestore"] and vList["Items"][0]["User"] == "Budi" and len(vList["Items"]) == 2
    assert vBudi.get(f"{vWorld['sUrl']}/{v['Name']}/preview").status_code == 403 and restore(vBudi, vWorld, v["Name"], "ALL").status_code == 403
    assert vBudi.get("/api/backups").status_code == 403


def test_wait_between_backups(vAdmin, vWorld, monkeypatch):
    monkeypatch.setattr(backup_service, "nWAIT_SECONDS", 15)
    data(vAdmin.post(vWorld["sUrl"]))
    assert code(vAdmin.post(vWorld["sUrl"])) == "BACKUP_WAIT"


def test_every_project_table_is_decided():
    """Tabel project baru harus diputuskan: ikut backup, atau sengaja tidak."""
    aOut = {"MYDFMESH_MSTLINKS", "MYDFMESH_TXNEDITING", "MYDFMESH_TXNNOTIFS"}
    assert set(trash.aTABLES) == set(backup_service.aTABLES) | aOut


def test_restore_missing_only(vDb, vAdmin, vWorld, fnAdd):  # noqa: F811
    iOne, (vA, vB) = vWorld["iOne"], vWorld["aRows"]
    sName = data(vAdmin.post(vWorld["sUrl"]))["Items"][0]["Name"]
    aTwo = dump(vDb, vWorld["iTwo"])
    vAdmin.put(f"/api/projects/{iOne}/records/SIT/{vB['RowId']}", json={"changes": {"Title": "Dua diubah"}, "base": {"Title": "Dua"}})
    vNew = fnAdd(iOne, Title="Baru")["Row"]
    assert vAdmin.delete(f"/api/projects/{iOne}/records/SIT/{vA['RowId']}").status_code == 200
    assert vAdmin.delete(f"/api/projects/{iOne}/records/ISS/{vWorld['vIssue']['RowId']}").status_code == 200
    assert vAdmin.delete(f"/api/projects/{iOne}/logs/ISS").status_code == 200
    vBefore = rows(vDb, iOne)
    vPlan = data(vAdmin.get(f"{vWorld['sUrl']}/{sName}/preview"))
    assert vPlan["MISSING"]["Rows"] == {"Count": 2, "Names": sorted([vA["Id"], vWorld["vIssue"]["Id"]])} and vPlan["MISSING"]["Logs"]["Names"] == ["List Issue"]
    assert vPlan["ALL"]["Gone"]["Names"] == [vNew["Id"]] and vPlan["ALL"]["Rows"]["Count"] == 2 and vPlan["MISSING"]["Pictures"] == 0
    assert data(restore(vAdmin, vWorld, sName, "MISSING"))["Rows"] == 2
    vAfter = rows(vDb, iOne)
    assert vAfter == {**vBefore, vA["Id"]: "Satu", vWorld["vIssue"]["Id"]: vWorld["vIssue"]["Title"]}
    assert data(vAdmin.get(f"/api/projects/{iOne}/records/SIT"))["Rows"][0]["Files"] == 1
    assert dump(vDb, vWorld["iTwo"]) == aTwo
    # Kedua kalinya tidak ada yang berubah, dan keadaan sebelum restore tersimpan
    assert data(vAdmin.get(f"{vWorld['sUrl']}/{sName}/preview"))["MISSING"]["Rows"]["Count"] == 0
    assert {v["Kind"] for v in data(vAdmin.get(vWorld["sUrl"]))["Items"]} == {"BEFORE", "MANUAL"}
    assert fnAdd(iOne, Title="Lagi")["Row"]["Id"] == "ONE-SIT-0004"


def test_restore_all_and_undo(vDb, vAdmin, vWorld, fnAdd):  # noqa: F811
    iOne, (vA, vB) = vWorld["iOne"], vWorld["aRows"]
    sName = data(vAdmin.post(vWorld["sUrl"]))["Items"][0]["Name"]
    vWas, aTwo = rows(vDb, iOne), dump(vDb, vWorld["iTwo"])
    vDb["MYDFMESH_TXNSCENARIOS"].update_one({"ISCENID": vB["RowId"]}, {"$set": {"VTITLE": "Dua diubah"}})
    vNew = fnAdd(iOne, Title="Baru", Application="App baru")["Row"]
    add_log(vAdmin, iOne, "TRN", "UAT_EXT", "Training")
    vAdmin.delete(f"/api/projects/{iOne}/records/SIT/{vA['RowId']}")
    vLater = rows(vDb, iOne)
    vPlan = data(vAdmin.get(f"{vWorld['sUrl']}/{sName}/preview"))["ALL"]
    assert (vPlan["Rows"]["Names"], vPlan["Changed"]["Names"], vPlan["Gone"]["Names"], vPlan["Other"]) == ([vA["Id"]], [vB["Id"]], [vNew["Id"]], True)
    assert data(restore(vAdmin, vWorld, sName, "ALL"))["Rows"] == 3
    assert rows(vDb, iOne) == vWas and dump(vDb, vWorld["iTwo"]) == aTwo
    assert {v["Code"] for v in data(vAdmin.get(f"/api/projects/{iOne}/logs"))} == {"SIT", "ISS"}
    assert "App baru" not in str(data(vAdmin.get(f"/api/projects/{iOne}/master")))
    vCheck = data(vAdmin.get(f"{vWorld['sUrl']}/{sName}/preview"))["ALL"]
    assert not vCheck["Other"] and not any(vCheck[s]["Count"] for s in ("Rows", "Changed", "Gone"))
    # Dibatalkan lewat backup yang dibuat tepat sebelum restore
    sUndo = next(v["Name"] for v in data(vAdmin.get(vWorld["sUrl"]))["Items"] if v["Kind"] == "BEFORE")
    data(restore(vAdmin, vWorld, sUndo, "ALL"))
    assert rows(vDb, iOne) == vLater and {v["Code"] for v in data(vAdmin.get(f"/api/projects/{iOne}/logs"))} == {"SIT", "ISS", "TRN"}
    assert fnAdd(iOne, Title="Lagi")["Row"]["Id"] == "ONE-SIT-0004"  # 0003 pernah dipakai


def test_reused_log_code_is_blocked(vDb, vAdmin, vWorld):
    iOne = vWorld["iOne"]
    sName = data(vAdmin.post(vWorld["sUrl"]))["Items"][0]["Name"]
    vAdmin.delete(f"/api/projects/{iOne}/records/ISS/{vWorld['vIssue']['RowId']}")
    vAdmin.delete(f"/api/projects/{iOne}/logs/ISS")
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "Issue lain")
    vPlan = data(vAdmin.get(f"{vWorld['sUrl']}/{sName}/preview"))["MISSING"]
    assert vPlan["Blocked"]["Count"] == 1 and vPlan["Rows"]["Count"] == 0 and vPlan["Logs"]["Count"] == 0
    assert data(restore(vAdmin, vWorld, sName, "MISSING"))["Rows"] == 0


def test_restore_is_guarded(vDb, vAdmin, vS3, vWorld, monkeypatch):
    sName = data(vAdmin.post(vWorld["sUrl"]))["Items"][0]["Name"]
    vBefore = rows(vDb, vWorld["iOne"])
    assert code(restore(vAdmin, vWorld, sName, "ALL", code="TWO")) == "PROJECT_CODE_WRONG"
    assert code(restore(vAdmin, vWorld, sName, "ALL", password="salah")) == "PW_WRONG"
    assert code(restore(vAdmin, vWorld, "20260101T000000Z-A-0-1-1-1-aaaaaaaa", "ALL")) == "BACKUP_MISSING"
    for sBad in ("x", "..", "20260101T000000Z-A-0-1-1-1-aaaaaaaa.bak", "%2e%2e%2f1"):
        assert vAdmin.get(f"{vWorld['sUrl']}/{sBad}/preview").status_code in (404, 422)
    # File yang diutak-atik, ditukar ke project lain, atau dibuka dengan kunci lain
    sKey = next(iter(vS3.live()))
    aGood = vS3.live()[sKey]
    vS3.aItems.append((sKey, "vx", aGood[:-1] + bytes([aGood[-1] ^ 1])))
    assert code(restore(vAdmin, vWorld, sName, "ALL")) == "BACKUP_BROKEN"
    vS3.aItems.append((sKey, "vy", aGood))
    vS3.aItems.append((sKey.replace(f"/{vWorld['iOne']}/", f"/{vWorld['iTwo']}/"), "vz", aGood))
    assert code(vAdmin.get(f"/api/projects/{vWorld['iTwo']}/backups/{sName}/preview")) == "BACKUP_BROKEN"
    with monkeypatch.context() as m:
        m.setattr(get_settings(), "BACKUP_KEY", base64.b64encode(b"z" * 32).decode())
        assert code(restore(vAdmin, vWorld, sName, "ALL")) == "BACKUP_BROKEN"
    vDb["MYDFMESH_MSTCONFIGS"].insert_one({"VCONFCD": f"RESTORE_LOCK_{vWorld['iOne']}", "DUPDATED": now_utc()})
    assert code(restore(vAdmin, vWorld, sName, "ALL")) == "RESTORE_BUSY"
    vS3.nStatus = 500
    assert code(vAdmin.get(vWorld["sUrl"])) == "STORE_DOWN"
    vS3.nStatus = 403
    assert code(vAdmin.post(vWorld["sUrl"])) == "STORE_KEY"
    assert rows(vDb, vWorld["iOne"]) == vBefore


def test_nightly_prune_and_failure(vDb, vAdmin, vS3, vWorld):
    assert vAdmin.get("/api/cron/daily").status_code == 200
    vAll = backup_store.list_all("DVMYDFM")
    assert set(vAll) == {0, vWorld["iOne"], vWorld["iTwo"]} and all(len(a) == 1 for a in vAll.values())
    vAdmin.get("/api/cron/daily")
    assert sum(map(len, backup_store.list_all("DVMYDFM").values())) == 3  # hari ini sudah
    # Lebih dari 30 hari dihapus, tetapi tiga terbaru selalu tinggal
    sFolder = f"Rampio-backup/Laptop/{vWorld['iOne']}/"
    aOld = [f"{now_utc() - timedelta(days=n):%Y%m%dT%H%M%SZ}-A-0-1-1-1-aaaaaaa{n % 10}" for n in (40, 41, 42, 43)]
    vS3.aItems += [(f"{sFolder}{s}.bak", s, b"x") for s in aOld]
    vDb["MYDFMESH_MSTPROJECTS"].update_many({}, {"$set": {"DBACKUP": now_utc() - timedelta(days=1)}})
    assert backup_service.run_due(vDb, 10) == 0
    aLeft = [v["Name"] for v in backup_store.list_project("DVMYDFM", vWorld["iOne"])]
    assert len(aLeft) == 3 and aLeft[2] == aOld[0]
    # Gagal: dicatat, Admin dikabari sekali sehari, dan berhasil lagi menghapus catatannya
    vDb["MYDFMESH_MSTPROJECTS"].update_many({}, {"$set": {"DBACKUP": now_utc() - timedelta(days=4)}})
    vS3.nStatus = 500
    assert backup_service.run_due(vDb, 10) == 3 and backup_service.run_due(vDb, 10) == 3
    assert vDb["MYDFMESH_TXNNOTIFS"].count_documents({"VTYPE": "BACKUP"}) == 1
    assert backup_service.status(vDb)["Late"]
    vS3.nStatus = 0
    assert {v["State"] for v in data(vAdmin.get("/api/backups"))["Projects"]} == {"FAILED"}
    assert backup_service.run_due(vDb, 10) == 0 and not backup_service.status(vDb)["Late"]
    assert {v["State"] for v in data(vAdmin.get("/api/backups"))["Projects"]} == {"OK"}


def test_purge_project_drops_its_backups(vDb, vAdmin, vS3, vWorld):
    for s in ("iOne", "iTwo"):
        data(vAdmin.post(f"/api/projects/{vWorld[s]}/backups"))
    data(vAdmin.post(f"/api/projects/{vWorld['iOne']}/delete", json={"code": "ONE"}))
    vS3.nStatus = 500  # tempatnya sedang mati: project belum hilang, dan bisa diulang
    assert code(vAdmin.post(f"/api/projects/trash/{vWorld['iOne']}/purge", json={"code": "ONE"})) == "STORE_DOWN"
    assert vDb["MYDFMESH_MSTPROJECTS"].find_one({"IPROJID": vWorld["iOne"]})
    vS3.nStatus = 0
    assert data(vAdmin.post(f"/api/projects/trash/{vWorld['iOne']}/purge", json={"code": "ONE"}))["Done"]
    assert {s.split("/")[2] for s, _, _ in vS3.aItems} == {str(vWorld["iTwo"])}


def test_rebuild_lost_database(vDb, vAdmin, vWorld, fnLogin, fnAdd):  # noqa: F811
    vAdmin.get("/api/cron/daily")
    fnAdd(vWorld["iOne"], Title="Tiga")
    data(vAdmin.post(vWorld["sUrl"]))
    vWas, vItems = rows(vDb, vWorld["iOne"]), {i: a[0] for i, a in backup_store.list_all("DVMYDFM").items()}
    vItems[vWorld["iOne"]] = max(backup_store.list_project("DVMYDFM", vWorld["iOne"]), key=lambda v: v["Rows"])
    with pytest.raises(ValueError):
        rebuild.rebuild(vDb, vItems)
    for s in vDb.list_collection_names():
        vDb.drop_collection(s)
    assert rebuild.rebuild(vDb, vItems)[1] == ["ONE", "TWO"]
    assert rows(vDb, vWorld["iOne"]) == vWas
    assert data(fnLogin("admin1").get(f"/api/projects/{vWorld['iOne']}/records/SIT"))["Rows"][0]["Title"] == "Satu"
    assert fnAdd(vWorld["iOne"], Title="Empat")["Row"]["Id"] == "ONE-SIT-0004"


def test_pictures_in_s3_and_move(vDb, vAdmin, vS3, vWorld, monkeypatch):
    """Gambar di database dipindah ke S3, dibuka, lalu dihapus sampai tidak tersisa."""
    monkeypatch.setattr(get_settings(), "IMAGE_STORE_URL", sURL)
    iOne, sLog = vWorld["iOne"], f"/api/projects/{vWorld['iOne']}/records/SIT"
    iOld = vDb["MYDFMESH_TXNFILES"].find_one({})["IFILEID"]
    assert images.mode() == "S3" and move_pictures.move_to_cloud(vDb) == (1, 0)
    iNew = data(vAdmin.post(f"{sLog}/{vWorld['aRows'][1]['RowId']}/files?group=FIX", content=pack()))[0]["FileId"]
    assert all(s.startswith("Rampio/Laptop/ONE - Project ONE/SIT/ONE-SIT-000") and s.endswith(".png") for s in vS3.live()) and len(vS3.live()) == 2
    assert all(vAdmin.get(f"{sLog}/files/{i}").content == aPNG for i in (iOld, iNew))
    vDb["MYDFMESH_TXNBLOBS"].delete_one({"IFILEID": iNew})  # gambar kecil hilang setelah dibangun ulang: aslinya yang tampil
    assert vAdmin.get(f"{sLog}/files/{iNew}?thumb=1").content == aPNG
    assert data(vAdmin.get("/api/usage"))["Cloudinary"]["State"] == "S3"
    assert move_pictures.move_all([vDb]) == (0, 2, 0)
    assert vAdmin.delete(f"{sLog}/files/{iNew}").status_code == 200 and len(vS3.aItems) == 1
    data(vAdmin.post(f"/api/projects/{iOne}/delete", json={"code": "ONE"}))
    for _ in range(3):
        if data(vAdmin.post(f"/api/projects/trash/{iOne}/purge", json={"code": "ONE"}))["Done"]:
            break
    assert not vS3.aItems


def test_connect_script(monkeypatch, tmp_path, vS3, capsys):
    vEnv, vVercel = tmp_path / ".env", tmp_path / ".env.vercel"
    vEnv.write_text("MONGODB_URI=x\nBACKUP_STORE_URL=\n")
    vVercel.write_text("APP_ENV=production\n")
    monkeypatch.setattr(env_file, "vENV", vEnv)
    monkeypatch.setattr(env_file, "vVERCEL", vVercel)
    monkeypatch.setattr(get_settings(), "BACKUP_KEY", "")
    aSay = iter(["1", "https://s3.us-east-005.backblazeb2.com/", " rampio-uji ", "005kunci"])
    monkeypatch.setattr("builtins.input", lambda *_: next(aSay))
    monkeypatch.setattr(connect_storage, "getpass", lambda *_: "\x16K005/ab+cd")
    assert connect_storage.main() == 0 and not vS3.aItems
    for v in (vEnv, vVercel):
        aLines = v.read_text().splitlines()
        assert f"BACKUP_STORE_URL={sURL}" in aLines and sum(s.startswith("BACKUP_KEY=") for s in aLines) == 1
    assert "K005" not in capsys.readouterr().out
    vS3.nStatus, sBefore = 403, vEnv.read_text()
    aSay = iter(["1", "s3.us-east-005.backblazeb2.com", "rampio-uji", "005kunci"])
    monkeypatch.setattr("builtins.input", lambda *_: next(aSay))
    assert connect_storage.main() == 1 and vEnv.read_text() == sBefore
