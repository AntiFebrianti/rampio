# =========================
# TES CLOUDINARY memakai tiruan di memori yang memeriksa tanda tangan seperti aslinya, dan daftar cadangan ZIP
# =========================
import hashlib
import json
import re
import urllib.parse

import pytest

from core import cloud
from core.settings import get_settings
from scripts import connect_cloud
from tests.test_files import aJPG, aPNG, pack
from tests.test_records import code, data, fnAdd  # noqa: F401

sURL = "cloudinary://123456789012345:Rahasia-x_1@awan"


class FakeCloud:
    def __init__(self):
        self.vItems, self.bDown = {}, False

    def http(self, pMethod, pUrl, pHeaders, pBody=None):
        if self.bDown:
            return 0, b""
        if pMethod == "DELETE":  # folder project yang sudah kosong
            assert "/folders/Rampio/Laptop/" in pUrl and not self.vItems
            return 200, b"{}"
        if pMethod == "GET":
            m = re.match(r"https://res\.cloudinary\.com/awan/image/authenticated(/s--(.{8})--)?/v1/(.+)$", pUrl)
            sRef = urllib.parse.unquote(m[3])
            if m[0] != cloud.signed_url(sRef):
                return 401, b""
            return (200, self.vItems[sRef]["file"]) if sRef in self.vItems else (404, b"")
        sMark = pHeaders["Content-Type"].split("boundary=")[1].encode()
        vForm = {}
        for aPart in pBody.split(b"--" + sMark)[1:-1]:
            aHead, aValue = aPart.split(b"\r\n\r\n", 1)
            vForm[re.search(rb'name="(\w+)"', aHead)[1].decode()] = aValue[:-2]
        aFile = vForm.pop("file", None)
        vText = {s: v.decode() for s, v in vForm.items()}
        sSign = vText.pop("signature")
        assert vText.pop("api_key") == "123456789012345" and vText["type"] == "authenticated"
        if sSign != hashlib.sha1(("&".join(f"{s}={vText[s]}" for s in sorted(vText)) + "Rahasia-x_1").encode()).hexdigest():
            return 401, b"{}"
        if pUrl.endswith("/destroy"):
            self.vItems = {s: v for s, v in self.vItems.items() if s.rsplit(".", 1)[0] != vText["public_id"]}
            return 200, b'{"result":"ok"}'
        sType = {b"\x89PNG": "png", b"\xff\xd8\xff\xe0": "jpg"}.get(aFile[:4], "webp")
        self.vItems[f"{vText['public_id']}.{sType}"] = {**vText, "file": aFile}
        return 200, json.dumps({"public_id": vText["public_id"], "format": sType}).encode()

    def names(self):
        return sorted(f"{v['asset_folder']}/{v['display_name']}" for v in self.vItems.values())


@pytest.fixture()
def vCloud(monkeypatch):
    vFake = FakeCloud()
    monkeypatch.setattr(cloud, "http", vFake.http)
    monkeypatch.setattr(get_settings(), "CLOUDINARY_URL", sURL)
    return vFake


def test_known_signatures(monkeypatch):
    """Angka pembanding dibuat dengan SDK resmi Cloudinary."""
    monkeypatch.setattr(get_settings(), "CLOUDINARY_URL", sURL)
    assert cloud.sign({"public_id": "ABC-SIT-0001_Evidence_1", "timestamp": 1766500000, "type": "authenticated",
                       "asset_folder": "Rampio/Project ABC/SIT"}, "Rahasia-x_1") == "fe11a029354abc267bc3753ed7379d7f703189c0"
    assert cloud.signed_url("ABC-SIT-0001_Evidence_1.webp") == "https://res.cloudinary.com/awan/image/authenticated/s--Oas-PabX--/v1/ABC-SIT-0001_Evidence_1.webp"


def test_store_open_delete(vDb, vAdmin, vCloud, fnProject, fnAdd):  # noqa: F811
    iOne = fnProject("ABC")
    data(vAdmin.put(f"/api/projects/{iOne}", json={"name": "Project / A&B", "keepMonths": 6}))
    vRow = fnAdd(iOne)["Row"]
    sLog = f"/api/projects/{iOne}/records/SIT"
    sUrl = f"{sLog}/{vRow['RowId']}/files?group=PROBLEM"
    iFile = data(vAdmin.post(sUrl, content=pack()))[0]["FileId"]
    assert vCloud.names() == [f"Rampio/Laptop/ABC - Project A B/SIT/ABC-SIT-0001 Evidence {iFile}"]
    assert vAdmin.get(f"{sLog}/files/{iFile}").content == aPNG and vAdmin.get(f"{sLog}/files/{iFile}?thumb=1").content == aJPG
    assert "BDATA" not in vDb["MYDFMESH_TXNBLOBS"].find_one({"IFILEID": iFile})
    vUse = data(vAdmin.get(f"/api/projects/{iOne}/files-usage"))
    assert vUse["Cloud"] and vUse["Total"] == len(aJPG)
    # Penyimpanan mati: pesannya jelas, dan tidak ada data setengah jadi
    vCloud.bDown = True
    assert code(vAdmin.post(sUrl, content=pack())) == "CLOUD_DOWN" == code(vAdmin.get(f"{sLog}/files/{iFile}"))
    vCloud.bDown = False
    assert len(data(vAdmin.get(f"{sLog}/{vRow['RowId']}/files"))) == 1
    data(vAdmin.delete(f"{sLog}/files/{iFile}"))
    assert len(vCloud.vItems) == 1  # di Trash gambarnya masih ada
    vItem = data(vAdmin.get(f"/api/projects/{iOne}/trash"))[0]
    assert data(vAdmin.post(f"/api/projects/{iOne}/trash/purge", json={"keys": [vItem["Key"]]}))["Left"] == []
    assert vCloud.vItems == {}


def test_wrong_key(vAdmin, vCloud, fnProject, fnAdd, monkeypatch):  # noqa: F811
    iOne = fnProject("ONE")
    vRow = fnAdd(iOne)["Row"]
    monkeypatch.setattr(get_settings(), "CLOUDINARY_URL", sURL.replace("Rahasia", "Salah"))
    assert code(vAdmin.post(f"/api/projects/{iOne}/records/SIT/{vRow['RowId']}/files?group=FIX", content=pack())) == "CLOUD_KEY"


def test_connect_script(vDb, vAdmin, vCloud, fnProject, fnAdd, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(get_settings(), "CLOUDINARY_URL", "")  # belum tersambung: gambar masuk database
    iOne = fnProject("ONE")
    vRow = fnAdd(iOne)["Row"]
    sLog = f"/api/projects/{iOne}/records/SIT"
    iFile = data(vAdmin.post(f"{sLog}/{vRow['RowId']}/files?group=PROBLEM", content=pack()))[0]["FileId"]
    vEnv = tmp_path / ".env"
    vEnv.write_text("MONGODB_URI=mongodb://x\nCLOUDINARY_URL=\nAPP_ENV=development\n")
    monkeypatch.setattr(connect_cloud, "vENV", vEnv)
    aReply = ["CLOUDINARY_URL=cloudinary://<your_api_key>:<your_api_secret>@awan"]
    monkeypatch.setattr("builtins.input", lambda _: aReply.pop(0))
    assert connect_cloud.main() == 1 and "CLOUDINARY_URL=\n" in vEnv.read_text()
    aReply += [f"CLOUDINARY_URL={sURL}", "y"]
    assert connect_cloud.main() == 0
    assert vEnv.read_text() == f"MONGODB_URI=mongodb://x\nCLOUDINARY_URL={sURL}\nAPP_ENV=development\n"
    assert vCloud.names() == ["Rampio/Laptop/ONE - Project ONE/SIT/ONE-SIT-0001 Evidence 1"]  # gambar percobaan sudah dihapus lagi
    assert vAdmin.get(f"{sLog}/files/{iFile}").content == aPNG and "BDATA" not in vDb["MYDFMESH_TXNBLOBS"].find_one({"IFILEID": iFile})


def test_backup_list(vAdmin, fnProject, fnAdd, fnMember):  # noqa: F811
    iOne = fnProject("ONE")
    _, vSari = fnMember("sari", iOne)
    vRow = fnAdd(iOne)["Row"]
    sUrl = f"/api/projects/{iOne}/records/SIT/{vRow['RowId']}/files?group="
    data(vAdmin.post(f"{sUrl}PROBLEM", content=pack()))
    data(vAdmin.post(f"{sUrl}FIX", content=pack()))
    sBack = f"/api/projects/{iOne}/files-backup"
    v = data(vAdmin.get(sBack))
    assert [x["Name"] for x in v["Files"]] == ["ONE-SIT-0001 Evidence 1", "ONE-SIT-0001 Fix Evidence 2"] and (v["LastId"], v["LastAt"]) == (0, None)
    v = data(vAdmin.post(sBack, json={"lastId": 2}))
    assert v["LastId"] == 2 and v["LastAt"] and data(vAdmin.post(sBack, json={"lastId": 1}))["LastId"] == 2
    assert vSari.get(sBack).status_code == 403  # Edit tidak bisa mengunduh semua gambar sekaligus


def test_purge(vDb, vAdmin, vCloud, fnProject, fnAdd, fnMember):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    _, vSari = fnMember("sari", iOne)
    for i in (iOne, iTwo):
        sUrl = f"/api/projects/{i}/records/SIT/{fnAdd(i)['Row']['RowId']}/files?group=PROBLEM"
        for _ in range(3):
            data(vAdmin.post(sUrl, content=pack()))
    sPurge = f"/api/projects/{iOne}/files-purge"
    assert vSari.post(sPurge, json={"ids": [1]}).status_code == 403
    # Gambar 4 milik project lain: tidak ikut terhapus walaupun nomornya dikirim
    assert [v["FileId"] for v in data(vAdmin.post(sPurge, json={"ids": [1, 2, 4]}))["Files"]] == [3]
    assert len(vCloud.vItems) == 4 == vDb["MYDFMESH_TXNBLOBS"].count_documents({})
    assert data(vAdmin.get(f"/api/projects/{iOne}/records/SIT"))["Rows"][0]["Files"] == 1
    assert all(v["OldValue"] and not v["NewValue"] for v in data(vAdmin.get(f"/api/projects/{iOne}/edits"))["Rows"][:2])


def test_failed_upload_leaves_nothing(vDb, vAdmin, vCloud, fnProject, fnAdd):  # noqa: F811
    iOne = fnProject("ONE")
    sUrl = f"/api/projects/{iOne}/records/SIT/{fnAdd(iOne)['Row']['RowId']}/files?group=PROBLEM"
    vCloud.bDown = True
    assert vAdmin.post(sUrl, content=pack()).status_code == 503
    assert not vDb["MYDFMESH_TXNBLOBS"].count_documents({}) and not vDb["MYDFMESH_TXNFILES"].count_documents({})
    vCloud.bDown = False
    assert len(data(vAdmin.post(sUrl, content=pack()))) == 1 == vDb["MYDFMESH_TXNBLOBS"].count_documents({})
