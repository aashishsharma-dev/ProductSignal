from array import array
import asyncio
from contextlib import nullcontext
import json
import os

import httpx
import pytest

from productsignal.api import create_app
from productsignal.embeddings import FOLDER
from productsignal.excel import excel_signal
from productsignal.hybrid import hybrid
from productsignal.ingest import connect_local, sync
from productsignal import vectors


class Spy:
    def __init__(self):
        self.batches = []
        self.target = array('f', [1]+[0]*383)

    def encode(self, texts):
        self.batches.append(texts)
        return [self.target for _ in texts]


@pytest.fixture
def pg():
    if not os.getenv("PS_TEST_SOCKET"):
        pytest.skip("Run ./scripts/test-postgres.sh")
    with connect_local(os.environ["PS_TEST_SOCKET"],user="fixture") as db:
        with db.transaction(force_rollback=True):
            sync(db)
            yield db


def test_refresh_and_retry_do_not_repeat_text(pg):
    spy = Spy()
    first = vectors.prepare(pg,"pm-1",lambda:spy)
    assert first["requests"] == [
        dict(day="2027-01-08",created=3,reused=0),
        dict(day="2027-01-15",created=2,reused=3)]
    assert first["queries_created"]==len(vectors.TOPICS)
    assert [len(b) for b in spy.batches[-2:]] == [3,2]
    assert "Redwood" not in str(spy.batches)
    retry = vectors.prepare(pg,"pm-1",lambda:pytest.fail("Warm refresh started a model"))
    assert retry["queries_created"]==0 and sum(r["created"] for r in retry["requests"])==0
    before = vectors.prepare(pg,"pm-1",lambda:spy,model="next-model")
    assert sum(r["created"] for r in before["requests"])==5
    assert pg.execute("SELECT count(*) AS n FROM request_vectors").fetchone()["n"]==10
    assert pg.execute("SELECT DISTINCT vector_dims(embedding) AS n FROM request_vectors").fetchall()==[{"n":384}]


def test_content_change_cannot_reuse_old_embedding(pg):
    spy = Spy()
    vectors.prepare(pg,"pm-1",lambda:spy)
    pg.execute("UPDATE records SET body='Revised requirement' WHERE as_of='2027-01-15' AND record_id='R-201'")
    with pytest.raises(vectors.Incomplete):
        vectors.lookup(pg,"pm-1","2027-01-15")
    assert len(vectors.lookup(pg,"pm-1","2027-01-08"))==3
    result = vectors.prepare(pg,"pm-1",lambda:spy)
    assert result["requests"][1]["created"]==1 and spy.batches[-1]==["Revised requirement"]
    with pytest.raises(vectors.Incomplete):
        vectors.lookup(pg,"pm-1","2027-01-15",model="wrong-model")
    pg.execute("DELETE FROM query_vectors")
    with pytest.raises(vectors.Incomplete):
        vectors.lookup(pg,"pm-1","2027-01-15")


def test_scope_before_storage_search_and_after_revocation(pg):
    spy = Spy()
    vectors.prepare(pg,"seller-1",lambda:spy)
    assert "sheet tabs" not in str(spy.batches) and "Office Open XML" not in str(spy.batches)
    assert {r["account_id"] for r in pg.execute("SELECT account_id FROM request_vectors")}=={"A-101","A-102"}
    vectors.prepare(pg,"pm-1",lambda:spy)
    vectors.prepare(pg,"seller-2",lambda:spy)
    result=vectors.search(pg,"seller-1",None,"excel",.42)
    assert {r["account_id"] for r in result["requests"]}=={"A-101","A-102"}
    assert "R-701" not in json.dumps(result)
    pg.execute("DELETE FROM account_grants WHERE viewer_id='seller-1'")
    cleared = vectors.search(pg,"seller-1",None,"excel",.42)
    assert not cleared["requests"] and not any(cleared["pgvector"]["metrics"].values())


def test_storage_reuses_text_but_preserves_mentions_and_deal_identity(pg):
    spy = Spy()
    vectors.prepare(pg,"pm-1",lambda:spy)
    pg.execute("""INSERT INTO records SELECT as_of,'copy',account_id,opportunity_id,thread_id,
                occurred_on,updated_on,source,event_type,body FROM records
                WHERE as_of='2027-01-15' AND record_id='R-201'""")
    vectors.prepare(pg,"pm-1",lambda:pytest.fail("Duplicate embedding"))
    result=vectors.search(pg,"pm-1",None,"excel",.42,encoder=lambda:pytest.fail("Unexpected inference"))
    # Spy returns identical unit vectors, so all records tie and sort by source ID.
    assert result["pgvector"]["ids"]==sorted(["copy","R-201","R-301","R-501","R-101","R-220"])
    assert result["pgvector"]["metrics"]==dict(mentions=6,accounts=4,opportunities=4,
                                                open_cents=82000000,lost_cents=0)


def test_failed_refresh_rolls_back(pg):
    spy = Spy()
    spy.target=array("f",[1.,0.])
    import psycopg
    with pytest.raises(psycopg.Error):
        vectors.prepare(pg,"pm-1",lambda:spy)
    assert not pg.execute("SELECT 1 FROM request_vectors").fetchone()
    assert not pg.execute("SELECT 1 FROM query_vectors").fetchone()


@pytest.mark.skipif(not (FOLDER/"model.onnx").is_file(),reason="Requires local MiniLM")
def test_pgvector_live_matches_python_on_every_topic(pg):
    pytest.importorskip("openvino")
    pytest.importorskip("tokenizers")
    before=excel_signal(pg,"pm-1")
    vectors.prepare(pg,"pm-1")
    for topic in vectors.TOPICS:
        for day in ["2027-01-08","2027-01-15"]:
            result=vectors.search(pg,"pm-1",day,topic,.42,True)
            assert result["pgvector"]["ids"]==result["python"]["ids"]
            assert result["pgvector"]["metrics"]==result["python"]["metrics"]
            assert all(abs(row["score"]-row["python_score"])<2e-6 for row in result["requests"])
            assert result["pgvector"]["encoded"]==0
    strict=vectors.search(pg,"pm-1",None,"excel",.55)
    assert strict["pgvector"]["metrics"]["open_cents"]==24000000
    report=hybrid(pg,"pm-1")
    assert report["source"]=="pgvector" and report["metrics"]["validated"]==before["current"]["metrics"]
    assert excel_signal(pg,"pm-1")==before


def test_api_pg_contract(pg):
    async def run():
        app=create_app("seller-1",lambda:nullcontext(pg))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://testserver") as client:
            route="/api/vectors/search"
            assert (await client.get(route)).status_code==503
            vectors.prepare(pg,"pm-1",Spy)
            r=await client.get(route+"?topic=security")
            assert r.status_code==200 and r.headers["cache-control"]=="no-store"
            assert "Harborline" not in r.text and "Northlake" not in r.text and "embedding" not in r.text
            assert r.json()["python"] is None
            for bad in ("threshold=nan","threshold=-1","topic=invalid","viewer=pm-1"):
                assert (await client.get(route+"?"+bad)).status_code==422
            assert (await client.get(route+"?as_of=2027-01-09")).status_code==404
            assert (await client.post(route)).status_code==405
    asyncio.run(run())


def test_fixture_mode_reports_no_pgvector():
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()),
                                     base_url="http://testserver") as client:
            assert (await client.get("/api/vectors/search")).status_code==503
            assert (await client.get("/api/signals/excel-export/hybrid")).status_code==200
    asyncio.run(run())
