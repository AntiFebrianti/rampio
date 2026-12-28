"""Bukti B4: History hanya untuk yang punya akses project itu; Admin melihat semua."""
from tests.test_records import code, data, fnAdd  # noqa: F401

def test_history(vAdmin, fnClient, fnProject, fnMember, fnAdd):  # noqa: F811
    iA, iB = fnProject("AAA"), fnProject("BBB")
    c = {s: fnMember(s.lower(), iA, pAccess=s) for s in ("VIEW", "EDIT", "MANAGE")}
    fnAdd(iA); fnAdd(iB, Title="RAHASIA-B")
    U = "/api/projects/{}/edits"
    for sRole, v in c.items():
        x = v[1]
        aRows = data(x.get(U.format(iA)))["Rows"]
        assert aRows and not [r for r in aRows if r["Id"].startswith("BBB")], sRole
        for s in ("", "?q=RAHASIA", "?limit=500&offset=0", "/choices?column=User", "/choices?column=Id"):
            assert x.get(U.format(iB) + s).status_code == 404, (sRole, s)
        assert x.post(U.format(iB) + "/clear", json={"before": "2026-01-01"}).status_code in (403, 404)
        assert x.post(U.format(iA) + "/clear", json={"before": "2026-01-01"}).status_code == 403
    for i in (iA, iB):
        assert data(vAdmin.get(U.format(i)))["Rows"]
    assert fnClient().get(U.format(iA)).status_code == 401
    # akses dicabut: langsung tertutup, tanpa login ulang
    iUser, x = c["VIEW"]
    from core.database import get_db, sCOL_MEMBERS
    get_db()[sCOL_MEMBERS].delete_many({"IUSERID": iUser, "IPROJID": iA})
    assert x.get(U.format(iA)).status_code == 404
