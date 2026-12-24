# =========================
# TES ACAK: data dengan isian aneh diexport ke Excel lalu diimport lagi. Tidak boleh ada satu huruf pun yang berubah.
# Bibit acaknya tetap, jadi kegagalan bisa diulang.
# =========================
import csv
import random
from collections import Counter
from io import BytesIO, StringIO

from openpyxl import load_workbook

from services.record.kinds import base_kind, kind_of
from tests.test_excel import rows_of
from tests.test_issues import add_log
from tests.test_records import data

aODD = ["=1+1", "=HYPERLINK(\"http://x\")", "+62812", "-5", "@nama", "007", "1.10", "1e5", "TRUE", "2026-12-24", "24/12/2026", "N/A", "null", "é ñ 中文 العربية", "🙂 ok",
        "<b>tebal</b>", "'kutip'", "\"ganda\"", "a\nb\n\nc", "tab\tdi sini", "a,b;c|d", "100%", "Rp 1.500.000", "\\n", "{}", "x" * 400, "_x000D_", "a_x0041_b", "#REF!", "Yes"]
aNAMES = ["Budi", "Sari (TOP)", "Asep, Budi", "O'Neil", "李雷"]


def value(pRandom, pKind, pKey: str) -> str:
    vField = pKind.vFields[pKey]
    if pKey in pKind.vChoices:
        return pRandom.choice(pKind.vChoices[pKey])
    if vField.sType == "DATE":
        return f"20{pRandom.randint(10, 40)}-{pRandom.randint(1, 12):02}-{pRandom.randint(1, 28):02}"
    if vField.sType == "NUMBER":
        return pRandom.choice(["0", "0.5", "1234567", "8", "12345.678", "0.0001"])[:vField.nMax]
    if vField.sType == "URL":
        return pRandom.choice(["https://a.id/x?y=1&z=2#q", "http://contoh.id/%20a", "https://a.id/" + "p" * 300])
    if vField.sType == "MULTI":
        return pRandom.choice(aNAMES)
    sText = pRandom.choice(aODD)
    return " ".join(sText.split())[:vField.nMax] if vField.sType == "LINE" else sText[:vField.nMax]


def test_nothing_changes_through_excel(vDb, vAdmin, fnProject, fnClient):
    iOne, vRandom, vSeen = fnProject("ONE"), random.Random(7), Counter()
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    add_log(vAdmin, iOne, "UAT", "UAT_INT", "UAT")
    for sLog in ("SIT", "UAT", "ISS"):
        aCustom = [{"Key": "", "Label": f"Tambahan {s}", "Type": s, "Options": ["Satu", "=Dua"] if s == "CHOICE" else []} for s in ("LINE", "TEXT", "DATE", "NUMBER", "CHOICE")]
        vResp = vAdmin.put(f"/api/projects/{iOne}/logs/{sLog}/fields", json={"labels": {}, "hidden": [], "custom": aCustom})
        assert vResp.status_code == 200, vResp.text
        vKind = kind_of(vDb["MYDFMESH_MSTLOGS"].find_one({"IPROJID": iOne, "VLOGCD": sLog}))
        sUrl, nMade = f"/api/projects/{iOne}/records/{sLog}", 0
        for _ in range(120):
            vValues = {s: value(vRandom, vKind, s) for s in vKind.vFields if s not in ("SourceId", "DuplicateOf") and vRandom.random() < 0.8}
            for s in vKind.aRequired:
                vValues.setdefault(s, value(vRandom, vKind, s) or "x")
            if vValues.get("Tab"):
                vValues.setdefault("Module", "M")
            # Tanggalnya acak, tetapi berurutan dan tidak di masa depan. Yang tidak urut diuji di test_dates.py
            aDates = [s for s in ("RaisedDate", "TestDate", "FixedDate", "RetestDate", "TargetDate") if vValues.get(s)]
            for s, sDay in zip(aDates, sorted(f"20{vRandom.randint(10, 25)}-{vRandom.randint(1, 12):02}-{vRandom.randint(1, 28):02}" for _ in aDates)):
                vValues[s] = sDay
            if "RaisedDate" in vKind.vFields:
                vValues.setdefault("RaisedDate", "2010-01-01")
            vResp = vAdmin.post(sUrl, json={"values": vValues})
            assert vResp.status_code < 500, vResp.text
            nMade += vResp.status_code == 200
            vSeen[vResp.status_code] += 1
        assert nMade > 50, vResp.text
        aBefore = data(vAdmin.get(sUrl))["Rows"]
        aSheet = data(vAdmin.post(f"{sUrl}/import/read", content=vAdmin.post(f"{sUrl}/export", json={}).content))["Sheets"]
        aCheck = data(vAdmin.post(f"{sUrl}/import/check", json={"rows": rows_of(aSheet[0])}))["Rows"]
        aBad = [v for v in aCheck if v["State"] != "SAME"]
        assert not aBad and len(aCheck) == nMade, aBad[:3]
        # Sync ke Excel: jumlah baris sama, dan isinya sama kecuali spasi pengaman di depan rumus
        vFeed = data(vAdmin.post(f"{sUrl}/feed"))
        aCsv = list(csv.reader(StringIO(fnClient().get(vFeed["Path"]).content.decode(), newline="")))
        assert len(aCsv) == nMade + 1 and all(len(a) == len(aCsv[0]) for a in aCsv)
        iTitle = aCsv[0].index(vKind.vFields["Title"].sLabel)
        assert [a[iTitle].lstrip() for a in aCsv[1:]] == [v["Title"] for v in aBefore]
        assert data(vAdmin.get(sUrl))["Rows"] == aBefore  # membaca dan memeriksa tidak mengubah apa pun


def test_summary_matches_an_independent_count(vDb, vAdmin, fnProject):
    """Overview, lembar Log Summary di Excel, dan hitungan polos di sini harus memberi angka yang sama."""
    iOne, vRandom = fnProject("ONE"), random.Random(3)
    add_log(vAdmin, iOne, "ISS", "UAT_EXT", "List Issue")
    add_log(vAdmin, iOne, "UAT", "UAT_INT", "UAT")
    vExpect = {}
    for sLog, sCol, sType in (("SIT", "TXNSCENARIOS", "SIT"), ("UAT", "TXNSCENARIOS", "UAT_INT"), ("ISS", "TXNISSUES", "UAT_EXT")):
        bTest, aStatus, vCount = sCol == "TXNSCENARIOS", base_kind(sLog, sType).vChoices["Status"], Counter()
        aDocs = []
        for n in range(200):
            sStatus = vRandom.choice(aStatus)
            sRetest = vRandom.choice(["", "IN PROGRESS", "DONE", "PASSED", "REOPENED"]) if bTest and sStatus == "FAILED" else ""
            bGone = vRandom.random() < 0.1
            aDocs.append({"ISCENID" if bTest else "IISSUEID": 1000 * len(vExpect) + n, "IPROJID": iOne, "VKIND": sLog, "INUMBER": 5000 + n, "VSCENCD" if bTest else "VISSUECD": f"ONE-{sLog}-{5000 + n}",
                          "VSTATUS": sStatus, "VRETSTAT": sRetest, "VTITLE": "x", "BACTIVE": "N" if bGone else "Y", "VCREATOR": "a", "ICREATOR": 1,
                          "DCREATED": vDb["MYDFMESH_MSTPROJECTS"].find_one()["DCREATED"], "DUPDATED": vDb["MYDFMESH_MSTPROJECTS"].find_one()["DCREATED"]})
            if bGone:
                continue
            sLast = sRetest or sStatus
            vCount["Passed" if sLast == "PASSED" else "Waiting Retest" if sLast == "DONE" else "Closed" if sLast == "CLOSED"
                   else "Not Tested" if bTest and sLast == "OPEN" else "To Fix"] += 1
        vDb[f"MYDFMESH_{sCol}"].insert_many(aDocs)
        vExpect[sLog] = vCount
    for v in data(vAdmin.get(f"/api/projects/{iOne}/logs")):
        vWant, get = vExpect[v["Code"]], lambda *a, c=v["Counts"]: sum(c.get(s, 0) for s in a)  # noqa: B023
        assert v["Total"] == sum(vWant.values()) and (get("PASSED"), get("DONE"), get("CLOSED")) == (vWant["Passed"], vWant["Waiting Retest"], vWant["Closed"])
    vSheet = load_workbook(BytesIO(vAdmin.get(f"/api/projects/{iOne}/export").content))["Log Summary"]
    aHeads = [vSheet.cell(7, i).value for i in range(1, 9)]
    vCode = {"SIT": "SIT", "UAT": "UAT", "List Issue": "ISS"}
    for n in range(8, 11):
        vRow = dict(zip(aHeads, (vSheet.cell(n, i).value for i in range(1, 9))))
        vWant = vExpect[vCode[vRow["Log"]]]
        nWork = sum(vWant.values()) - vWant["Closed"]
        assert {s: vRow[s] for s in ("Passed", "Waiting Retest", "To Fix", "Not Tested", "Closed")} == {s: vWant[s] for s in ("Passed", "Waiting Retest", "To Fix", "Not Tested", "Closed")}
        assert vRow["Total"] == sum(vWant.values()) and vRow["Pass Rate"] == vWant["Passed"] * 100 // nWork / 100
