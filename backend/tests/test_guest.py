# =========================
# TES LINK CLIENT: apa yang terlihat, apa yang boleh diubah, dan link yang dimatikan
# =========================
from datetime import timedelta

import pytest

from core.timeutil import now_utc
from tests.test_files import pack
from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, edit, fnAdd  # noqa: F401


@pytest.fixture()
def fnLink(vAdmin, fnClient):
    """Membuat link lalu masuk sebagai client. Hasil: (link, browser client, awalan alamat)"""
    def _link(iProject, pLogs, pAccess="EDIT", pName="Budi", pLabel="Tim Finance"):
        v = data(vAdmin.post(f"/api/projects/{iProject}/links", json={"label": pLabel, "access": pAccess, "logs": pLogs}))[-1]
        vGuest, sBase = fnClient(), f"/api/guest/{v['LinkId']}"
        assert data(vGuest.post(f"{sBase}/open", json={"key": v["Key"]}))["Name"] is None
        assert data(vGuest.post(f"{sBase}/join", json={"key": v["Key"], "name": pName}))["Name"] == pName
        return v, vGuest, f"{sBase}/projects/{iProject}"
    return _link


@pytest.fixture()
def iOne(vAdmin, fnProject):
    iProject = fnProject("ONE")
    add_log(vAdmin, iProject, "ISS", "UAT_EXT", "List Issue")
    add_log(vAdmin, iProject, "UAT", "UAT_INT", "UAT")
    return iProject


def put(pClient, pUrl, pRow, **pChanges):
    return pClient.put(f"{pUrl}/{pRow['RowId']}", json={"changes": pChanges, "base": {s: pRow[s] for s in pChanges}})


vISSUE = {"Title": "Total salah", "Description": "Selisih 1 rupiah", "Application": "Web"}


def test_only_shared_logs_and_nothing_else(vAdmin, iOne, fnProject, fnAdd, fnLink, fnClient):  # noqa: F811
    iTwo = fnProject("TWO")
    fnAdd(iOne, Title="Rahasia internal")
    v, vGuest, sUrl = fnLink(iOne, ["ISS"])
    assert [x["Code"] for x in data(vGuest.get(f"{sUrl}/logs"))] == ["ISS"]
    assert data(vGuest.get(f"{sUrl}/records/ISS"))["Rows"] == [] and vGuest.get(f"{sUrl}/master").status_code == 200
    # Log lain, project lain, dan link lain
    assert code(vGuest.get(f"{sUrl}/records/SIT")) == "LOG_MISSING"
    assert code(vGuest.post(f"{sUrl}/records/SIT/sync", json={"clientId": "x" * 10, "since": now_utc().isoformat()})) == "LOG_MISSING"
    assert code(vGuest.get(f"/api/guest/{v['LinkId']}/projects/{iTwo}/logs")) == "PROJECT_MISSING"
    vOther = data(vAdmin.post(f"/api/projects/{iTwo}/links", json={"label": "Lain", "access": "EDIT", "logs": ["SIT"]}))[0]
    assert vGuest.get(f"/api/guest/{vOther['LinkId']}/projects/{iTwo}/logs").status_code == 401
    # Alamat yang tidak dibuka untuk client
    for sMethod, sPath in (("GET", ""), ("GET", "/edits"), ("GET", "/export"), ("GET", "/links"), ("GET", "/files-backup"), ("GET", "/issue-options"), ("GET", "/logs/ISS/sources"),
                           ("POST", "/files-purge"), ("POST", "/logs"), ("POST", "/records/ISS/copy"), ("POST", "/records/ISS/export"), ("POST", "/records/ISS/import/save"),
                           ("POST", "/master/values"), ("DELETE", "/records/ISS/1")):
        assert vGuest.request(sMethod, sUrl + sPath, json={} if sMethod == "POST" else None).status_code in (404, 405), sPath
    # Sesi client tidak berlaku di alamat biasa, dan sesi user tidak berlaku di alamat client
    assert vGuest.get(f"/api/projects/{iOne}/logs").status_code == 401 and vGuest.get("/api/users").status_code == 401
    assert code(vAdmin.get(f"{sUrl}/logs")) == "GUEST_NAME"
    assert code(fnClient().post(f"/api/guest/{v['LinkId']}/join", json={"key": "salah", "name": "Budi"})) == "LINK_INVALID"


def test_client_adds_issue(vAdmin, iOne, fnLink):
    _, vGuest, sUrl = fnLink(iOne, ["ISS"])
    sIss = f"{sUrl}/records/ISS"
    vRow = data(vGuest.post(sIss, json={"values": {**vISSUE, "Status": "OPEN", "PicSolving": ""}}))["Row"]
    assert (vRow["RaisedBy"], vRow["CreatedBy"], vRow["Status"]) == ("Budi (Tim Finance)", "Budi (Tim Finance)", "OPEN") and vRow["RaisedDate"]
    assert data(vGuest.post(sIss, json={"values": {**vISSUE, "RaisedBy": "Sari"}}))["Row"]["RaisedBy"] == "Sari"
    for vBad in ({"PicSolving": "Dev"}, {"Status": "PASSED"}, {"Solution": "x"}, {"Channel": "Email"}):  # Channel disembunyikan di log ini
        assert code(vGuest.post(sIss, json={"values": {**vISSUE, **vBad}})) == "GUEST_FIELD"
    # Laporannya sendiri bisa diperbaiki selama OPEN. Milik tim tidak.
    vRow = data(put(vGuest, sIss, vRow, Title="Total laporan salah"))["Row"]
    vTeam = add_issue(vAdmin, iOne)
    assert code(put(vGuest, sIss, vTeam, Title="x")) == "GUEST_FIELD" and data(put(vGuest, sIss, vTeam, Remarks="Setuju"))
    assert code(put(vGuest, sIss, vRow, Status="PASSED")) == "GUEST_STATUS" == code(put(vGuest, sIss, vRow, Status="CLOSED"))
    # Tim memperbaiki, client menilai
    vRow = data(edit(vAdmin, iOne, vRow, pKind="ISS", Status="DONE", Solution="Diperbaiki"))["Row"]
    assert code(put(vGuest, sIss, vRow, Title="lagi")) == "GUEST_FIELD"
    assert code(put(vGuest, sIss, vRow, Status="REOPENED")) == "REC_REQUIRED"
    vRow = data(put(vGuest, sIss, vRow, Status="REOPENED", RetestNote="Masih selisih"))["Row"]
    assert vRow["RetestBy"] == "Budi (Tim Finance)"
    assert data(put(vGuest, sIss, vRow, Status="PASSED"))["Row"]["EndDate"]
    aEdits = data(vAdmin.get(f"/api/projects/{iOne}/edits?item={vRow['Id']}"))["Rows"]
    assert {"Budi (Tim Finance)", "Admin Satu"} == {e["User"] for e in aEdits}


def test_client_tests_uat(vAdmin, iOne, fnAdd, fnLink):  # noqa: F811
    vRow = fnAdd(iOne, pKind="UAT")["Row"]
    _, vGuest, sUrl = fnLink(iOne, ["UAT"])
    sUat = f"{sUrl}/records/UAT"
    assert code(vGuest.post(sUat, json={"values": {"Title": "x"}})) == "GUEST_SCENARIO"
    for vBad in ({"Title": "x"}, {"Steps": "x"}, {"Solution": "x"}):
        assert code(put(vGuest, sUat, vRow, **vBad)) == "GUEST_FIELD"
    assert code(put(vGuest, sUat, vRow, Status="CLOSED", Remarks="x")) == "GUEST_STATUS"
    vRow = data(put(vGuest, sUat, vRow, Status="FAILED", Actual="Kosong", RetestStatus="IN PROGRESS"))["Row"]
    assert (vRow["RetestStatus"], vRow["Pic"]) == ("IN PROGRESS", "Budi (Tim Finance)") and vRow["TestDate"]
    assert code(put(vGuest, sUat, vRow, RetestStatus="PASSED")) == "GUEST_STATUS"
    vRow = data(edit(vAdmin, iOne, vRow, pKind="UAT", RetestStatus="DONE", Solution="ok"))["Row"]
    assert code(put(vGuest, sUat, vRow, Status="PASSED")) == "GUEST_STATUS"
    assert data(put(vGuest, sUat, vRow, RetestStatus="PASSED"))["Row"]["RetestBy"] == "Budi (Tim Finance)"


def test_view_link_and_pictures(vAdmin, iOne, fnLink, fnClient):
    vRow = add_issue(vAdmin, iOne)
    sTeam = f"/api/projects/{iOne}/records/ISS"
    iTeam = data(vAdmin.post(f"{sTeam}/{vRow['RowId']}/files?group=PROBLEM", content=pack()))[0]["FileId"]
    v, vGuest, sUrl = fnLink(iOne, ["ISS"])
    sFile = f"{sUrl}/records/ISS/{vRow['RowId']}/files?group=PROBLEM"
    iMine = data(vGuest.post(sFile, content=pack()))[1]["FileId"]
    assert vGuest.get(f"{sUrl}/records/ISS/files/{iTeam}").status_code == 200
    assert code(vGuest.delete(f"{sUrl}/records/ISS/files/{iTeam}")) == "FILE_DELETE"
    # Orang lain di link yang sama tidak bisa menghapus foto Budi
    vSari = fnClient()
    vSari.post(f"/api/guest/{v['LinkId']}/join", json={"key": v["Key"], "name": "Sari"})
    assert code(vSari.delete(f"{sUrl}/records/ISS/files/{iMine}")) == "FILE_DELETE"
    assert len(data(vGuest.delete(f"{sUrl}/records/ISS/files/{iMine}"))) == 1
    _, vView, sView = fnLink(iOne, ["ISS"], "VIEW", pLabel="Direksi")
    assert len(data(vView.get(f"{sView}/records/ISS"))["Rows"]) == 1
    assert code(vView.post(f"{sView}/records/ISS", json={"values": vISSUE})) == "VIEW_ONLY" == code(put(vView, f"{sView}/records/ISS", vRow, Remarks="x"))
    assert code(vView.post(f"{sView}/records/ISS/{vRow['RowId']}/files?group=PROBLEM", content=pack())) == "VIEW_ONLY"


def test_hidden_fields_stay_hidden(vAdmin, iOne, fnLink):
    vRow = add_issue(vAdmin, iOne, Activity="Catatan internal", Hours="5")
    _, vGuest, sUrl = fnLink(iOne, ["ISS"])
    vSeen = data(vGuest.get(f"{sUrl}/records/ISS"))["Rows"][0]
    vSync = data(vGuest.post(f"{sUrl}/records/ISS/sync", json={"clientId": "x" * 10, "since": (now_utc() - timedelta(hours=1)).isoformat()}))["Rows"][0]
    vSaved = data(put(vGuest, f"{sUrl}/records/ISS", vRow, Remarks="ok"))["Row"]
    for v in (vSeen, vSync, vSaved):
        assert "Activity" not in v and "Hours" not in v and v["Title"]
    assert data(vAdmin.get(f"/api/projects/{iOne}/records/ISS"))["Rows"][0]["Activity"] == "Catatan internal"  # tidak ikut terhapus


def test_manage_links(vDb, vAdmin, iOne, fnMember, fnLink):
    _, vSari = fnMember("sari", iOne)
    sLinks = f"/api/projects/{iOne}/links"
    assert vSari.get(sLinks).status_code == 403
    v, vGuest, sUrl = fnLink(iOne, ["ISS"], pName="Budi")
    assert code(vAdmin.post(sLinks, json={"label": "tim finance", "access": "EDIT", "logs": ["ISS"]})) == "NODE_EXISTS"
    assert code(vAdmin.post(sLinks, json={"label": "Kosong", "access": "EDIT", "logs": ["XXX"]})) == "LINK_LOGS"
    assert data(vAdmin.get(sLinks))[0]["Names"] == ["Budi"]
    # Diubah menjadi View: berlaku seketika tanpa mengganti alamat
    vNew = data(vAdmin.put(f"{sLinks}/{v['LinkId']}", json={"label": "Tim Finance", "access": "VIEW", "logs": ["ISS", "UAT"], "days": None}))[0]
    assert vNew["Key"] == v["Key"] and vNew["ExpiresAt"] == v["ExpiresAt"]
    assert code(vGuest.post(f"{sUrl}/records/ISS", json={"values": vISSUE})) == "VIEW_ONLY" and len(data(vGuest.get(f"{sUrl}/logs"))) == 2
    # Kedaluwarsa, diperpanjang, alamat diganti, dimatikan
    vDb["MYDFMESH_MSTLINKS"].update_one({}, {"$set": {"DEXPIRES": now_utc() - timedelta(minutes=1)}})
    assert code(vGuest.get(f"{sUrl}/logs")) == "LINK_INVALID" and data(vAdmin.get(sLinks))[0]["Expired"]
    data(vAdmin.put(f"{sLinks}/{v['LinkId']}", json={"label": "Tim Finance", "access": "VIEW", "logs": ["ISS"], "days": 7}))
    assert data(vGuest.get(f"{sUrl}/logs"))
    vFresh = data(vAdmin.post(f"{sLinks}/{v['LinkId']}/renew"))[0]
    assert vFresh["Key"] != v["Key"] and vGuest.get(f"{sUrl}/logs").status_code == 401
    sOpen = f"/api/guest/{v['LinkId']}/open"
    assert code(vGuest.post(sOpen, json={"key": v["Key"]})) == "LINK_INVALID" and data(vGuest.post(sOpen, json={"key": vFresh["Key"]}))["Name"] is None
    assert data(vAdmin.delete(f"{sLinks}/{v['LinkId']}")) == []
    assert code(vGuest.post(sOpen, json={"key": vFresh["Key"]})) == "LINK_INVALID"


def test_quota(vAdmin, iOne, fnLink, monkeypatch):
    monkeypatch.setattr("services.guest.guest_rules.nMAX_DAY", 2)
    _, vGuest, sUrl = fnLink(iOne, ["ISS"])
    a = [vGuest.post(f"{sUrl}/records/ISS", json={"values": vISSUE}) for _ in range(3)]
    assert [v.status_code for v in a] == [200, 200, 429]


def test_same_name_as_team(vAdmin, iOne, fnAdd, fnLink):  # noqa: F811
    """'Budi' internal dan 'Budi' client menjadi dua nama di Master, dan nama terpanjang tetap muat."""
    data(vAdmin.post(f"/api/projects/{iOne}/master/values", json={"list": "PIC", "name": "Budi"}))
    vRow = fnAdd(iOne, pKind="UAT")["Row"]
    _, vGuest, sUrl = fnLink(iOne, ["UAT"], pName="Budi")
    assert data(put(vGuest, f"{sUrl}/records/UAT", vRow, Status="PASSED"))["Row"]["Pic"] == "Budi (Tim Finance)"
    vRow = fnAdd(iOne, pKind="UAT", Title="Dua")["Row"]
    _, vGuest, sUrl = fnLink(iOne, ["UAT"], pName="N" * 40, pLabel="L" * 35)
    assert data(put(vGuest, f"{sUrl}/records/UAT", vRow, Status="PASSED"))["Row"]["Pic"] == f"{'N' * 40} ({'L' * 35})"


def test_master_only_from_shared_logs(vAdmin, iOne, fnAdd, fnLink):  # noqa: F811
    """Nama aplikasi, module, PIC, dan client lain dari log yang tidak dibagikan tidak boleh sampai ke client."""
    fnAdd(iOne, Application="Aplikasi Rahasia", Module="Module Rahasia", Pic="Orang Rahasia")
    add_issue(vAdmin, iOne, Application="Web Toko", Module="Kasir", RaisedBy="Budi")
    vShared, vClient, sUrl = fnLink(iOne, ["ISS"])
    vMaster = data(vClient.get(f"{sUrl}/master"))
    assert "Rahasia" not in str(vMaster)
    assert [v["Name"] for v in vMaster["Nodes"]] == ["Web Toko", "Kasir"]
    assert {"Budi", "Client"} <= {v["Value"] for v in vMaster["Values"]}  # yang dipakai, dan nilai awal yang umum
    # Nilai baru yang mirip: tim diberi tahu, client tidak, karena yang mirip bisa berasal dari log lain
    vIssue = {**vISSUE, "Application": "Aplikasi Rahasi"}
    assert [v["Near"] for v in data(vClient.post(f"{sUrl}/records/ISS", json={"values": vIssue}))["Added"] if v["Near"]] == []
    # Tim tetap melihat semuanya
    assert "Rahasia" in str(data(vAdmin.get(f"/api/projects/{iOne}/master")))


# =========================
# LINK UNTUK ORANG TERTENTU: satu link, hanya email di daftar yang bisa masuk
# =========================
def test_only_listed_emails(vAdmin, iOne, fnClient):
    sUrl = f"/api/projects/{iOne}/links"
    vBody = {"label": "Tim Finance", "access": "EDIT", "logs": ["ISS"], "mode": "PEOPLE",
             "people": [{"email": " Budi@Contoh.com ", "name": "Budi (S), A"}, {"email": "budi@contoh.com"}, {"email": "siti@contoh.com"}]}
    assert code(vAdmin.post(sUrl, json={**vBody, "people": []})) == "LINK_PEOPLE"
    assert code(vAdmin.post(sUrl, json={**vBody, "people": [{"email": "dewi@contoh"}]})) == "EMAIL_INVALID"
    assert code(vAdmin.post(sUrl, json={**vBody, "mode": "LAIN"})) == "INVALID_REQUEST"
    v = data(vAdmin.post(sUrl, json=vBody))[-1]
    assert [(x["Email"], x["Name"]) for x in v["People"]] == [("budi@contoh.com", "Budi S A"), ("siti@contoh.com", "")]
    sBase, vGuest = f"/api/guest/{v['LinkId']}", fnClient()
    vOpen = data(vGuest.post(f"{sBase}/open", json={"key": v["Key"]}))
    assert vOpen["NeedEmail"] and "contoh.com" not in str(vOpen)  # daftar emailnya tidak pernah dikirim ke client
    for sEmail in ("", "andi@contoh.com", "budi@contoh.co", "budi"):
        assert code(vGuest.post(f"{sBase}/join", json={"key": v["Key"], "name": "Andi", "email": sEmail})) == "LINK_EMAIL"
    vIn = vGuest.post(f"{sBase}/join", json={"key": v["Key"], "name": "Siti Aminah", "email": "SITI@contoh.com "})
    assert "contoh.com" not in vIn.text and vGuest.get(f"{sBase}/projects/{iOne}/records/ISS").status_code == 200
    vSiti = data(vAdmin.get(sUrl))[-1]["People"][1]
    assert vSiti["Name"] == "Siti Aminah" and vSiti["LastUsed"]
    # Frontend lama yang belum mengenal mode tidak boleh membuka link ini untuk semua orang
    vOld = {s: x for s, x in vBody.items() if s not in ("mode", "people")}
    assert data(vAdmin.put(f"{sUrl}/{v['LinkId']}", json=vOld))[-1]["Mode"] == "PEOPLE"
    # Dihapus dari daftar: langsung keluar. Yang lain dan alamat link-nya tidak berubah
    vNew = data(vAdmin.put(f"{sUrl}/{v['LinkId']}", json={**vBody, "people": [{"email": "budi@contoh.com"}, {"email": "rina@contoh.com"}]}))[-1]
    assert vNew["Key"] == v["Key"] and vNew["People"][0]["Name"] == "Budi S A"
    assert code(vGuest.get(f"{sBase}/projects/{iOne}/records/ISS")) == "GUEST_NAME"
    assert data(vGuest.post(f"{sBase}/open", json={"key": v["Key"]}))["Name"] is None
    # Riwayat bisa dibaca semua anggota, jadi hanya jumlahnya yang ditulis
    sHistory = vAdmin.get(f"/api/projects/{iOne}/edits").text
    assert "2 people (+1 -1)" in sHistory and "contoh.com" not in sHistory


def test_open_link_becomes_listed(vAdmin, iOne, fnLink):
    """Link lama yang diubah menjadi orang tertentu: yang sudah masuk harus mengisi emailnya dulu."""
    v, vGuest, sUrl = fnLink(iOne, ["ISS"])
    assert v["Mode"] == "ANYONE" and vGuest.get(f"{sUrl}/records/ISS").status_code == 200
    vBody = {"label": "Tim Finance", "access": "EDIT", "logs": ["ISS"], "mode": "PEOPLE", "people": [{"email": "budi@contoh.com"}]}
    vAdmin.put(f"/api/projects/{iOne}/links/{v['LinkId']}", json=vBody)
    assert code(vGuest.get(f"{sUrl}/records/ISS")) == "GUEST_NAME"
    vAdmin.put(f"/api/projects/{iOne}/links/{v['LinkId']}", json={**vBody, "mode": "ANYONE", "people": []})
    assert vGuest.get(f"{sUrl}/records/ISS").status_code == 200
