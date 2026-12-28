# Data dummy: isinya konsisten, bisa diisi sekali, dan bisa dihapus tanpa menyentuh data buatan sendiri
from core.database import sCOL_LOGS, sCOL_PROJECTS, sCOL_USERS
from scripts.dummy_content import vLOGS, vPROJECTS, vRISKS
from scripts import dummy_data
from scripts.dummy_data import clear, fill, has_demo
from scripts.dummy_plan import vSTAGES
from services.record import date_rules
from services.record.kinds import kind_of
from tests.test_records import data, fnAdd  # noqa: F401


def test_dummy_data_in_and_out(vDb, vAdmin, fnProject, fnAdd):  # noqa: F811
    vUser = vDb[sCOL_USERS].find_one({"VUSERNAME": "admin1"})
    for sCode, vContent in vPROJECTS.items():
        iProject = fnProject(sCode)
        vProject = vDb[sCOL_PROJECTS].find_one({"IPROJID": iProject})
        vMine = fnAdd(iProject, Pic=vContent["People"][0])["Row"]  # memakai PIC yang sama dengan data dummy
        fill(vDb, vUser, vProject, vContent)
        assert has_demo(vDb, iProject)
        sUrl = f"/api/projects/{iProject}"
        vKinds = {v["VLOGCD"]: kind_of(v) for v in vDb[sCOL_LOGS].find({"IPROJID": iProject})}
        assert list(vKinds) == ["SIT", "UAT", "ISS", *(v[1] for v in vLOGS.get(sCode, [])), *(["RSK"] if sCode in vRISKS else [])]
        vRows = {s: data(vAdmin.get(f"{sUrl}/records/{s}"))["Rows"] for s in vKinds}
        assert [len(vRows[s]) for s in ("SIT", "UAT", "ISS")] == [len(vContent["Sit"]) + 1, len(vContent["Uat"]), len(vContent["Issues"])]
        for sKind, aRows in vRows.items():
            vKind = vKinds[sKind]
            for v in aRows:
                aEmpty = [s for s in vKind.aRequired if not v[s]] + [s for s, fn in vKind.vNeeds.items() if fn(v) and not v[s]]
                assert not aEmpty, (v["Id"], aEmpty)
                assert not date_rules.problems(vKind, {}, v), v["Id"]
                assert all(not v[s] or v[s] in aChoice for s, aChoice in vKind.vChoices.items()), v["Id"]
        aSit = {v["Id"]: v for v in vRows["SIT"]}
        assert all(aSit[v["SourceId"]]["Status"] == "FAILED" for v in vRows["ISS"] if v["SourceId"])
        vMaster = data(vAdmin.get(f"{sUrl}/master"))
        assert sum(v["Count"] for v in vMaster["Used"]) == sum(map(len, vRows.values()))

        # Timeline cocok dengan log-nya
        vPlan = data(vAdmin.get(f"{sUrl}/plan"))
        assert bool(vPlan["Settings"]) == (sCode in vSTAGES) == (sCode != "ANT")
        sToday = vPlan["Today"]
        for p in vPlan["Phases"]:
            assert not any(a["Outside"] for a in p["Activities"]), (sCode, p["Name"])
            for x in p["Logs"]:
                aDates = [v["TestDate"] for v in vRows[x["Code"]] if v.get("TestDate")] + [v["RaisedDate"] for v in vRows[x["Code"]] if v.get("RaisedDate") and x["Code"] in ("TRN", "HYP")]
                assert all(p["Start"] <= s <= min(p["End"], sToday) for s in aDates), (sCode, x["Code"], p["Start"], p["End"], aDates)
                if x["IsTest"] and not p["Closed"] and p["Mode"] == "LOG":
                    assert p["Progress"] == min(99, 100 * x["Passed"] // x["Total"])
        for v in vRows["SIT"] + vRows["UAT"] + vRows["ISS"]:
            assert all(not v.get(s) or v[s] <= sToday for s in ("FixedDate", "RetestDate", "TestDate", "RaisedDate")), (sCode, v["Id"])
        if sCode in vSTAGES:
            vP = {p["Name"]: p for p in vPlan["Phases"]}
            aWant = {"MYF": (100, "DONE", 100, "DONE"), "ASE": (60, "LATE", 50, "PROGRESS"), "WED": (100, "DONE", 40, "PROGRESS")}
            if sCode in aWant:
                assert (vP["SIT"]["Progress"], vP["SIT"]["Status"], vP["UAT"]["Progress"], vP["UAT"]["Status"]) == aWant[sCode], sCode
            assert vP["SIT"]["Status"] == {"MYV": "PROGRESS", "MSC": "UPCOMING"}.get(sCode, vP["SIT"]["Status"])

        clear(vDb, vProject)
        assert not has_demo(vDb, iProject) and not data(vAdmin.get(f"{sUrl}/plan"))["Settings"]
        assert [v["Code"] for v in data(vAdmin.get(f"{sUrl}/logs"))] == ["SIT"]
        assert [v["Id"] for v in data(vAdmin.get(f"{sUrl}/records/SIT"))["Rows"]] == [vMine["Id"]]
        vMaster = data(vAdmin.get(f"{sUrl}/master"))
        assert [v["Name"] for v in vMaster["Nodes"]] == ["Web", "Account"]
        assert [v["Value"] for v in vMaster["Values"] if v["List"] == "PIC"] == [vContent["People"][0]]
        assert {v["Id"] for v in data(vAdmin.get(f"{sUrl}/edits"))["Rows"]} == {sCode, vMine["Id"]}


def test_dummy_plan_on_any_day(vDb, vAdmin, fnProject, monkeypatch):
    """Dijalankan pada tanggal berapa pun (akhir pekan, libur, awal tahun), tanggal data tidak pernah keluar dari fasenya."""
    from datetime import datetime, timedelta, timezone

    from scripts import dummy_plan
    from services.plan import plan_acts, plan_common, plan_logs, plan_service
    vUser = vDb[sCOL_USERS].find_one({"VUSERNAME": "admin1"})
    vIds = {s: fnProject(s) for s in vSTAGES}
    for nDay in (0, 1, 2, 3, 8, 9, 10, 11, 100, 101, 102):
        dNow = datetime(2026, 12, 23, 14, 0, tzinfo=timezone.utc) + timedelta(days=nDay)
        sToday = dNow.date().isoformat()
        for m in (dummy_plan, plan_logs, plan_service, plan_common, plan_acts):
            monkeypatch.setattr(m, "today", lambda s=sToday: s)
        for m in (dummy_plan, dummy_data):
            monkeypatch.setattr(m, "now_utc", lambda d=dNow: d)
        for sCode, iProject in vIds.items():
            vProject = vDb[sCOL_PROJECTS].find_one({"IPROJID": iProject})
            clear(vDb, vProject)
            fill(vDb, vUser, vProject, vPROJECTS[sCode])
            sUrl = f"/api/projects/{iProject}"
            vPlan = data(vAdmin.get(f"{sUrl}/plan"))
            sAt = vSTAGES[sCode]["at"][0]
            assert next(p for p in vPlan["Phases"] if p["Name"] == sAt)["Start"] < sToday
            for p in vPlan["Phases"]:
                for x in p["Logs"]:
                    for v in data(vAdmin.get(f"{sUrl}/records/{x['Code']}"))["Rows"]:
                        s = v.get("TestDate") or (v.get("RaisedDate") if x["Code"] in ("TRN", "HYP") else "")
                        assert not s or p["Start"] <= s <= min(p["End"], sToday), (sToday, sCode, v["Id"], s, p["Start"], p["End"])


def test_online_asks_and_backs_up_first(vAdmin, fnProject, fnAdd, tmp_path, monkeypatch):  # noqa: F811
    from core.database import get_client
    from scripts import go_online
    from scripts.init_db import setup_collections
    iOne, iTwo = fnProject("MSC"), fnProject("ASE")
    fnAdd(iOne)
    fnAdd(iTwo)
    vOnline = get_client()["DBMYDFM"]
    setup_collections(vOnline)
    go_online.copy_data(get_client()["DVMYDFM"], vOnline, ["MSC", "ASE"])
    monkeypatch.setattr(dummy_data, "pick_database", lambda: None)
    monkeypatch.setattr(dummy_data, "get_db", lambda: vOnline)
    monkeypatch.setattr(dummy_data.Path, "home", lambda: tmp_path)

    def run(*pReply) -> int:
        aReply = list(pReply)
        monkeypatch.setattr("builtins.input", lambda _: aReply.pop(0))
        monkeypatch.setattr("sys.argv", ["x", "--online"])
        nCode = dummy_data.main()
        assert not aReply
        return nCode
    fnRows = lambda s: vOnline["MYDFMESH_TXNSCENARIOS"].count_documents({"IPROJID": vOnline[sCOL_PROJECTS].find_one({"VPROJCD": s})["IPROJID"], "VKIND": "SIT"})
    assert run("n", "") == 0 and (fnRows("ASE"), fnRows("MSC")) == (1, 1)
    assert list(tmp_path.rglob("*.zip"))
    assert run("y", "g") == 0 and (fnRows("ASE"), fnRows("MSC")) == (5, 8)  # y: data sendiri tetap ada, g: diganti
    assert run("y", "y") == 0 and (fnRows("ASE"), fnRows("MSC")) == (5, 8)
    monkeypatch.setattr("scripts.backup.write_backup", lambda *a: (_ for _ in ()).throw(OSError("penuh")))
    assert run() == 1  # tanpa cadangan tidak ada yang diubah
    get_client().drop_database("DBMYDFM")
