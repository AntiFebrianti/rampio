# =========================
# TES PENGAJUAN PROJECT oleh Manage, dan jawaban Admin
# =========================
from datetime import timedelta

import pytest

from core.database import sCOL_NOTIFS, sCOL_PROJECTS, sCOL_USERS
from core.timeutil import now_utc
from tests.test_records import code, data, fnAdd  # noqa: F401

sURL = "/api/projects"
sREQ = f"{sURL}/requests"


def ask(pClient, pCode="NEW", **p):
    return pClient.post(sREQ, json={"name": f"Project {pCode}", "code": pCode, **p})


def yes(pClient, pId, pAccess=None):
    """Disetujui seperti yang dilihat Admin, atau dengan akses yang diubahnya."""
    v = next((x for x in data(pClient.get(sREQ)) if x["RequestId"] == pId), {"Ver": 1, "People": []})
    return pClient.post(f"{sREQ}/{pId}/approve", json={"ver": v["Ver"], "access": {x["UserId"]: x["Access"] for x in v["People"]} if pAccess is None else pAccess})


def bell(pClient):
    return [(v["Type"], v["Args"].get("Code"), v["Args"].get("Yes")) for v in data(pClient.get("/api/notifications", params={"filter": "UNREAD", "limit": 100}))["Rows"]]


def codes(pClient):
    return [v["Code"] for v in data(pClient.get(sURL))]


@pytest.fixture()
def vTeam(vAdmin, fnProject, fnMember):
    iOne = fnProject("ONE")
    vOut = {"admin": vAdmin, "manage": fnMember("kelola", iOne, pAccess="MANAGE")[1], "other": fnMember("lain", iOne, pAccess="MANAGE")[1], "edit": fnMember("isi", iOne)[1]}
    for c in vOut.values():
        c.put("/api/notifications/read", json={})
    return iOne, vOut


def test_ask_and_approve(vDb, vTeam, fnAdd):  # noqa: F811
    _, c = vTeam
    assert code(ask(c["edit"])) == "MANAGE_ONLY"
    vRow, = data(ask(c["manage"], category="FNC", logs=["SIT", "UAT_EXT"]))
    assert (vRow["State"], vRow["Code"], vRow["Category"]["Name"], vRow["By"], vRow["Mine"]) == ("WAIT", "NEW", "Finance", "Kelola", True)
    iNew = vRow["RequestId"]
    # Belum bisa dibuka siapa pun, juga oleh pengaju dan Admin, dan tidak memakai nomor kategori
    assert all("NEW" not in codes(c[s]) for s in c) and data(c["other"].get(sREQ)) == []
    for s in ("manage", "admin"):
        for sPath in ("", "/logs", "/plan", "/edits"):
            assert c[s].get(f"{sURL}/{iNew}{sPath}").status_code == 404
    assert next(v["Next"] for v in data(c["admin"].get(f"{sURL}/categories")) if v["Id"] == "FNC") == "FNC-00001"
    assert "NEW" not in [v["Code"] for v in data(c["admin"].get("/api/usage"))["Projects"]] and data(c["admin"].get(f"{sURL}/trash/list")) == []
    assert bell(c["admin"]) == [("PROJASK", "NEW", None)] and bell(c["other"]) == []
    for s in ("manage", "other"):
        assert c[s].post(f"{sREQ}/{iNew}/approve", json={}).status_code == 403
    v = data(yes(c["admin"], iNew))
    assert (v["ProjectId"], v["CategoryId"]) == (iNew, "FNC-00001")
    assert bell(c["admin"]) == [] and bell(c["manage"]) == [("PROJANS", "NEW", True)]
    assert "NEW" in codes(c["manage"]) and "NEW" not in codes(c["other"]) and data(c["manage"].get(sREQ)) == []
    assert [x["Code"] for x in data(c["manage"].get(f"{sURL}/{iNew}/logs"))] == ["SIT", "ISS"]
    assert fnAdd(iNew)["Row"]["Id"] == "NEW-SIT-0001" and "OREQ" not in vDb[sCOL_PROJECTS].find_one({"IPROJID": iNew})
    assert {e["Field"] for e in data(c["manage"].get(f"{sURL}/{iNew}/edits"))["Rows"]} >= {"Created", "Approved"}
    assert code(yes(c["admin"], iNew)) == "REQ_GONE"


def test_reject_fix_and_ask_again(vTeam):
    _, c = vTeam
    iNew = data(ask(c["manage"]))[0]["RequestId"]
    assert code(c["admin"].post(f"{sREQ}/{iNew}/reject", json={"reason": " "})) == "REQ_REASON"
    assert data(c["admin"].post(f"{sREQ}/{iNew}/reject", json={"reason": "Kodenya kurang jelas"})) == []
    vRow, = data(c["manage"].get(sREQ))
    assert (vRow["State"], vRow["Reason"]) == ("REJECTED", "Kodenya kurang jelas") and bell(c["manage"]) == [("PROJANS", "NEW", False)]
    assert code(yes(c["admin"], iNew)) == "REQ_GONE"  # menunggu diperbaiki dulu
    vBody = {"name": "Nama Baru", "code": "NBR"}
    assert code(c["other"].put(f"{sREQ}/{iNew}", json=vBody)) == "REQ_GONE" and code(c["other"].delete(f"{sREQ}/{iNew}")) == "REQ_GONE"
    assert code(c["manage"].put(f"{sREQ}/{iNew}", json={**vBody, "code": "ONE"})) == "PROJECT_CODE_TAKEN"
    vRow, = data(c["manage"].put(f"{sREQ}/{iNew}", json=vBody))
    assert (vRow["State"], vRow["Code"], vRow["Reason"]) == ("WAIT", "NBR", "") and bell(c["admin"]) == [("PROJASK", "NBR", None)]
    data(yes(c["admin"], iNew, {}))  # aksesnya diatur nanti di Users
    assert "NBR" in codes(c["admin"]) and "NBR" not in codes(c["manage"])


def test_code_limit_and_cancel(vTeam):
    _, c = vTeam
    aIds = [data(ask(c["manage"], s))[-1]["RequestId"] for s in ("AAA", "BBB", "CCC")]
    assert code(ask(c["manage"], "DDD")) == "REQ_MANY" and code(ask(c["other"], "AAA")) == "PROJECT_CODE_WAIT" and code(ask(c["other"], "XYZ", category="NGAWUR")) == "CAT_GONE"
    assert c["admin"].post(sURL, json={"name": "X", "code": "AAA"}).json()["Data"]["Code"] == "PROJECT_CODE_WAIT"
    assert len(bell(c["admin"])) == 3
    assert len(data(c["manage"].delete(f"{sREQ}/{aIds[0]}"))) == 2 and len(bell(c["admin"])) == 2
    data(ask(c["other"], "AAA"))
    assert [v["Mine"] for v in data(c["admin"].get(sREQ))] == [False] * 3


def test_rejected_ones_expire(vDb, vTeam, vAdmin):
    _, c = vTeam
    iOld, iNew = (data(ask(c["manage"], s))[-1]["RequestId"] for s in ("AAA", "BBB"))
    data(vAdmin.post(f"{sREQ}/{iOld}/reject", json={"reason": "x"}))
    vDb[sCOL_PROJECTS].update_many({"IPROJID": {"$in": [iOld, iNew]}}, {"$set": {"DUPDATED": now_utc() - timedelta(days=31)}})
    vAdmin.get("/api/cron/daily")
    vAdmin.get("/api/cron/trash")
    assert [v["Code"] for v in data(c["manage"].get(sREQ))] == ["BBB"]  # yang masih menunggu tidak pernah terhapus sendiri


def test_answer_can_be_switched_off(vDb, vTeam):
    _, c = vTeam
    fnMine = lambda s: {v["Code"] for v in data(c[s].get("/api/notifications/settings"))["Mine"]}
    assert "PROJANS" in fnMine("manage") and "PROJANS" not in fnMine("edit") and "PROJASK" in fnMine("admin") and "PROJASK" not in fnMine("manage")
    data(c["manage"].put("/api/notifications/settings", json={"code": "PROJANS", "on": False}))
    data(c["admin"].put("/api/notifications/settings", json={"code": "PROJASK", "on": False}))
    vDb[sCOL_NOTIFS].delete_many({})
    iNew = data(ask(c["manage"]))[0]["RequestId"]
    data(yes(c["admin"], iNew))
    assert bell(c["admin"]) == [] == bell(c["manage"])


def test_category_by_manage(vAdmin, vTeam):
    iOne, c = vTeam
    assert set(data(c["manage"].get(f"{sURL}/categories"))[0]) == {"Id", "Code", "Name"} and c["edit"].get(f"{sURL}/categories").status_code == 403
    sPath = f"{sURL}/{iOne}/category"
    assert code(c["edit"].put(sPath, json={"category": "FNC"})) == "MANAGE_ONLY"
    assert data(c["manage"].put(sPath, json={"category": "FNC"}))["CategoryId"] == "FNC-00001"
    assert code(c["manage"].put(sPath, json={"category": "SLS"})) == "CAT_FILLED" and code(c["manage"].put(sPath, json={"category": ""})) == "CAT_FILLED"
    assert data(vAdmin.put(sPath, json={"category": "SLS"}))["CategoryId"] == "SLS-00001"


# =========================
# USULAN AKSES, NAMA DAN KODE, TIMELINE
# =========================
def _ids(pDb):
    return {v["VUSERNAME"]: v["IUSERID"] for v in pDb[sCOL_USERS].find({})}


def _note(pClient):
    return data(pClient.get("/api/notifications", params={"filter": "UNREAD"}))["Rows"][0]["Args"]


def test_admin_changes_the_access(vDb, vTeam, fnMember):
    iOne, c = vTeam
    iView, _ = fnMember("lihat", iOne, pAccess="VIEW")
    i = _ids(vDb)
    aNames = data(c["manage"].get(f"{sREQ}/people"))
    assert {v["Name"] for v in aNames} == {"Kelola", "Lain", "Isi", "Lihat"} and set(aNames[0]) == {"UserId", "Name"}  # tanpa email, tanpa Admin
    assert c["edit"].get(f"{sREQ}/people").status_code == 403
    vRow, = data(ask(c["manage"], access={i["lain"]: "VIEW", i["isi"]: "EDIT", iView: "VIEW", i["kelola"]: "VIEW"}))
    assert {v["Name"]: v["Access"] for v in vRow["People"]} == {"Kelola": "MANAGE", "Lain": "VIEW", "Isi": "EDIT", "Lihat": "VIEW"}  # pengaju selalu Manage
    iNew = vRow["RequestId"]
    data(yes(c["admin"], iNew, {i["kelola"]: "MANAGE", i["lain"]: "EDIT", i["isi"]: "EDIT", iView: "NONE"}))
    vNow = {v["DisplayName"]: v["Access"].get(str(iNew)) for v in data(c["admin"].get("/api/users"))}
    assert (vNow["Kelola"], vNow["Lain"], vNow["Isi"], vNow["Lihat"]) == ("MANAGE", "EDIT", "EDIT", None)
    assert sorted((v["Name"], v["From"], v["To"]) for v in _note(c["manage"])["Changes"]) == [("Lain", "VIEW", "EDIT"), ("Lihat", "VIEW", "NONE")]
    aEdits = {(e["Field"], e["OldValue"], e["NewValue"]) for e in data(c["manage"].get(f"{sURL}/{iNew}/edits"))["Rows"]}
    assert ("Access: Lain", "VIEW", "EDIT") in aEdits
    assert code(ask(c["manage"], "SAL", access={i["admin1"]: "EDIT"})) == "USER_MISSING" and code(ask(c["manage"], "SAL", access={999: "EDIT"})) == "USER_MISSING"


def test_approved_as_it_was_read(vDb, vTeam):
    """Diubah pengaju setelah dibuka Admin: Admin harus memeriksa lagi."""
    _, c = vTeam
    vOld, = data(ask(c["manage"]))
    vNew, = data(c["manage"].put(f"{sREQ}/{vOld['RequestId']}", json={"name": "Lain Lagi", "code": "NEW", "access": {_ids(vDb)["lain"]: "MANAGE"}}))
    sUrl = f"{sREQ}/{vOld['RequestId']}/approve"
    assert vNew["Ver"] == vOld["Ver"] + 1 and code(c["admin"].post(sUrl, json={"ver": vOld["Ver"], "access": {}})) == "REQ_GONE"
    assert c["admin"].post(sUrl, json={"ver": vNew["Ver"], "access": {}}).status_code == 200


def test_same_name_or_code(vDb, vTeam, monkeypatch):
    _, c = vTeam
    iFirst = data(ask(c["manage"], "AAA", name="Gudang Baru"))[0]["RequestId"]
    assert code(ask(c["other"], "BBB", name="gudang  BARU")) == "REQ_NAME_WAIT" and code(ask(c["other"], "AAA", name="Lain")) == "PROJECT_CODE_WAIT"
    assert code(ask(c["other"], "CCC", name="project one")) == "REQ_NAME_TAKEN"
    data(c["manage"].put(f"{sREQ}/{iFirst}", json={"name": "Gudang Baru", "code": "AAA"}))  # miliknya sendiri
    # Dua pengajuan di saat bersamaan: yang kedua lolos pemeriksaan pertama, tetapi tidak yang terakhir
    from services.project import project_request
    fnReal, aCalls = project_request._check_name, []
    monkeypatch.setattr(project_request, "_check_name", lambda *a: aCalls.append(a) or (fnReal(*a) if len(aCalls) > 1 else None))
    assert code(ask(c["other"], "DDD", name="Gudang Baru")) == "REQ_NAME_WAIT" and vDb[sCOL_PROJECTS].count_documents({"BACTIVE": "W"}) == 1


def test_rejected_frees_the_code(vDb, vTeam):
    _, c = vTeam
    iOld = data(ask(c["manage"], "AAA", name="Gudang"))[0]["RequestId"]
    data(c["admin"].post(f"{sREQ}/{iOld}/reject", json={"reason": "Belum perlu"}))
    assert _note(c["manage"]) == {"Code": "AAA", "Title": "Gudang", "Yes": False, "Reason": "Belum perlu"}
    assert data(c["manage"].get(sREQ))[0]["Code"] == "AAA"  # pengajunya tetap melihat kode yang dulu diminta
    iNew = data(ask(c["other"], "AAA", name="Gudang"))[0]["RequestId"]  # langsung bisa dipakai yang lain
    assert code(c["manage"].put(f"{sREQ}/{iOld}", json={"name": "Gudang 2", "code": "AAA"})) == "PROJECT_CODE_WAIT"
    data(yes(c["admin"], iNew))
    # Ditolak sebelum aturan ini ada: kodenya masih tertahan, dilepas saat diminta
    iThird = data(ask(c["other"], "BBB"))[0]["RequestId"]
    vDb[sCOL_PROJECTS].update_one({"IPROJID": iThird}, {"$set": {"BACTIVE": "R"}})
    data(ask(c["manage"], "BBB", name="Lain"))
    assert data(c["other"].get(sREQ))[0]["Code"] == "BBB"


def test_with_timeline(vDb, vTeam):
    _, c = vTeam
    i = _ids(vDb)["kelola"]
    for sCode, sAccess, vWant in (("AAA", "MANAGE", (True, True)), ("BBB", "VIEW", (True, False)), ("CCC", "NONE", (False, False))):
        vRow = data(ask(c["manage"], sCode, plan=True))[-1]
        assert vRow["Plan"] is True
        data(yes(c["admin"], vRow["RequestId"], {i: sAccess}))
        assert (_note(c["manage"])["Open"], _note(c["manage"])["Plan"]) == vWant
