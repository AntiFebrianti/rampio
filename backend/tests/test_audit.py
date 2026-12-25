# =========================
# HASIL PEMERIKSAAN KEAMANAN & BEBAN: cron tidak bisa dipakai menghabiskan jatah, lama jawaban sama, sinkron hemat
# =========================
from datetime import timedelta
from time import monotonic

from tests.test_records import data

from core import once
from core.database import sCOL_CONFIGS, sCOL_EDITING
from core.timeutil import now_utc
from routers import auth, cron


def test_cron_runs_once(vDb, fnClient, monkeypatch):
    aRun, vClient = [], fnClient()
    monkeypatch.setattr(once, "nMINUTES", 10)
    monkeypatch.setattr(cron, "purge_expired", lambda *a: aRun.append(1))
    for _ in range(5):
        assert vClient.get("/api/cron/trash").status_code == 200
    assert len(aRun) == 1
    assert once.claim(vDb, "DAILY") and not once.claim(vDb, "DAILY")  # tiap pekerjaan punya jatah sendiri
    vDb[sCOL_CONFIGS].update_one({"VCONFCD": "CRON_TRASH"}, {"$set": {"DUPDATED": now_utc() - timedelta(minutes=11)}})
    vClient.get("/api/cron/trash")
    assert len(aRun) == 2


def test_forgot_takes_the_same_time(vAdmin, fnClient, monkeypatch):
    monkeypatch.setattr(auth, "nSAME_SECONDS", 0.2)
    for sName in ("admin1", "tidak-ada"):
        nStart = monotonic()
        assert fnClient().post("/api/auth/forgot", json={"identity": sName}).status_code == 200
        assert monotonic() - nStart >= 0.2


def test_sync_editing(vDb, vAdmin):
    iProject = data(vAdmin.post("/api/projects", json={"name": "Alpha", "code": "ALP", "logs": ["SIT"]}))["ProjectId"]
    sPath = f"/api/projects/{iProject}/records/SIT/sync"
    vBody = {"clientId": "tab-satu-1234", "since": now_utc().isoformat()}
    vDb[sCOL_EDITING].insert_one({"VCLIENTID": "9:lain", "IPROJID": iProject, "VKIND": "SIT", "IROWID": 1, "VFIELD": "Title", "IUSERID": 9, "VUSERNM": "Budi", "DEXPIRES": now_utc() + timedelta(seconds=30)})
    vDb[sCOL_EDITING].insert_one({"VCLIENTID": "9:lama", "IPROJID": iProject, "VKIND": "SIT", "IROWID": 2, "VFIELD": "Title", "IUSERID": 8, "VUSERNM": "Cici", "DEXPIRES": now_utc() - timedelta(seconds=1)})
    assert [v["User"] for v in data(vAdmin.post(sPath, json=vBody))["Editing"]] == ["Budi"]  # yang sudah lewat waktunya tidak tampil
    vAdmin.post(sPath, json={**vBody, "rowId": 1, "field": "Title"})
    assert vDb[sCOL_EDITING].count_documents({}) == 2  # milik sendiri masuk, yang lama dibersihkan
    vAdmin.post(sPath, json=vBody)
    assert vDb[sCOL_EDITING].count_documents({}) == 1


def test_counts_match(vDb, vAdmin):
    """Hitungan ringkas dari daftar log harus sama dengan hitungan langsung ke database, untuk semua jenis hasil."""
    from core.database import sCOL_LOGS, sCOL_SCENARIOS
    from services.log.log_service import list_logs
    from services.plan import plan_logs
    iProject = data(vAdmin.post("/api/projects", json={"name": "Alpha", "code": "ALP", "logs": ["SIT"]}))["ProjectId"]
    vDb[sCOL_SCENARIOS].insert_many([{"ISCENID": 900 + i, "IPROJID": iProject, "VKIND": "SIT", "INUMBER": 900 + i, "VROWCD": f"ALP-SIT-{900 + i}", "BACTIVE": "Y", "VSTATUS": s, "VRETSTAT": r}
                                     for i, (s, r) in enumerate([(s, r) for s in ("OPEN", "PASSED", "FAILED", "CLOSED") for r in (None, "", "OPEN", "PASSED", "FAILED")])])
    vLog = vDb[sCOL_LOGS].find_one({"IPROJID": iProject, "VLOGCD": "SIT"})
    vCount = next(v for v in list_logs(vDb, {"IPROJID": iProject}) if v["Code"] == "SIT")["Counts"]
    assert plan_logs._from_counts(vCount) == plan_logs._count(vDb, vLog)
