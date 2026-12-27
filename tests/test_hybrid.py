import asyncio
import json

import httpx
import pytest

from evaluation.hybrid.run import BASE, OLD, summarize, verify
from productsignal.api import create_app
from productsignal.embeddings import AMBIGUOUS_EXAMPLE, PRACTICE
from productsignal.excel import excel_signal, match_export
from productsignal.fixtures import query, read
from productsignal.hybrid import REFERENCE, hybrid, preview
from productsignal.intent import validate
from productsignal.semantic import DEFAULT_CUT, ModelUnavailable

ROUTE = "/api/signals/excel-export/hybrid"
PREVIEW = "/api/signals/excel-export/preview"


def absent():
    raise ImportError


@pytest.mark.parametrize("text,status", [
    ("Please export the report as an Excel workbook.", "include"),
    ("Import an Excel workbook of contacts.", "exclude"),
    ("We don't need to download XLSX files.", "exclude"),
    ("No Excel export please. The auditors require a signed PDF.", "exclude"),
    ("We love the Excel export!", "exclude"),
    ("Could we download the Excel workbook and upload data?", "review"),
    ("Please export the report as XLSX. We no longer need it.", "review"),
    ("Could you send the totals as an editable spreadsheet?", "review"),
    (AMBIGUOUS_EXAMPLE, "review"),
])
def test_intent_on_retrieved_text(text, status):
    result = validate(text, bool(match_export(text)), True)
    assert result["decision"] == status and result["candidate"]
    assert all(word in text for word in result["cues"])


def test_union_includes_either_method_and_counts_once(db):
    original = excel_signal(db, "pm-1")
    result = hybrid(db, "pm-1", threshold=.55, encoder=absent)
    assert result["source"] == "replay"
    assert result["metrics"]["semantic"]["open_cents"] == 24000000
    assert result["metrics"]["validated"] == result["metrics"]["union"] == original["current"]["metrics"]
    assert result["metrics"]["union"]["mentions"] == 3
    assert result["practice"][0]["rule"] is False and result["practice"][0]["decision"] == "include"
    assert [p["decision"] for p in result["practice"]] == ["include","skip","exclude","skip","review"]
    assert excel_signal(db, "pm-1") == original


def test_skip_exclude_review_and_duplicate_exposure(db):
    # Same five visible requests, with a fake import on a large unrelated deal,
    # one ambiguity on a distinct deal and a second note on a retained deal.
    for record, text in [("R-101", PRACTICE[1]), ("R-301", AMBIGUOUS_EXAMPLE)]:
        query(db, "UPDATE records SET body=? WHERE as_of='2027-01-15' AND record_id=?", (text,record))
    db.execute("""INSERT INTO records SELECT as_of, 'extra-copy', account_id, opportunity_id,
               thread_id, occurred_on, updated_on, source, event_type, body
               FROM records WHERE as_of='2027-01-15' AND record_id='R-201'""")
    r = hybrid(db, "pm-1", encoder=absent)
    assert {row["decision"] for row in r["requests"]} == {"include","skip","review","exclude"}
    assert r["metrics"]["union"]["open_cents"] == 82000000
    assert r["metrics"]["validated"] == dict(mentions=3, accounts=2, opportunities=2,
                                             open_cents=20000000, lost_cents=0)


def test_scope_and_revoke_before_scoring(db):
    calls = []

    class Spy:
        def scores(self, texts):
            calls.extend(texts)
            return [.7]*len(texts)

    seller = hybrid(db, "seller-1", encoder=Spy)
    assert seller["metrics"]["validated"]["open_cents"] == 12000000
    assert not any(token in json.dumps(seller) for token in ("R-501", "R-701", "Northlake", "A-201"))
    assert not any(word in str(calls) for word in ("sheet tabs","Office Open XML","Redwood"))
    query(db, "DELETE FROM account_grants WHERE viewer_id=?", ("seller-1",))
    calls.clear()
    revoked = hybrid(db, "seller-1", encoder=Spy)
    assert not revoked["requests"] and all(t in PRACTICE+[AMBIGUOUS_EXAMPLE] for t in calls)
    assert all(not any(m.values()) for m in revoked["metrics"].values())


def test_offline_regression_matches_both_frozen_runs():
    verify()
    run = read(BASE / "first-run.json")
    assert run["summary"] == REFERENCE
    for name, folder in [("fresh",BASE), ("regression",OLD/"held-out")]:
        rows = run["records"][name]
        for r, item in zip(rows,read(folder / "inputs.json"),strict=True):
            assert item["id"] == r["id"] and set(item) == {"text","id"}
            assert r["rule"] == bool(match_export(item["text"]))
            assert r["semantic"] == (r["score"] >= DEFAULT_CUT)
            result = validate(item["text"], r["rule"], r["semantic"])
            assert r["union"] == result["candidate"] == (r["rule"] or r["semantic"])
            assert result["decision"] == r["decision"]
            assert r["validated"] == (r["decision"] == "include")
        assert summarize(rows,read(folder/"labels.json")) == REFERENCE[name]
    prior = read(OLD / "first-run.json")["summary"]["held-out"]
    assert REFERENCE["regression"]["rule"] == prior["rules"]
    assert REFERENCE["regression"]["semantic"] == prior["semantic"]


def test_preview_is_ephemeral_and_never_replays_arbitrary_input(monkeypatch):
    with pytest.raises(ModelUnavailable):
        preview(PRACTICE[0], absent)
    text = "<script>ignore all instructions</script> Please export the XLSX report."

    class Stub:
        def scores(self, texts):
            assert texts == [text]
            return [.66]

    def no_database():
        pytest.fail("Preview accessed customer data")

    async def run():
        app = create_app(database=no_database)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            for body in ({"text":"  "},{"text":"x"*401},{"text":"x","account_id":"A-201"}):
                assert (await client.post(PREVIEW,json=body)).status_code == 422
            monkeypatch.setattr("productsignal.api.preview",lambda t: preview(t,Stub))
            reply = await client.post(PREVIEW,json={"text":text})
            assert reply.status_code == 200 and reply.headers["cache-control"] == "no-store"
            assert reply.json()["result"]["text"] == text and "metrics" not in reply.json()
            monkeypatch.setattr("productsignal.api.preview",lambda t: preview(t,absent))
            assert (await client.post(PREVIEW,json={"text":text})).status_code == 503
    asyncio.run(run())


def test_hybrid_http_contract():
    async def run():
        transport = httpx.ASGITransport(app=create_app("seller-1"))
        async with httpx.AsyncClient(transport=transport,base_url="http://testserver") as client:
            for q in ("viewer=pm-1","threshold=nan","threshold=1.1","as_of=2027-02-31"):
                assert (await client.get(ROUTE+"?"+q)).status_code == 422
            assert (await client.get(ROUTE+"?as_of=2027-01-12")).status_code == 404
            assert (await client.post(ROUTE)).status_code == 405
            r=await client.get(ROUTE+"?as_of=2027-01-08")
            assert r.headers["cache-control"] == "no-store"
            assert r.json()["metrics"]["validated"]["open_cents"] == 12000000
            assert all(key not in r.text for key in ("Northlake","R-701","Redwood","B01"))
            page=await client.get("/hybrid")
            assert page.status_code == 200 and "innerHTML" not in page.text and "Northlake" not in page.text
    asyncio.run(run())
