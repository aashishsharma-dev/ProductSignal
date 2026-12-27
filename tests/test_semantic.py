import asyncio
from hashlib import sha256
import json

import httpx
import pytest

from evaluation.semantic.run import calibrate, grade
from productsignal.api import create_app
from productsignal.embeddings import FOLDER, TARGET, cosine, local_encoder
from productsignal.excel import excel_signal
from productsignal.fixtures import ROOT, query, read
from productsignal.semantic import DEFAULT_CUT, ModelUnavailable, REFERENCE, compare, score_texts


def absent():
    raise ImportError("Optional runtime unavailable")


def test_pipeline_and_cutoff_leave_decision_unchanged(db):
    before = excel_signal(db, "pm-1")
    base = compare(db, "pm-1", None, encoder=absent)
    assert base["source"] == "replay" and base["elapsed_ms"]["embedding"] is None
    assert base["metrics"]["semantic"] == base["metrics"]["rule"] == before["current"]["metrics"]
    strict = compare(db, "pm-1", None, .55, absent)
    assert strict["metrics"]["semantic"]["open_cents"] == 24000000
    assert strict["metrics"]["rule"]["open_cents"] == 32000000
    assert strict["benchmark"] == base["benchmark"]
    assert excel_signal(db, "pm-1") == before
    assert {r["record_id"] for r in strict["requests"] if r["rule"] != r["semantic"]} == {"R-501"}


def test_seller_scope_before_encoding_and_after_revocation(db):
    calls = []

    class Spy:
        def scores(self, texts):
            calls.append(texts)
            return [.5] * len(texts)

    report = compare(db, "seller-1", "2027-01-08", .5, Spy)
    assert len(calls[0]) == 2 and all(isinstance(t, str) for t in calls[0])
    assert "Northlake" not in json.dumps(report)
    assert all(word not in str(calls) for word in ("campus", "Redwood", "sheet tabs", "R-201"))
    assert report["metrics"]["semantic"]["accounts"] == 1
    assert report["metrics"]["semantic"]["mentions"] == 2
    assert report["metrics"]["semantic"]["open_cents"] == 12000000
    query(db, "DELETE FROM account_grants WHERE viewer_id = ? AND account_id = ?", ("seller-1", "A-102"))
    revoked = compare(db, "seller-1", "2027-01-08", .5, Spy)
    assert not revoked["requests"] and calls[2] == []
    assert not any(revoked["metrics"]["semantic"].values())


def test_replay_is_exact_text_only_and_keeps_scope(db):
    with pytest.raises(ModelUnavailable):
        score_texts(["Previously unseen input"], absent)
    for day, n in [("2027-01-08", 2), ("2027-01-15", 3)]:
        report = compare(db, "pm-1", day, encoder=absent)
        assert report["metrics"]["semantic"]["accounts"] == n
        assert not any(k in json.dumps(report) for k in ("R-701", "O-201", "Redwood", "A-201"))
    assert compare(db, "unknown", None, encoder=absent)["requests"] == []
    assert compare(db, "pm-1", "2027-01-09", encoder=absent) is None


def test_semantic_deal_identity(db):
    db.execute("""INSERT INTO records SELECT as_of, 'new-copy', account_id, opportunity_id,
               thread_id, occurred_on, updated_on, source, event_type, body
               FROM records WHERE as_of='2027-01-15' AND record_id='R-201'""")
    result = compare(db, "pm-1", None, encoder=absent)
    assert result["metrics"]["semantic"] == dict(mentions=4, accounts=3, opportunities=3,
                                                  open_cents=32000000, lost_cents=0)


def test_frozen_scores_and_protocol():
    base = ROOT / "evaluation" / "semantic"
    for line in (base / "frozen.sha256").read_text().splitlines():
        digest, name = line.split()
        assert sha256((base / name).read_bytes()).hexdigest() == digest
    report = read(base / "first-run.json")
    assert report["summary"] == REFERENCE["summary"]
    assert read(base / "protocol.json")["target"] == TARGET
    for split, rows in report["records"].items():
        inputs = read(base / split / "inputs.json")
        assert all(set(r) == {"id", "text"} for r in inputs)
        labels = read(base / split / "labels.json")
        assert [r["id"] for r in rows] == [r["id"] for r in inputs]
        truth = [labels[r["id"]] for r in rows]
        if split == "dev":
            assert calibrate(truth, [r["cosine"] for r in rows]) == DEFAULT_CUT
        assert grade(truth, [r["cosine"] >= DEFAULT_CUT for r in rows]) == report["summary"][split]["semantic"]
        assert grade(truth, [r["rule"] for r in rows]) == report["summary"][split]["rules"]


@pytest.mark.skipif(not (FOLDER / "model.onnx").is_file(), reason="Optional model not installed")
def test_live_model_normalization_and_replay(db):
    pytest.importorskip("openvino")
    pytest.importorskip("tokenizers")
    model = local_encoder()
    vectors = model.encode([TARGET, "A short question", TARGET])
    assert vectors.shape == (3, 384)
    assert cosine(vectors[0], vectors[2]) == pytest.approx(1, abs=1e-5)
    assert cosine(vectors[0], vectors[1]) == cosine(vectors[1], vectors[0])
    live = compare(db, "pm-1", None)
    replay = compare(db, "pm-1", None, encoder=absent)
    assert live["source"] == "local"
    for a, b in zip(live["requests"], replay["requests"], strict=True):
        assert a["score"] == pytest.approx(b["score"], abs=1e-4)


def test_comparison_api():
    async def run():
        transport = httpx.ASGITransport(app=create_app("seller-1"))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            route = "/api/signals/excel-export/compare"
            for bad in ("threshold=-1", "threshold=nan", "threshold=1.01", "viewer=pm-1"):
                assert (await client.get(route+"?"+bad)).status_code == 422
            assert (await client.get(route+"?as_of=2027-01-09")).status_code == 404
            assert (await client.post(route)).status_code == 405
            response = await client.get(route+"?threshold=0.55")
            assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
            assert "Harborline" not in response.text and "Northlake" not in response.text
            assert response.json()["metrics"]["semantic"]["open_cents"] == 12000000
            assert (await client.get("/compare")).status_code == 200
    asyncio.run(run())
