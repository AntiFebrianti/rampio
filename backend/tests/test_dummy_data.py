# Data dummy: isinya konsisten, bisa diisi sekali, dan bisa dihapus tanpa menyentuh data buatan sendiri
from core.database import sCOL_LOGS, sCOL_PROJECTS, sCOL_USERS
from scripts.dummy_content import vLOGS, vPROJECTS
from scripts.dummy_data import clear, fill, has_demo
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
        assert list(vKinds) == ["SIT", "UAT", "ISS", *(v[1] for v in vLOGS.get(sCode, []))]
        vRows = {s: data(vAdmin.get(f"{sUrl}/records/{s}"))["Rows"] for s in vKinds}
        assert [len(vRows[s]) for s in ("SIT", "UAT", "ISS")] == [len(vContent["Sit"]) + 1, len(vContent["Uat"]), len(vContent["Issues"])]
        for sKind, aRows in vRows.items():
            vKind = vKinds[sKind]
            for v in aRows:
                aEmpty = [s for s in vKind.aRequired if not v[s]] + [s for s, fn in vKind.vNeeds.items() if fn(v) and not v[s]]
                assert not aEmpty, (v["Id"], aEmpty)
                assert all(not v[s] or v[s] in aChoice for s, aChoice in vKind.vChoices.items()), v["Id"]
        aSit = {v["Id"]: v for v in vRows["SIT"]}
        assert all(aSit[v["SourceId"]]["Status"] == "FAILED" for v in vRows["ISS"] if v["SourceId"])
        vMaster = data(vAdmin.get(f"{sUrl}/master"))
        assert sum(v["Count"] for v in vMaster["Used"]) == sum(map(len, vRows.values()))

        clear(vDb, vProject)
        assert not has_demo(vDb, iProject)
        assert [v["Code"] for v in data(vAdmin.get(f"{sUrl}/logs"))] == ["SIT"]
        assert [v["Id"] for v in data(vAdmin.get(f"{sUrl}/records/SIT"))["Rows"]] == [vMine["Id"]]
        vMaster = data(vAdmin.get(f"{sUrl}/master"))
        assert [v["Name"] for v in vMaster["Nodes"]] == ["Web", "Account"]
        assert [v["Value"] for v in vMaster["Values"] if v["List"] == "PIC"] == [vContent["People"][0]]
        assert {v["Id"] for v in data(vAdmin.get(f"{sUrl}/edits"))["Rows"]} == {sCode, vMine["Id"]}
