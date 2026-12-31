# =========================
# TES PERSIAPAN ONLINE: salinan database, dan pemeriksaan alamat API
# =========================
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from app import app
from core.database import get_client
from core.settings import get_settings
from scripts import go_online, reset_data, set_address
from scripts.backup import read_rows
from scripts.init_db import setup_collections
from tests.test_files import pack
from tests.test_issues import add_issue, add_log
from tests.test_records import data, fnAdd  # noqa: F401


def test_copy(vDb, vAdmin, fnProject, fnMember, fnRegister, fnAdd, monkeypatch):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    fnMember("sari", iOne, iTwo)
    fnRegister("budi")  # belum disetujui: tidak ikut
    add_log(vAdmin, iTwo)
    for _ in range(2):
        add_issue(vAdmin, iTwo)
    fnAdd(iOne)
    v = fnAdd(iTwo, Title="Punya gambar", Tab="Utama")["Row"]
    data(vAdmin.post(f"/api/projects/{iTwo}/records/SIT/{v['RowId']}/files?group=PROBLEM", content=pack()))
    data(vAdmin.post(f"/api/projects/{iTwo}/links", json={"label": "Client", "access": "VIEW", "logs": ["SIT"]}))
    vBefore = {s: vDb[s].count_documents({}) for s in vDb.list_collection_names()}
    vOnline = get_client()["DBMYDFM"]
    setup_collections(vOnline)
    # TWO dulu, ONE menyusul setelah online dipakai. Nomornya berbeda dari laptop, tetapi ID data tetap sama.
    vDone = go_online.copy_data(vDb, vOnline, ["TWO"])
    assert (vDone["MSTUSERS"], vDone["MSTPROJECTS"], vDone["TXNSCENARIOS"], vDone["TXNISSUES"], vDone["TXNFILES"]) == (2, 1, 1, 2, 1)
    assert not vOnline["MYDFMESH_MSTLINKS"].find_one({})
    go_online.copy_data(vDb, vOnline, ["ONE"])
    with pytest.raises(ValueError):
        go_online.copy_data(vDb, vOnline, ["ONE"])
    assert vBefore == {s: vDb[s].count_documents({}) for s in vDb.list_collection_names()}
    # Website dijalankan dengan database online: semuanya terbaca, dan nomor berikutnya melanjutkan
    monkeypatch.setattr(get_settings(), "MONGODB_DB", "DBMYDFM")
    from tests.conftest import sPASS
    vSari = TestClient(app, headers={"X-DFM-Client": "web"})
    data(vSari.post("/api/auth/login", json={"identity": "sari", "password": sPASS}))
    vIds = {v["Code"]: v["ProjectId"] for v in data(vSari.get("/api/projects"))}
    sTwo = f"/api/projects/{vIds['TWO']}"
    assert set(vIds) == {"ONE", "TWO"} and vIds["TWO"] != iTwo
    vRow = data(vSari.get(f"{sTwo}/records/SIT"))["Rows"][0]
    iFile = data(vSari.get(f"{sTwo}/records/SIT/{vRow['RowId']}/files"))[0]["FileId"]
    assert vRow["Id"] == "TWO-SIT-0001" and vSari.get(f"{sTwo}/records/SIT/files/{iFile}").status_code == 200
    assert data(vSari.get(f"{sTwo}/master"))["Used"][0]["Count"]
    assert add_issue(vSari, vIds["TWO"])["Id"] == "TWO-ISS-0003"
    aNodes = {v["INODEID"]: v for v in vOnline["MYDFMESH_MSTNODES"].find()}
    assert all(not v["IPARENTID"] or aNodes[v["IPARENTID"]]["IPROJID"] == v["IPROJID"] for v in aNodes.values())
    assert any(e["User"] == "Admin Satu" for e in data(vSari.get(f"{sTwo}/edits"))["Rows"])


def test_env_file(vDb, monkeypatch, tmp_path):
    vFile = tmp_path / ".env.vercel"
    monkeypatch.setattr(go_online, "vFILE", vFile)
    assert go_online.write_env()
    sText = vFile.read_text()
    assert "APP_ENV=production\n" in sText and "MONGODB_DB=DBMYDFM\n" in sText and "x" * 40 not in sText
    assert not go_online.write_env() and vFile.read_text() == sText


def test_address(vDb, fnClient, monkeypatch, tmp_path):
    assert [set_address.clean(s) for s in (" Rampio-API.vercel.app/ ", "https://a.vercel.app/api/health", "http://a.b.id", "x")] == [
        "https://rampio-api.vercel.app", "https://a.vercel.app", "https://a.b.id", ""]
    vHealth = fnClient().get("/api/health").json()

    class Reply:
        def __init__(self, p): self.p = p
        def read(self): return json.dumps(self.p).encode()
        def __enter__(self): return self
        def __exit__(self, *_): return False
    vData = dict(vHealth["Data"])
    for vChange, sWant in (({}, "production"), ({"Env": "production"}, ""), ({"App": "LAIN"}, "bukan API")):
        monkeypatch.setattr(set_address.urllib.request, "urlopen", lambda *_, **__: Reply({"Data": {**vData, **vChange}}))
        sError = set_address.check_api("https://a.vercel.app")
        assert sWant in sError if sWant else sError == ""
    vJson, vEnv = tmp_path / "vercel.json", tmp_path / ".env.vercel"
    vJson.write_text(set_address.vVERCEL.read_text())
    vEnv.write_text("A=1\nFRONTEND_ORIGIN=https://x\nB=2\n")
    monkeypatch.setattr(set_address, "vVERCEL", vJson)
    monkeypatch.setattr(set_address, "vENV", vEnv)
    set_address.save("https://a.vercel.app", "https://b.vercel.app")
    assert json.loads(vJson.read_text())["rewrites"][0]["destination"] == "https://a.vercel.app/api/:path*"
    assert vEnv.read_text() == "A=1\nFRONTEND_ORIGIN=https://b.vercel.app\nB=2\n"


def codes_in(pPath) -> list[str]:
    with zipfile.ZipFile(pPath) as vZip:
        return [v["VPROJCD"] for v in read_rows(vZip, "MYDFMESH_MSTPROJECTS")]


def test_rename_is_recognised(vDb, vAdmin, fnProject, fnMember):
    """Username yang sudah diganti di online tetap dikenali sebagai orang yang sama."""
    fnMember("sari", fnProject("ONE"))
    vTo = get_client()[go_online.sONLINE]
    setup_collections(vTo)
    vFirst = go_online.copy_users(vDb, vTo)
    vTo["MYDFMESH_MSTUSERS"].update_one({"VUSERNAME": "sari"}, {"$set": {"VUSERNAME": "sari.w", "AOLDNAMES": ["sari"]}})
    assert go_online.copy_users(vDb, vTo) == vFirst and vTo["MYDFMESH_MSTUSERS"].count_documents({}) == 2


def test_reset(vDb, vAdmin, fnProject, fnAdd, monkeypatch, tmp_path, capsys):  # noqa: F811
    for sCode in ("ONE", "TWO"):
        i = fnProject(sCode)
        vRow = fnAdd(i)["Row"]
        for _ in range(2):
            data(vAdmin.post(f"/api/projects/{i}/records/SIT/{vRow['RowId']}/files?group=PROBLEM", content=pack()))
    for v in list(vDb["MYDFMESH_TXNFILES"].find()):
        vDb["MYDFMESH_TXNFILES"].update_one({"IFILEID": v["IFILEID"]}, {"$set": {"VCLOUDID": f"ref{v['IFILEID']}"}})
    vOnline = get_client()["DBMYDFM"]
    setup_collections(vOnline)
    go_online.copy_data(vDb, vOnline, ["ONE", "TWO"])
    vDb["MYDFMESH_TXNBLOBS"].delete_one({"IFILEID": 1})
    vDb["MYDFMESH_TXNFILES"].delete_one({"IFILEID": 1})  # gambar 1 kini hanya ada di online
    aCloud = []
    monkeypatch.setattr(reset_data.images, "delete", aCloud.append)
    monkeypatch.setattr(reset_data.images, "is_on", lambda: True)
    monkeypatch.setattr(reset_data, "pick_database", lambda: None)
    monkeypatch.setattr(get_settings(), "BACKUP_DIR", str(tmp_path))
    sDb, vSafe = go_online.sONLINE, tmp_path / "Sebelum reset"

    def run(*pReply) -> int:
        aReply = list(pReply)
        monkeypatch.setattr("builtins.input", lambda _: aReply.pop(0))
        nCode = reset_data.main()
        assert not aReply
        return nCode

    def codes(pDb):
        return sorted(v["VPROJCD"] for v in pDb["MYDFMESH_MSTPROJECTS"].find())
    # Nama database salah ketik, huruf kecil, atau kosong: berhenti sebelum apa pun dibaca
    assert all(run(s, x) == 1 for s in ("1", "3") for x in ("dbmydfm", "DVMYDFM", "DBMYDFM ", "", "ONLINE", "ya")) and not vSafe.exists()
    assert run("9") == 1 == run("1", sDb, "one, xxx") == run("1", sDb, "one", "n", "ya") == run("2", "hapus semua") and codes(vOnline) == ["ONE", "TWO"] and not aCloud
    # Cadangan gagal ditulis, kosong, atau folder belum dipilih: tidak ada yang dihapus
    with monkeypatch.context() as m:
        def broken(*a):
            raise OSError("disk penuh")
        vEmpty = tmp_path / "kosong.zip"
        vEmpty.write_bytes(b"")
        for fnFake in (broken, lambda *a: (vEmpty, {}), lambda *a: (tmp_path / "tidak-ada.zip", {})):
            m.setattr(reset_data, "write_backup", fnFake)
            assert run("1", sDb, "one", "n") == 1 == run("3", sDb, "semua project") and "Cadangan GAGAL" in capsys.readouterr().out
        m.setattr(get_settings(), "BACKUP_DIR", "")
        m.setattr(reset_data, "ask_folder", lambda: None)
        assert run("1", sDb, "one", "n") == 1
    assert codes(vOnline) == ["ONE", "TWO"] == codes(vDb) and not aCloud
    capsys.readouterr()
    assert run("1", sDb, "one", "n", "online") == 0 and codes(vOnline) == ["TWO"] and aCloud == ["ref1"]  # gambar bersama dipertahankan
    assert codes(vDb) == ["ONE", "TWO"] and vOnline["MYDFMESH_TXNSCENARIOS"].count_documents({}) == 1 == vOnline["MYDFMESH_MSTLOGS"].count_documents({})
    sOut, (vFile, *_) = capsys.readouterr().out, sorted(vSafe.glob("*.zip"), reverse=True)
    assert "Project : 1" in sOut and "Gambar  : 1 di Cloudinary" in sOut and str(vFile) in sOut and "TIDAK ada di file cadangan" in sOut and "ONE" in codes_in(vFile)
    # Laptop: tanpa cadangan dan tanpa mengetik nama database, seperti sebelumnya
    nFiles = len(list(vSafe.glob("*.zip")))
    assert run("2", "one", "laptop") == 0 and codes(vDb) == ["TWO"] and len(list(vSafe.glob("*.zip"))) == nFiles
    # Semua project di keduanya, gambarnya ikut habis, dan akun tetap bisa masuk
    assert run("3", sDb, "semua project", "keduanya") == 0 and sorted(set(aCloud)) == ["ref1", "ref2", "ref3", "ref4"]
    for d in (vDb, vOnline):
        assert codes(d) == [] and d["MYDFMESH_MSTUSERS"].count_documents({}) == 1
        for s in ("TXNSCENARIOS", "TXNFILES", "TXNBLOBS", "MSTLOGS", "MSTNODES", "MSTVALUES", "LOGEDITS"):
            assert not d[f"MYDFMESH_{s}"].find_one({})
    assert data(vAdmin.get("/api/projects")) == [] and fnProject("ONE")
    fnUsers = lambda: vOnline["MYDFMESH_MSTUSERS"].count_documents({})
    assert run("1", sDb, "hapus semua", "online", "hapus semua") == 1 == run("1", sDb, "hapus semua", "online", "") and fnUsers() == 1
    assert run("1", sDb, "hapus semua", "online", "HAPUS SEMUA") == 0 and vOnline.list_collection_names() == [] and codes(vDb) == ["ONE"]
