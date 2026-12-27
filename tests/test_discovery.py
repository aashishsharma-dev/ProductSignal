"""Discovery must be reproducible, permission scoped and isolated from weekly signals."""
import asyncio
from contextlib import closing
import json
import os

import httpx
import pytest

from evaluation.discovery.run import HERE, run
from productsignal import vectors
from productsignal.api import create_app
from productsignal.discovery import cluster, discover, representative, scores, source_rows
from productsignal.embeddings import FOLDER
from productsignal.excel import excel_signal
from productsignal.fixtures import SAMPLE_DAY, offline, read, load_samples
from productsignal.ingest import connect_local, sync


def test_complete_link_blocks_chaining_and_breaks_ties_by_id():
    links = {("a","b"): .8, ("a","c"): .2, ("b","c"): .8}
    for ids in ["abc", "cba"]:
        assert cluster(ids, links, .8) == [("a","b"), ("c",)]
        assert cluster(ids, links, .2) == [("a","b","c")]
        assert representative(ids, links) == "b"
    assert cluster([], {}) == []
    assert cluster(["one"], {}) == [("one",)]


def test_replay_and_frozen_comparison():
    assert run() == read(HERE / "first-run.json")
    with closing(offline(expanded=True)) as db:
        original = discover(db, "pm-1", expanded=False)
        assert original["requests"] == 5 and original["comparisons"] == 10
        assert original["signals"][0]["metrics"]["mentions"] == 3
        r = discover(db, "pm-1")
        assert (r["requests"], r["comparisons"], len(r["signals"])) == (21,210,4)
        groups = {g["representative"]:g for g in r["signals"]}
        assert groups["D01"]["metrics"] == dict(
            accounts=3, mentions=4, opportunities=3, open_cents=32000000, lost_cents=0)
        assert groups["D10"]["metrics"]["lost_cents"] == 9000000
        assert groups["D10"]["metrics"]["open_cents"] == 62000000
        assert groups["D02"]["metrics"]["opportunities"] == 2
        assert r["below_minimum"][0]["metrics"]["accounts"] == 1
        assert r["below_minimum"][0]["metrics"]["open_cents"] == 50000000
        assert len(discover(db, "pm-1", minimum=4)["signals"]) == 0
        assert len(discover(db, "pm-1", floor=.50)["signals"]) == 3
        for group in r["signals"] + r["below_minimum"]:
            assert group["weakest"] == min(link["score"] for link in group["links"]) >= .36
            assert group["excerpt"] in [x["body"] for x in group["evidence"]]
        flagged = [x["record_id"] for x in groups["R-201"]["evidence"]
                   if x["export_check"]["decision"] == "exclude"]
        assert flagged == ["D15"]


def test_fixture_scope_and_stale_text():
    with closing(offline(expanded=True)) as db:
        assert discover(db, "missing")["requests"] == 0
        assert discover(db, "seller-2")["requests"] == 2
        seller = discover(db, "seller-1")
        assert not seller["signals"] and seller["comparisons"] == 45
        assert "Northlake" not in json.dumps(seller)
        rows = source_rows(db, "pm-1", SAMPLE_DAY, True)
        rows["D01"]["body"] = "new customer text"
        with pytest.raises(vectors.Incomplete):
            scores(db, "pm-1", SAMPLE_DAY, True, rows)


def test_api_inputs_and_no_hidden_evidence():
    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()),
                                     base_url="http://testserver") as client:
            assert (await client.get("/discovery")).status_code == 200
            path = "/api/discovery"
            response = await client.get(path)
            assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
            assert response.json()["source"] == "replay"
            for value in ("D17","R-701","A-201","900000000","embedding"):
                assert value not in response.text
            for bad in ("viewer=seller-2", "minimum=1", "floor=nan", "floor=1.1", "as_of=2027-01-08"):
                assert (await client.get(path+"?"+bad)).status_code == 422
            assert (await client.get(path+"?as_of=2027-01-09")).status_code == 404
            week = await client.get(path+"?as_of=2027-01-08&expanded=false")
            assert week.json()["requests"] == 3
            assert (await client.post(path)).status_code == 405
    asyncio.run(exercise())


@pytest.mark.skipif(not os.getenv("PS_TEST_SOCKET"), reason="Run ./scripts/test-postgres.sh")
@pytest.mark.skipif(not (FOLDER/"model.onnx").is_file(), reason="Requires MiniLM")
def test_real_pgvector_and_replay_agree_after_refresh_and_revocation():
    pytest.importorskip("openvino")
    pytest.importorskip("tokenizers")
    with connect_local(os.environ["PS_TEST_SOCKET"], user="fixture") as db, closing(offline(expanded=True)) as replay:
        with db.transaction(force_rollback=True):
            sync(db)
            before = excel_signal(db, "pm-1")
            load_samples(db)
            load_samples(db)
            vectors.prepare(db, "pm-1")
            with pytest.raises(vectors.Incomplete):
                discover(db, "pm-1")
            for viewer in ["pm-1", "seller-2", "seller-1"]:
                vectors.prepare(db, viewer, expanded=True)
                for expanded in (False, True):
                    live = discover(db, viewer, expanded=expanded)
                    expected = discover(replay, viewer, expanded=expanded)
                    assert live == dict(expected, source="pgvector")
            assert excel_signal(db, "pm-1") == before
            db.execute("DELETE FROM account_grants WHERE viewer_id='pm-1' AND account_id='A-105'")
            scoped = discover(db, "pm-1")
            assert "Harborline" not in json.dumps(scoped)
            assert len(scoped["signals"]) == 1
            db.execute("UPDATE discovery_samples SET body='New content' WHERE record_id='D01'")
            with pytest.raises(vectors.Incomplete):
                discover(db, "pm-1")
