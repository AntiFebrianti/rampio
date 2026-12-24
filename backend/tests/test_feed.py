# =========================
# TES SYNC KE EXCEL: isi CSV, siapa yang boleh mengatur, dan link yang dimatikan
# =========================
import csv
from io import StringIO

from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, edit, fnAdd  # noqa: F401


def read(pClient, pPath) -> list[dict]:
    vResp = pClient.get(pPath)
    assert vResp.status_code == 200, vResp.text
    assert vResp.headers["content-type"] == "text/csv; charset=utf-8" and vResp.headers["cache-control"] == "no-store"
    return list(csv.DictReader(StringIO(vResp.text)))


def test_feed_follows_website(vDb, vAdmin, fnProject, fnAdd, fnClient):  # noqa: F811
    iOne, iTwo = fnProject("ONE"), fnProject("TWO")
    sUrl, vExcel = f"/api/projects/{iOne}/records/SIT", fnClient()  # vExcel: tanpa login
    fnAdd(iTwo, Title="Milik project lain")
    vRow = fnAdd(iOne, Title="=1+1", Steps="Buka, lalu\nklik \"Simpan\"")["Row"]
    assert data(vAdmin.get(f"{sUrl}/feed"))["Path"] == ""
    vFeed = data(vAdmin.post(f"{sUrl}/feed"))
    vOne, = read(vExcel, vFeed["Path"])
    assert vOne["Scenario ID"] == vRow["Id"] and vOne["Test Scenario"] == " =1+1" and vOne["Test Steps"] == "Buka, lalu\nklik \"Simpan\""
    assert set(vFeed["Dates"]) <= set(vOne) and "Created Date" in vFeed["Dates"] and set(vFeed["Numbers"]) <= set(vOne)
    # Perubahan di website langsung terbawa, dan yang dihapus hilang
    fnAdd(iOne, Title="Kedua")
    assert [v["Test Scenario"] for v in read(vExcel, vFeed["Path"])] == [" =1+1", "Kedua"]
    data(vAdmin.delete(f"{sUrl}/{vRow['RowId']}"))
    assert [v["Test Scenario"] for v in read(vExcel, vFeed["Path"])] == ["Kedua"]
    assert data(vAdmin.get(f"{sUrl}/feed"))["LastUsed"]
    assert vExcel.head(vFeed["Path"]).status_code == 200


def test_client_input_reaches_feed_without_hidden_fields(vAdmin, fnProject, fnClient):
    iOne = fnProject("ONE")
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    sUrl = f"/api/projects/{iOne}/records/ISS"
    vFeed = data(vAdmin.post(f"{sUrl}/feed"))
    assert read(fnClient(), vFeed["Path"]) == []
    vLink = data(vAdmin.post(f"/api/projects/{iOne}/links", json={"label": "Tim Finance", "access": "EDIT", "logs": ["ISS"]}))[0]
    vGuest, sBase = fnClient(), f"/api/guest/{vLink['LinkId']}"
    data(vGuest.post(f"{sBase}/join", json={"key": vLink["Key"], "name": "Budi"}))
    data(vGuest.post(f"{sBase}/projects/{iOne}/records/ISS", json={"values": {"Title": "Dari client", "Description": "Salah", "Application": "Web"}}))
    vOne, = read(fnClient(), vFeed["Path"])
    assert "Dari client" in vOne.values() and vOne["Created By"] == "Budi (Tim Finance)"
    # Client tidak bisa melihat atau membuat link sync
    for sMethod in ("GET", "POST", "DELETE"):
        assert vGuest.request(sMethod, f"{sBase}/projects/{iOne}/records/ISS/feed").status_code in (404, 405)
        assert vGuest.request(sMethod, f"{sUrl}/feed").status_code == 401


def test_only_manage_and_dead_links(vDb, vAdmin, fnProject, fnMember, fnClient):
    iOne = fnProject("ONE")
    sUrl, vExcel = f"/api/projects/{iOne}/records/SIT/feed", fnClient()
    _, vSari = fnMember("sari", iOne)
    sFirst = data(vAdmin.post(sUrl))["Path"]
    assert code(vSari.get(sUrl)) == code(vSari.post(sUrl)) == code(vSari.delete(sUrl)) == "MANAGE_ONLY"
    assert "VFEED" not in vSari.get(f"/api/projects/{iOne}/logs").text
    sSecond = data(vAdmin.post(sUrl))["Path"]
    iLog, sKey = sSecond.removeprefix("/api/data/").removesuffix(".csv").split("-", 1)
    for sBad in (sFirst, f"/api/data/{iLog}-{'A' * 24}.csv", f"/api/data/{int(iLog) + 1}-{sKey}.csv", "/api/data/x.csv", f"/api/data/{iLog}-.csv"):
        assert code(vExcel.get(sBad)) == "NOT_FOUND", sBad
    assert vExcel.get(sSecond).status_code == 200
    vDb["MYDFMESH_MSTPROJECTS"].update_one({"IPROJID": iOne}, {"$set": {"BACTIVE": "N"}})
    assert vExcel.get(sSecond).status_code == 404
    vDb["MYDFMESH_MSTPROJECTS"].update_one({"IPROJID": iOne}, {"$set": {"BACTIVE": "Y"}})
    assert data(vAdmin.delete(sUrl))["Path"] == "" and vExcel.get(sSecond).status_code == 404
