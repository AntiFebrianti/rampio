# =========================
# TES GAMBAR BUKTI: unggah, akses antar project & log, batas, hapus, dan hitungan di baris
# =========================
from datetime import datetime, timedelta, timezone

from core.settings import get_settings
from scripts.migrate_logs import migrate
from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, fnAdd  # noqa: F401

aPNG = b"\x89PNG\r\n\x1a\n" + b"x" * 500
aJPG = b"\xff\xd8\xff" + b"y" * 100


def pack(pImage: bytes = aPNG, pThumb: bytes = aJPG) -> bytes:
    return len(pThumb).to_bytes(4, "big") + pThumb + pImage


def test_upload_read_delete(vDb, vAdmin, fnProject, fnAdd, fnMember):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    iUser, vSari = fnMember("sari", iOne)
    _, vBudi = fnMember("budi", iTwo)
    fnAdd(iOne)
    sLog = f"/api/projects/{iOne}/records/SIT"
    vRow = data(vAdmin.get(sLog))["Rows"][0]
    sUrl = f"{sLog}/{vRow['RowId']}/files"
    dPast = (datetime.now(timezone.utc) + timedelta(seconds=-1)).isoformat()
    aList = data(vSari.post(f"{sUrl}?group=PROBLEM&name=layar%20login.png", content=pack()))
    data(vAdmin.post(f"{sUrl}?group=FIX", content=pack()))
    assert [(v["Name"], v["Group"], v["Round"], v["CreatedBy"]) for v in aList] == [("layar login.png", "PROBLEM", 1, "Sari")]
    iFile = aList[0]["FileId"]
    vBig, vSmall = vSari.get(f"{sLog}/files/{iFile}"), vSari.get(f"{sLog}/files/{iFile}?thumb=1")
    assert (vBig.content, vBig.headers["content-type"], vSmall.content) == (aPNG, "image/png", aJPG)
    assert "private" in vBig.headers["cache-control"] and vBig.headers["x-content-type-options"] == "nosniff"
    # Hitungannya sampai ke layar user lain, tanpa dianggap mengubah isi data
    vSync = data(vAdmin.post(f"{sLog}/sync", json={"clientId": "tab-admin-1", "since": dPast}))["Rows"][0]
    assert vSync["Files"] == 2 and vSync["UpdatedAt"] == vRow["UpdatedAt"]
    assert {(e["Field"], e["NewValue"]) for e in data(vAdmin.get(f"/api/projects/{iOne}/edits?item={vRow['Id']}"))["Rows"]} >= {
        ("Evidence", "layar login.png"), ("Fix Evidence", "image")}

    # Project lain, log lain, dan yang belum masuk tidak bisa membukanya
    assert vBudi.get(f"{sLog}/files/{iFile}").status_code == 404
    assert vBudi.get(f"/api/projects/{iTwo}/records/SIT/files/{iFile}").status_code == 404
    add_log(vAdmin, iOne)
    assert vAdmin.get(f"/api/projects/{iOne}/records/ISS/files/{iFile}").status_code == 404
    vSari.cookies.clear()
    assert vSari.get(f"{sLog}/files/{iFile}").status_code == 401


def test_delete_rights_and_view(vDb, vAdmin, fnProject, fnAdd, fnMember):  # noqa: F811
    iOne = fnProject("ONE")
    iUser, vSari = fnMember("sari", iOne)
    vRow = fnAdd(iOne)["Row"]
    sLog = f"/api/projects/{iOne}/records/SIT"
    sUrl = f"{sLog}/{vRow['RowId']}/files?group=PROBLEM"
    iAdmin = data(vAdmin.post(sUrl, content=pack()))[0]["FileId"]
    iSari = data(vSari.post(sUrl, content=pack()))[1]["FileId"]
    assert code(vSari.delete(f"{sLog}/files/{iAdmin}")) == "FILE_DELETE"
    assert [v["FileId"] for v in data(vSari.delete(f"{sLog}/files/{iSari}"))] == [iAdmin]
    assert vDb["MYDFMESH_TXNFILES"].count_documents({}) == 1 == vDb["MYDFMESH_TXNTRASH"].count_documents({})
    vAdmin.put(f"/api/users/{iUser}/access", json={"changes": {iOne: "VIEW"}})
    assert vSari.get(f"{sLog}/files/{iAdmin}").status_code == 200
    assert vSari.post(sUrl, content=pack()).status_code == 403 and vSari.delete(f"{sLog}/files/{iAdmin}").status_code == 403


def test_refused_files_and_limits(vDb, vAdmin, fnProject, monkeypatch):
    iOne = fnProject("ONE")
    add_log(vAdmin, iOne)
    vRow = add_issue(vAdmin, iOne)
    sUrl = f"/api/projects/{iOne}/records/ISS/{vRow['RowId']}/files?group=PROBLEM"
    for aBad in (b"", b"abc", pack(b"<svg onload=alert(1)>"), pack(aPNG, b"<svg/>"), b"\xff\xff\xff\xff" + aPNG):
        assert code(vAdmin.post(sUrl, content=aBad)) == "FILE_TYPE", aBad[:20]
    assert code(vAdmin.post(sUrl, content=pack(aPNG + b"x" * (3 * 1024 * 1024)))) == "FILE_BIG"
    assert code(vAdmin.post(sUrl.replace("PROBLEM", "LAIN"), content=pack())) == "INVALID_REQUEST"
    for _ in range(20):
        data(vAdmin.post(sUrl, content=pack()))
    assert code(vAdmin.post(sUrl, content=pack())) == "FILE_MANY"
    vUse = data(vAdmin.get(f"/api/projects/{iOne}/files-usage"))
    assert vUse["Project"] == vUse["Total"] == 20 * (len(aPNG) + len(aJPG)) and not vUse["Cloud"]
    # Gambar tahap 6 belum punya ukuran di database
    vDb["MYDFMESH_TXNFILES"].update_many({}, {"$unset": {"IDBSIZE": ""}})
    migrate(vDb)
    assert data(vAdmin.get(f"/api/projects/{iOne}/files-usage"))["Total"] == 20 * len(aPNG)
    monkeypatch.setattr(get_settings(), "FILES_MAX_MB", 0)
    vNew = add_issue(vAdmin, iOne, Title="B")
    assert code(vAdmin.post(f"/api/projects/{iOne}/records/ISS/{vNew['RowId']}/files?group=PROBLEM", content=pack())) == "FILE_FULL"
