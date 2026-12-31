# =========================
# TES HAK AKSES SEMUA ENDPOINT. Daftarnya dibaca dari aplikasi, jadi endpoint baru yang lupa dijaga langsung ketahuan di sini.
# =========================
import re

import pytest

from app import app
from tests.test_files import pack
from tests.test_guest import fnLink  # noqa: F401
from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, fnAdd  # noqa: F401

# Boleh dibuka tanpa login. Yang memakai kunci (undangan, reset, link client, data sync) memeriksa kuncinya sendiri.
aPUBLIC = {"/api/health", "/api/auth/status", "/api/auth/invite/check", "/api/auth/register", "/api/auth/login", "/api/auth/logout",
           "/api/auth/reset/check", "/api/auth/forgot", "/api/auth/reset", "/api/data/{sFile}", "/api/guest/{iLink}/open", "/api/guest/{iLink}/join", "/api/cron/trash", "/api/cron/daily"}
# Mengubah data, tetapi boleh untuk View: hanya membaca atau menandai diri sendiri
aVIEW_POST = {"/records/{sLog}/sync", "/records/{sLog}/export"}
# Khusus Manage / Admin
aMANAGE = {("POST", "/logs"), ("PUT", "/logs/{sLog}"), ("DELETE", "/logs/{sLog}"), ("PUT", "/logs/{sLog}/fields"), ("PUT", "/master/nodes/{iNode}"),
           ("DELETE", "/master/nodes/{iNode}"), ("PUT", "/master/values/{iValue}"), ("DELETE", "/master/values/{iValue}"), ("GET", "/links"), ("POST", "/links"),
           ("POST", "/trash/purge"),
           ("GET", "/backups"), ("POST", "/backups"), ("GET", "/backups/{sName}/preview"), ("POST", "/backups/{sName}/restore"),
           ("PUT", "/links/{iLinkId}"), ("DELETE", "/links/{iLinkId}"), ("POST", "/links/{iLinkId}/renew"), ("GET", "/files-backup"), ("POST", "/files-backup"),
           ("POST", "/files-purge"), ("GET", "/records/{sLog}/feed"), ("POST", "/records/{sLog}/feed"), ("DELETE", "/records/{sLog}/feed"), ("PUT", ""), ("PUT", "/color"), ("PUT", "/category"),
           ("GET", "/files-usage"), ("PUT", "/plan/settings"), ("POST", "/plan/phases"), ("PUT", "/plan/phases/{iPhase}"), ("DELETE", "/plan/phases/{iPhase}"),
           ("PUT", "/plan/logs"), ("POST", "/plan/paste"), ("GET", "/plan/templates"), ("POST", "/plan/templates"), ("DELETE", "/plan/templates/{sTemplate}"), ("POST", "/delete"), ("POST", "/edits/clear"),
           ("PUT", "/reports/meeting"), ("PUT", "/reports/templates"), ("POST", "/reports/images/{sUse}"), ("DELETE", "/reports/images/{sUse}")}


def routes() -> list[tuple[str, str]]:
    return [(sMethod.upper(), sPath) for sPath, vMethods in app.openapi()["paths"].items() for sMethod in vMethods]


def fill(pPath: str, **pIds) -> str:
    return re.sub(r"{(\w+)}", lambda m: str(pIds.get(m[1], "C0000")), pPath)


@pytest.fixture()
def vWorld(vAdmin, fnProject, fnAdd, fnLink):  # noqa: F811
    """Dua project berisi. Semua nomor di bawah milik project ONE."""
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    for i in (iOne, iTwo):
        add_log(vAdmin, i, "ISS", "UAT_EXT", "List Issue")
        fnAdd(i)
    vRow = add_issue(vAdmin, iOne)
    vFile = data(vAdmin.post(f"/api/projects/{iOne}/records/ISS/{vRow['RowId']}/files?group=PROBLEM", content=pack()))[0]
    vLink, vGuest, _ = fnLink(iOne, ["ISS"])
    vMaster = data(vAdmin.get(f"/api/projects/{iOne}/master"))
    return {"iProject": iOne, "iTwo": iTwo, "sLog": "ISS", "iRow": vRow["RowId"], "iFile": vFile["FileId"], "iLinkId": vLink["LinkId"], "iLink": vLink["LinkId"],
            "iNode": vMaster["Nodes"][0]["NodeId"], "iValue": vMaster["Values"][0]["ValueId"], "iUser": 1, "iPhase": 1, "iAct": 1, "iDeleted": 1, "iRequest": 1, "sTemplate": "x", "iReport": 1, "iImage": 1, "sUse": "CLIENT", "sFile": "x.csv", "sName": "x", "vGuest": vGuest}


def test_nothing_open_without_login(vWorld, fnClient):
    aOpen = [(sMethod, sPath) for sMethod, sPath in routes() if sPath not in aPUBLIC
             and fnClient().request(sMethod, fill(sPath, **vWorld), json={}).status_code != 401]
    assert not aOpen, aOpen


def test_other_project_is_invisible(vWorld, fnMember):
    """Anggota project TWO, bahkan dengan Manage, tidak bisa menyentuh apa pun di project ONE."""
    _, vBudi = fnMember("budi", vWorld["iTwo"], pAccess="MANAGE")
    aLeak = []
    for sMethod, sPath in routes():
        if "{iProject}" in sPath and not sPath.startswith("/api/guest"):
            nCode = vBudi.request(sMethod, fill(sPath, **vWorld), json={}).status_code
            if nCode != (403 if (sMethod, sPath) == ("PUT", "/api/projects/{iProject}") else 404):
                aLeak.append((sMethod, sPath, nCode))
    assert [v for v in aLeak if v[2] != 404] == [], aLeak
    # Nomor milik project ONE dipasang di alamat project TWO: tetap tidak ketemu
    vMix = {**vWorld, "iProject": vWorld["iTwo"]}
    for sMethod, sPath in (("GET", "/records/{sLog}/files/{iFile}"), ("DELETE", "/records/{sLog}/files/{iFile}"), ("GET", "/records/{sLog}/{iRow}/files"),
                           ("DELETE", "/records/{sLog}/{iRow}"), ("DELETE", "/master/nodes/{iNode}"), ("DELETE", "/master/values/{iValue}"),
                           ("DELETE", "/links/{iLinkId}"), ("POST", "/links/{iLinkId}/renew")):
        assert vBudi.request(sMethod, fill("/api/projects/{iProject}" + sPath, **vMix)).status_code == 404, sPath


def test_view_and_edit_limits(vWorld, fnMember):
    _, vView = fnMember("lihat", vWorld["iProject"], pAccess="VIEW")
    _, vEdit = fnMember("isi", vWorld["iProject"], pAccess="EDIT")
    aWrong = []
    for sMethod, sPath in routes():
        if not sPath.startswith("/api/projects/{iProject}"):
            continue
        sShort, sUrl = sPath.removeprefix("/api/projects/{iProject}"), fill(sPath, **vWorld)
        bManage = (sMethod, sShort) in aMANAGE
        for sWho, vClient, bBlocked in (("VIEW", vView, bManage or (sMethod != "GET" and sShort not in aVIEW_POST)), ("EDIT", vEdit, bManage)):
            if bBlocked and (nCode := vClient.request(sMethod, sUrl, json={}).status_code) != 403:
                aWrong.append((sWho, sMethod, sShort, nCode))
    assert not aWrong, aWrong


def test_admin_only(vWorld, fnMember):
    _, vManage = fnMember("kelola", vWorld["iProject"], pAccess="MANAGE")
    for sMethod, sPath in routes():
        if sPath.startswith(("/api/users", "/api/usage", "/api/notifications/rules", "/api/projects/requests/{iRequest}/")) or sPath.endswith(("/edits/clear", "/reports/templates")) or (sMethod, sPath) in (("PUT", "/api/projects/categories"), ("POST", "/api/projects"), ("PUT", "/api/projects/{iProject}")):
            assert code(vManage.request(sMethod, fill(sPath, **vWorld), json={})) == "ADMIN_ONLY", (sMethod, sPath)


def test_client_session_stays_in_its_link(vWorld):
    """Sesi client tidak berlaku di alamat tim internal, project lain, atau log yang tidak dibagikan."""
    vGuest = vWorld["vGuest"]
    for sMethod, sPath in routes():
        if sPath in aPUBLIC:
            continue
        if not sPath.startswith("/api/guest"):
            assert vGuest.request(sMethod, fill(sPath, **vWorld), json={}).status_code == 401, (sMethod, sPath)
            continue
        assert vGuest.request(sMethod, fill(sPath, **{**vWorld, "iProject": vWorld["iTwo"]}), json={}).status_code == 404, (sMethod, sPath)
        if "{sLog}" in sPath:
            assert vGuest.request(sMethod, fill(sPath, **{**vWorld, "sLog": "SIT"}), json={}).status_code == 404, (sMethod, sPath)


def test_csrf_header_required(vWorld, vAdmin):
    for sMethod, sPath in routes():
        if sMethod not in ("GET", "HEAD"):
            assert vAdmin.request(sMethod, fill(sPath, **vWorld), json={}, headers={"X-DFM-Client": ""}).status_code == 403, (sMethod, sPath)


def test_rubbish_never_breaks_the_server(vWorld, vAdmin):
    """Isian ngawur dijawab dengan pesan yang jelas (4xx), tidak pernah error server (5xx)."""
    aBodies = [{}, [], None, "x", 1, {"values": None}, {"values": {"Title": None}}, {"values": {"Title": {"$gt": ""}}}, {"values": {"Title": "a" * 100_000}},
               {"values": {"$where": "1"}}, {"changes": {"Status": "NGAWUR"}, "base": {}}, {"changes": {"IPROJID": "2"}, "base": {}}, {"identity": {"$ne": ""}, "password": {"$ne": ""}},
               {"name": "\x00", "code": "$$$", "type": "?"}, {"ids": [-1, 10**30]}, {"rowIds": [10**30], "source": "SIT"}, {"since": "bukan tanggal", "clientId": "x"},
               {"since": "0001-01-01T00:00:00+00:00", "clientId": "a" * 24}, {"label": " ", "access": "ADMIN", "logs": ["XXX"]}, {"key": "../../x"}, {"text": "(),,"}, {"changes": {"1": "SUPER"}}]
    aBroken = []
    for sMethod, sPath in routes():
        for vIds in (vWorld, {**vWorld, "iRow": 10**30, "iFile": -1, "iNode": 0, "iValue": 10**20, "iLinkId": 0, "iLink": 10**25, "iUser": 10**25, "sLog": "$ne", "sFile": "%00"}):
            for vBody in aBodies if sMethod in ("POST", "PUT") else [None]:
                if (sMethod, sPath) == ("POST", "/api/auth/logout-all") or sPath == "/api/auth/logout":
                    continue
                vResp = vAdmin.request(sMethod, fill(sPath, **vIds), json=vBody)
                if vResp.status_code >= 500:
                    aBroken.append((sMethod, sPath, str(vBody)[:60], vIds["sLog"], vResp.status_code))
        for sQuery in ("?after=-5", "?after=abc", "?offset=-1", "?limit=99999", "?item=" + "x" * 500, "?group=X&name=" + "y" * 5000, "?thumb=zzz"):
            if sMethod == "GET" and vAdmin.get(fill(sPath, **vWorld) + sQuery).status_code >= 500:
                aBroken.append((sMethod, sPath, sQuery))
        if sMethod == "POST":
            for aRaw in (b"", b"\xff" * 50, b"\xff\xff\xff\xff" + b"\x89PNG\r\n\x1a\n", b"PK\x03\x04" + b"0" * 100):
                if vAdmin.post(fill(sPath, **vWorld), content=aRaw).status_code >= 500:
                    aBroken.append((sMethod, sPath, repr(aRaw[:12])))
    assert not aBroken, "\n".join(map(str, aBroken))
