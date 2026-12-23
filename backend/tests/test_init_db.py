# init_db harus aman dijalankan berulang kali: data & index yang sudah ada tidak berubah
import mongomock

from scripts.init_db import setup_collections


def test_init_db_twice_keeps_data_and_indexes():
    vDb = mongomock.MongoClient()["DVMYDFM"]
    assert setup_collections(vDb)
    vDb["MYDFMESH_MSTSEQS"].update_one({"VSEQNM": "SE_MSTUSERS"}, {"$set": {"ISEQVAL": 7}})
    aIndexes = set(vDb["MYDFMESH_MSTUSERS"].index_information())
    assert setup_collections(vDb)
    assert vDb["MYDFMESH_MSTSEQS"].find_one({"VSEQNM": "SE_MSTUSERS"})["ISEQVAL"] == 7
    assert set(vDb["MYDFMESH_MSTUSERS"].index_information()) == aIndexes
    assert {"MFMUSER_PK", "MFMUSER_UK_1", "MFMUSER_UK_2"} <= aIndexes
