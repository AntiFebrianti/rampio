# =========================
# TES KATEGORI PROJECT DAN PROJECT CATEGORY ID
# =========================
from datetime import date, timedelta

from core.database import sCOL_PHASES, sCOL_PROJECTS, sCOL_SEQS
from core.timeutil import now_utc, today
from tests.test_plan_logs import fnToday, vSit  # noqa: F401
from tests.test_records import code, data, edit, fnAdd  # noqa: F401

sURL = "/api/projects"


def make(pClient, pCode, pCategory="", **p):
    return pClient.post(sURL, json={"name": f"Project {pCode}", "code": pCode, "category": pCategory, **p})


def one(pClient, pCode):
    return next(v for v in data(pClient.get(sURL)) if v["Code"] == pCode)


def cats(pClient):
    return data(pClient.get(f"{sURL}/categories"))


def put(pClient, pItems):
    return pClient.put(f"{sURL}/categories", json={"items": [{"id": v.get("Id", ""), "name": v["Name"], "code": v["Code"]} for v in pItems]})


def move(pClient, pProject, pCategory):
    return data(pClient.put(f"{sURL}/{pProject['ProjectId']}", json={"name": pProject["Name"], "keepMonths": 6, "category": pCategory}))


def test_running_numbers(vAdmin, fnAdd):  # noqa: F811
    assert [v["Name"] for v in cats(vAdmin)] == ["Inventory", "Finance", "Sales", "Logistics", "Administration", "Purchasing", "Others"]
    assert [data(make(vAdmin, s, c))["CategoryId"] for s, c in (("MYF", "FNC"), ("FNB", "FNC"), ("NGT", "SLS"), ("OLD", ""))] == ["FNC-00001", "FNC-00002", "SLS-00001", ""]
    assert next(v for v in cats(vAdmin) if v["Id"] == "FNC") == {"Id": "FNC", "Code": "FNC", "Name": "Finance", "Next": "FNC-00003", "Used": 2}
    v = one(vAdmin, "MYF")
    assert v["Category"] == {"Id": "FNC", "Code": "FNC", "Name": "Finance", "Order": 1} and one(vAdmin, "OLD")["Category"] is None
    assert fnAdd(v["ProjectId"])["Row"]["Id"] == "MYF-SIT-0001"  # ID data tetap memakai kode project
    assert code(make(vAdmin, "BAD", "NGAWUR")) == "CAT_GONE" and code(make(vAdmin, "MYF", "FNC")) == "PROJECT_CODE_TAKEN"
    assert data(make(vAdmin, "TRI", "FNC"))["CategoryId"] == "FNC-00003"  # yang gagal tidak menghabiskan nomor


def test_move_and_back(vAdmin):
    make(vAdmin, "SLA", "SLS")
    v = data(make(vAdmin, "MYF", "FNC"))
    assert move(vAdmin, v, "SLS")["CategoryId"] == "SLS-00002"
    assert data(make(vAdmin, "FNB", "FNC"))["CategoryId"] == "FNC-00002"  # nomor lama tidak diberikan ke project lain
    assert move(vAdmin, v, "FNC")["CategoryId"] == "FNC-00001" and move(vAdmin, v, "")["CategoryId"] == ""
    assert move(vAdmin, v, "SLS")["CategoryId"] == "SLS-00002"
    assert move(vAdmin, v, None)["CategoryId"] == "SLS-00002"  # tidak dikirim = tidak diubah
    aEdits = [(e["OldValue"], e["NewValue"]) for e in data(vAdmin.get(f"{sURL}/{v['ProjectId']}/edits"))["Rows"] if e["Field"] == "Category"]
    assert sorted(aEdits) == sorted([("FNC-00001", "SLS-00002"), ("SLS-00002", "FNC-00001"), ("FNC-00001", ""), ("", "SLS-00002")])


def test_change_the_list(vAdmin):
    make(vAdmin, "MYF", "FNC")
    aCats = cats(vAdmin)
    assert code(put(vAdmin, [{**v, "Code": "FIN"} if v["Id"] == "FNC" else v for v in aCats])) == "CAT_LOCKED"  # sudah ada project-nya
    vNew = {"FNC": {"Name": "Keuangan"}, "SLS": {"Code": "SAL"}}
    aNew = [{"Name": "Human  Resource", "Code": "hrd"}, *({**v, **vNew.get(v["Id"], {})} for v in aCats if v["Id"] != "OTH")]
    aSaved = data(put(vAdmin, aNew))
    assert (aSaved[0]["Name"], aSaved[0]["Next"]) == ("Human Resource", "HRD-00001") and one(vAdmin, "MYF")["CategoryId"] == "FNC-00001"
    assert one(vAdmin, "MYF")["Category"]["Name"] == "Keuangan" and data(make(vAdmin, "SLA", "SLS"))["CategoryId"] == "SAL-00001"
    assert data(make(vAdmin, "HRM", aSaved[0]["Id"]))["CategoryId"] == "HRD-00001"
    assert code(put(vAdmin, [v for v in aSaved if v["Id"] != "FNC"])) == "CAT_USED"
    for vBad, sCode in (({"Name": "KEUANGAN", "Code": "ZZZ"}, "CAT_SAME"), ({"Name": "Baru", "Code": "FNC"}, "CAT_SAME"), ({"Name": "Baru", "Code": "1A"}, "CAT_CODE"), ({"Name": "Baru", "Code": "TERLALU"}, "CAT_CODE"),
                        ({"Name": " ", "Code": "NEW"}, "CAT_NAME"), ({"Id": "HILANG", "Name": "Baru", "Code": "NEW"}, "CAT_GONE")):
        assert code(put(vAdmin, [*aSaved, vBad])) == sCode, vBad
    assert len(cats(vAdmin)) == len(aSaved)


def test_trash_keeps_the_number(vAdmin):
    v = data(make(vAdmin, "MYF", "FNC"))
    data(vAdmin.post(f"{sURL}/{v['ProjectId']}/delete", json={"code": "MYF"}))
    assert code(put(vAdmin, [x for x in cats(vAdmin) if x["Id"] != "FNC"])) == "CAT_USED"
    assert code(put(vAdmin, [{**x, "Code": "FIN"} if x["Id"] == "FNC" else x for x in cats(vAdmin)])) == "CAT_LOCKED"
    assert data(make(vAdmin, "FNB", "FNC"))["CategoryId"] == "FNC-00002"
    assert data(vAdmin.post(f"{sURL}/trash/{v['ProjectId']}/restore"))["CategoryId"] == "FNC-00001"


def test_number_already_restored_from_a_backup(vDb, vAdmin):
    make(vAdmin, "MYF", "FNC")
    make(vAdmin, "FNB", "FNC")
    vDb[sCOL_SEQS].delete_one({"VSEQNM": "SE_PROJCAT_FNC"})
    assert data(make(vAdmin, "TRI", "FNC"))["CategoryId"] == "FNC-00003"
    assert vDb[sCOL_PROJECTS].count_documents({"VCATID": "FNC"}) == 3


def test_members_see_only_theirs(vAdmin, fnMember):
    vMine, vOther = data(make(vAdmin, "MYF", "FNC")), data(make(vAdmin, "NGT", "SLS"))
    _, vSari = fnMember("sari", vMine["ProjectId"])
    v, = data(vSari.get(sURL))
    assert (v["CategoryId"], v["Phase"]) == ("FNC-00001", None)
    assert vSari.get(f"{sURL}/categories").status_code == 403 and vOther["Code"] not in vSari.get(sURL).text


# =========================
# FASE HARI INI. Harus selalu sama dengan halaman Timeline
# =========================
def _day(n):
    return (date.fromisoformat(today()) + timedelta(days=n)).isoformat()


def _set(pDb, pPhase, a, b, **p):
    pDb[sCOL_PHASES].update_one({"IPHASEID": pPhase}, {"$set": {"DSTART": _day(a), "DEND": _day(b), **p}})


def test_phase_today(vDb, vSit, vAdmin, fnAdd):  # noqa: F811
    iOne, _, v = vSit
    fnPhase = lambda: next(x for x in data(vAdmin.get(sURL)) if x["ProjectId"] == iOne)["Phase"]
    fnTimeline = lambda s: next(x for x in data(vAdmin.get(f"{sURL}/{iOne}/plan"))["Phases"] if x["Name"] == s)["Progress"]
    aIds = [x["IPHASEID"] for x in vDb[sCOL_PHASES].find({"IPROJID": iOne})]
    for i in aIds:
        _set(vDb, i, 10, 12)
    sSit = vDb[sCOL_PHASES].find_one({"IPHASEID": v["SIT"]})["VNAME"]
    assert fnPhase()["State"] == "NEXT" and fnPhase()["Start"] == _day(10)
    _set(vDb, v["SIT"], -2, 2)
    aRows = [fnAdd(iOne, Title=f"S{n}")["Row"] for n in range(3)]
    data(edit(vAdmin, iOne, aRows[0], Status="PASSED"))
    x = fnPhase()
    assert (x["State"], x["Name"], x["Progress"], x["Late"], x["Others"]) == ("RUN", sSit, 33, [], []) and fnTimeline(sSit) == 33
    # Lewat tanpa selesai. Fase lain yang berjalan tetap yang tampil, dengan catatan terlambat
    _set(vDb, v["SIT"], -5, -1)
    assert (fnPhase()["State"], fnPhase()["Name"], [y["Name"] for y in fnPhase()["Late"]]) == ("LATE", sSit, [sSit])
    iUat = next(i for i in aIds if i != v["SIT"])
    _set(vDb, iUat, -1, 3)
    assert fnPhase()["State"] == "RUN" and fnPhase()["Name"] != sSit and [y["Name"] for y in fnPhase()["Late"]] == [sSit]
    # Dikonfirmasi selesai, lalu ada skenario yang lebih baru dari konfirmasinya
    for nLast, nDone in ((3, 100), (2, 33)):
        _set(vDb, v["SIT"], -5, -1, OCLOSE={"OLAST": {"SIT": nLast}, "BFINAL": True, "VNAME": "A", "DAT": now_utc()})
        assert fnTimeline(sSit) == nDone and len(fnPhase()["Late"]) == (nDone < 100)
    _set(vDb, v["SIT"], -5, -1, OCLOSE={"OLAST": {"SIT": 3}, "BFINAL": True, "VNAME": "A", "DAT": now_utc()})
    for i in aIds:
        if i != v["SIT"]:
            vDb[sCOL_PHASES].delete_one({"IPHASEID": i})
    assert (fnPhase()["State"], fnPhase()["Progress"]) == ("DONE", 100)
