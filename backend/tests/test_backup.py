# =========================
# TES CADANGAN DATABASE: isi sama persis setelah dikembalikan, project lain tidak tersentuh, dan file rusak ditolak
# =========================
import zipfile
from datetime import timedelta

import pytest

from core import settings
from core.database import get_client
from core.timeutil import now_utc
from scripts import backup, restore
from services.auth.invite_service import make_invite
from services.project import backup_status
from tests.test_files import pack
from tests.test_issues import add_issue, add_log
from tests.test_records import data, edit, fnAdd  # noqa: F401


def _all(pDb) -> dict:
    return {s: sorted((repr(sorted(((k, bytes(x) if isinstance(x, bytes) else x) for k, x in v.items()), key=str)) for v in pDb[s].find({}))) for s in pDb.list_collection_names() if s != "MYDFMESH_TXNEDITING"}


@pytest.fixture()
def vFull(vDb, vAdmin, fnProject, fnMember, fnAdd):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    fnMember("sari", iOne, iTwo)
    add_log(vAdmin, iOne)
    add_issue(vAdmin, iOne)
    v = fnAdd(iOne, Title="Awal \u2028 \u00e9 \U0001f600")["Row"]
    data(vAdmin.post(f"/api/projects/{iOne}/records/SIT/{v['RowId']}/files?group=PROBLEM", content=pack()))
    data(vAdmin.post(f"/api/projects/{iOne}/links", json={"label": "Client", "access": "VIEW", "logs": ["SIT"]}))
    fnAdd(iTwo, Title="Dua")
    return iOne, iTwo, v


def test_restore_all_is_identical(vDb, vFull, vAdmin, tmp_path):
    vBefore = _all(vDb)
    vPath, vInfo = backup.write_backup(vDb, tmp_path)
    assert _all(vDb) == vBefore  # mencadangkan tidak mengubah apa pun
    assert [f.name for f in tmp_path.iterdir()] == [vPath.name] and vInfo["Counts"]["MYDFMESH_TXNSCENARIOS"] == 2
    data(vAdmin.post("/api/projects", json={"name": "Baru", "code": "NEW", "keepMonths": 6}))
    vDb["MYDFMESH_TXNSCENARIOS"].delete_many({})
    vSeqs = {v["VSEQNM"]: v["ISEQVAL"] for v in vDb["MYDFMESH_MSTSEQS"].find({})}
    restore.restore_all(vDb, vPath)
    vAfter = _all(vDb)
    assert {s: a for s, a in vAfter.items() if "MSTSEQS" not in s} == {s: a for s, a in vBefore.items() if "MSTSEQS" not in s}
    assert all(v["ISEQVAL"] >= vSeqs.get(v["VSEQNM"], 0) for v in vDb["MYDFMESH_MSTSEQS"].find({}))  # nomor tidak pernah mundur


def test_restore_into_empty_database(vDb, vFull, tmp_path):
    vPath, _ = backup.write_backup(vDb, tmp_path)
    vEmpty = get_client()["DBMYDFM"]
    restore.setup_collections(vEmpty)
    restore.restore_all(vEmpty, vPath)
    assert _all(vEmpty) == _all(vDb)
    get_client().drop_database("DBMYDFM")


def test_restore_one_project(vDb, vFull, vAdmin, fnAdd, tmp_path):  # noqa: F811
    iOne, iTwo, v = vFull
    vPath, _ = backup.write_backup(vDb, tmp_path)
    data(edit(vAdmin, iOne, v, Title="Rusak"))
    fnAdd(iOne, Title="Setelah cadangan")
    fnAdd(iTwo, Title="Dua lagi")
    fnTwo = lambda: [repr(x) for s in vDb.list_collection_names() for x in vDb[s].find({"IPROJID": iTwo})]
    aTwo = fnTwo()
    vUsers = repr(list(vDb["MYDFMESH_MSTUSERS"].find({})))
    restore.restore_project(vDb, vPath, "ONE")
    aRows = data(vAdmin.get(f"/api/projects/{iOne}/records/SIT"))["Rows"]
    assert [x["Title"] for x in aRows] == [v["Title"]] and aRows[0]["Files"] == 1
    assert fnTwo() == aTwo and repr(list(vDb["MYDFMESH_MSTUSERS"].find({}))) == vUsers
    assert fnAdd(iOne, Title="Baru")["Row"]["Id"] == "ONE-SIT-0003"  # 0002 pernah dipakai, tidak dipakai lagi
    # Project yang sudah dihapus bisa kembali, termasuk isi gambarnya
    restore.delete_projects(vDb, [iOne])
    restore.restore_project(vDb, vPath, "ONE")
    iFile = vDb["MYDFMESH_TXNFILES"].find_one({"IPROJID": iOne})["IFILEID"]
    assert vAdmin.get(f"/api/projects/{iOne}/records/SIT/files/{iFile}").status_code == 200
    with pytest.raises(ValueError):
        restore.restore_project(vDb, vPath, "ZZZ")


def test_code_taken_by_another_project(vDb, vFull, vAdmin, fnProject, tmp_path):
    vPath, _ = backup.write_backup(vDb, tmp_path)
    restore.delete_projects(vDb, [vFull[0]])
    fnProject("ONE")
    vBefore = _all(vDb)
    with pytest.raises(ValueError):
        restore.restore_project(vDb, vPath, "ONE")
    assert _all(vDb) == vBefore


def test_bad_file_changes_nothing(vDb, vFull, tmp_path):
    vPath, _ = backup.write_backup(vDb, tmp_path)
    vBefore = _all(vDb)
    vCut = tmp_path / "potong.zip"
    vCut.write_bytes(vPath.read_bytes()[:-200])
    vLess = tmp_path / "kurang.zip"
    with zipfile.ZipFile(vPath) as vFrom, zipfile.ZipFile(vLess, "w") as vTo:
        for sName in vFrom.namelist():
            vTo.writestr(sName, b"" if "TXNSCENARIOS" in sName else vFrom.read(sName))
    for vBad in (vCut, vLess):
        for fnRun in (lambda p: restore.restore_all(vDb, p), lambda p: restore.restore_project(vDb, p, "ONE")):
            with pytest.raises(ValueError):
                fnRun(vBad)
    assert _all(vDb) == vBefore


def test_used_invites_stay_dead(vDb, vFull, tmp_path):
    make_invite(vDb, {"IUSERID": 1})
    vPath, _ = backup.write_backup(vDb, tmp_path)
    with zipfile.ZipFile(vPath) as vZip:
        assert "INVITE_" not in vZip.read("MYDFMESH_MSTCONFIGS.jsonl").decode()


def test_old_backups_are_cleaned(tmp_path):
    from datetime import date
    for n in range(800):
        (tmp_path / f"Rampio-{date(2026, 12, 24) - timedelta(days=n):%Y%m%d}-120000.zip").touch()
    (tmp_path / "Rampio-20261224-090000.zip").touch()  # dua kali sehari: yang terakhir disimpan
    (tmp_path / "foto keluarga.zip").touch()
    backup.clean_old(tmp_path)
    aLeft = sorted(f.name for f in tmp_path.iterdir())
    assert "foto keluarga.zip" in aLeft and "Rampio-20261224-120000.zip" in aLeft and "Rampio-20261224-090000.zip" not in aLeft
    assert len(aLeft) == 1 + 14 + 11 and "Rampio-20260131-120000.zip" in aLeft


def test_status_reminds_admin(vDb, vAdmin, fnMember, fnProject, monkeypatch):
    _, vSari = fnMember("sari", fnProject("ONE"))
    fnState = lambda: data(vAdmin.get("/api/projects/backup/status"))
    assert fnState() == {"On": False, "LastAt": None, "Late": False}  # di laptop tidak diingatkan
    monkeypatch.setattr(settings.get_settings(), "APP_ENV", "production")
    assert backup_status.read_status(vDb)["Late"]
    for nDays, bLate in ((2, False), (4, True)):
        vDb["MYDFMESH_MSTCONFIGS"].update_one({"VCONFCD": "BACKUP"}, {"$set": {"DUPDATED": now_utc() - timedelta(days=nDays)}}, upsert=True)
        assert backup_status.read_status(vDb)["Late"] is bLate
    monkeypatch.undo()
    assert vSari.get("/api/projects/backup/status").status_code == 403


def test_task_script_quotes_paths(tmp_path):
    sText = backup.task_script(tmp_path / "M Asep S" / "it's" / "pythonw.exe")
    assert "it''s" in sText and "-StartWhenAvailable" in sText
