# TES URUTAN TANGGAL: tidak bisa mundur melewati tanggal sebelumnya, dan yang sudah terjadi tidak bisa di masa depan
from datetime import date, timedelta

import pytest

from core.database import sCOL_ISSUES
from core.timeutil import today
from tests.test_issues import add_issue, add_log
from tests.test_records import code, data, edit, fnAdd  # noqa: F401
from tests.test_risk_daily import risk, vRisk  # noqa: F401


def day(n: int) -> str:
    return (date.fromisoformat(today()) + timedelta(days=n)).isoformat()


def test_risk_due_date(vRisk, vAdmin, vDb):  # noqa: F811
    iOne, _ = vRisk
    assert code(risk(vAdmin, iOne, TargetDate=day(-8))) == "DATE_WRONG"  # Raised At kosong = hari ini
    assert code(risk(vAdmin, iOne, RaisedDate=day(1))) == "DATE_WRONG"
    v = data(risk(vAdmin, iOne, RaisedDate=day(-10), TargetDate=day(-8)))["Row"]  # dicatat terlambat: boleh, asal urut
    fnPut = lambda **c: vAdmin.put(f"/api/projects/{iOne}/records/RSK/{v['RowId']}", json={"changes": c, "base": {s: v[s] for s in c}})
    vBad = fnPut(TargetDate=day(-11)).json()
    assert vBad["Data"]["Fields"] == ["TargetDate"] and "Raised At" in vBad["Message"]
    assert code(fnPut(RaisedDate=day(-7))) == "DATE_WRONG"
    assert data(fnPut(TargetDate=day(-10)))["Row"]["TargetDate"] == day(-10)  # hari yang sama boleh
    # Data lama yang terlanjur salah tetap bisa diedit di field lain
    vDb[sCOL_ISSUES].update_one({"IISSUEID": v["RowId"]}, {"$set": {"VTARGETDT": day(-30)}})
    assert data(fnPut(Title="Judul baru"))["Row"]["Title"] == "Judul baru"


def test_test_dates(vAdmin, fnProject, fnAdd):  # noqa: F811
    iOne = fnProject("ONE")
    r = fnAdd(iOne)["Row"]
    assert code(edit(vAdmin, iOne, r, Status="PASSED", TestDate=day(2))) == "DATE_WRONG"
    r = data(edit(vAdmin, iOne, r, Status="FAILED", Actual="Gagal", TestDate=day(-5)))["Row"]
    for c in ({"TargetDate": day(-6)}, {"RetestStatus": "DONE", "Solution": "x", "FixedDate": day(-6)}, {"RetestStatus": "PASSED", "Solution": "x", "RetestDate": day(-6)},
              {"RetestStatus": "PASSED", "Solution": "x", "FixedDate": day(-2), "RetestDate": day(-3)}):
        assert code(edit(vAdmin, iOne, r, **c)) == "DATE_WRONG", c
    # Retest dua hari lalu baru dicatat hari ini: tanggal perbaikannya tidak diisi hari ini
    r = data(edit(vAdmin, iOne, r, RetestStatus="REOPENED", Solution="x", RetestNote="Masih", RetestDate=day(-2)))["Row"]
    assert (r["FixedDate"], r["RetestDate"]) == (day(-2), day(-2))
    # Putaran kedua tidak boleh sebelum retest putaran pertama
    assert code(edit(vAdmin, iOne, r, RetestStatus="DONE", FixedDate=day(-3))) == "DATE_WRONG"
    r = data(edit(vAdmin, iOne, r, RetestStatus="DONE", FixedDate=day(-1)))["Row"]
    assert r["Rounds"][0]["RetestDate"] == day(-2) and code(edit(vAdmin, iOne, r, FixedDate=day(-4))) == "DATE_WRONG"


@pytest.mark.parametrize("vBad", [{"TargetDate": day(-4)}, {"RaisedDate": day(3)}])
def test_issue_dates(vAdmin, fnProject, vBad):
    iOne = fnProject("ONE")
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    r = add_issue(vAdmin, iOne, RaisedDate=day(-3))
    assert code(vAdmin.put(f"/api/projects/{iOne}/records/ISS/{r['RowId']}", json={"changes": vBad, "base": {s: r[s] for s in vBad}})) == "DATE_WRONG"


def test_year_out_of_range(vAdmin, fnProject, fnAdd):  # noqa: F811
    """Tahun yang belum selesai diketik (0002) tidak boleh tersimpan."""
    iOne = fnProject("ONE")
    r = fnAdd(iOne)["Row"]
    for s in ("0002-01-01", "9999-12-31"):
        assert code(edit(vAdmin, iOne, r, Status="PASSED", TestDate=s)) == "DATE_INVALID"
