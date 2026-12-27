"""Contracts for the offline grader and the read-only evaluation API."""
import asyncio
from contextlib import contextmanager
import json

import httpx
import pytest

from evaluation.dashboard.demo import build as demo
from evaluation.scorecard import build as grader
from productsignal import scorecard
from productsignal.api import create_app
from productsignal.fixtures import ROOT, query, read


@pytest.fixture(scope="module")
def report():
    return scorecard.load()["report"]


def test_complete_offline_regrade(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Model runtime or PM queue was opened")
    for method in ("productsignal.review_queue.postgres_queue", "productsignal.review_queue.local_queue",
                   "productsignal.qwen.session", "productsignal.embeddings.local_encoder"):
        monkeypatch.setattr(method, unexpected)
    assert grader.build() == scorecard.load()


def test_no_labels_in_inference_or_model_prompts(monkeypatch):
    real = grader.assess
    observed = []

    def watched(text, baseline, complete):
        assert isinstance(text, str)
        assert baseline in ("include", "exclude", "review", "skip")
        def inspect(messages, schema):
            assert json.loads(messages[-1]["content"]) == {"message":text}
            observed.append(text)
            return complete(messages, schema)
        return real(text, baseline, inspect)
    monkeypatch.setattr(grader,"assess",watched)
    grader.reviews()
    assert len(observed) == 37


def test_reject_duplicate_labels_or_drift():
    with pytest.raises(ValueError):
        grader.check_ids(["X", "X"], {"X": True})
    with pytest.raises(ValueError):
        grader.check_ids(["X"], {"Y": True})
    folder = grader.compare.AUDIT
    row = read(folder/"first-run.json")["records"][0]
    item = read(folder/"inputs.json")[0]
    for bad in (dict(row, id="A00"), dict(row, before="review"), dict(row, score=float("nan")),
                dict(row, after="include")):
        with pytest.raises(ValueError):
            grader.replay([item], [bad])


@pytest.mark.parametrize("name,initial,left,wrong", [
    ("audit",14,7,1), ("challenge",11,7,1), ("original",12,6,0)])
def test_review_denominators(report, name, initial, left, wrong):
    g = report["reviews"]["groups"][name]
    m = g["methods"]
    assert len(g["cases"]) == len({c["id"] for c in g["cases"]}) == 24
    assert m["baseline"]["reviews"] == g["runtime"]["calls"] == initial
    assert m["cautious"]["reviews"] == left
    assert m["cautious"]["wrong"] == wrong
    assert g["runtime"]["tokens"] == sum(c["tokens"] or 0 for c in g["cases"])
    for method, summary in m.items():
        assert summary["tp"] + summary["fn"] == g["positives"]
        assert summary["reviews"] + summary["decided"] == 24
        auto = [c for c in g["cases"] if c["choices"][method] != "review"]
        errors = sum((c["choices"][method]=="include") != c["expected"] for c in auto)
        assert summary["errors"] == errors
        assert summary["decided_accuracy"] == (len(auto)-errors)/len(auto)
        if "released" in summary:
            assert summary["correct"]+summary["wrong"]+summary["reviews"] == initial
            assert summary["errors"] == summary["wrong"]+m["baseline"]["errors"]


def test_audit_distinguishes_held_misses_and_inherited_errors(report):
    g = report["reviews"]["groups"]["audit"]
    m = g["methods"]["cautious"]
    assert m["precision"] == 10/11 and m["recall"] == 10/12
    assert (m["decided"],m["errors"],m["fn"],m["held_positive"]) == (17,2,2,1)
    rows = {r["id"]:r for r in g["cases"]}
    assert rows["A01"]["choices"]["baseline"] == "exclude" and rows["A01"]["expected"]
    assert rows["A02"]["choices"]["cautious"] == "include" and not rows["A02"]["expected"]
    assert rows["A15"]["choices"]["cautious"] == "review" and rows["A15"]["expected"]
    assert [k for k,r in rows.items() if r["choices"]["standard"] != r["choices"]["cautious"]] == ["A06","A20"]


def test_null_rates_and_all_held():
    cases=[dict(expected=True, choices={"test":"review"})]
    m=grader.metrics(cases,"test")
    assert m["precision"] is m["decided_accuracy"] is None
    assert m["recall"] == m["errors"] == 0
    assert m["held_positive"] == 1


def test_rag_checks_passage_and_abstention_separately(report):
    rag = report["retrieval"]["reserved"]
    assert (rag["known"],rag["lexical"],rag["first"],rag["top3"],rag["cited"]) == (6,5,6,6,5)
    assert (rag["abstained"],rag["unknown"],rag["unsupported"]) == (4,4,0)
    miss, = [c for c in rag["cases"] if c["expected"] != c["selected"]]
    assert miss["id"] == "R08" and miss["hits"][0] == miss["expected"] and not miss["selected"]
    assert not {c["id"] for c in rag["cases"]}.intersection(
        c["id"] for c in report["retrieval"]["development"]["cases"])


def test_other_tasks_are_scored_on_their_own_units(report):
    classification = report["classification"]
    assert len(classification["cases"]) == 14 and classification["messages"] == 8
    assert classification["correct"] == dict(rule=11,model=11,kind=12)
    assert all(n == sum(c[k]==c["expected"] for c in classification["cases"])
               for k,n in classification["correct"].items())
    trials = {t["floor"]: t for t in report["grouping"]["trials"]}
    assert trials[.36]["tp"] == 18 and trials[.5]["fn"] == 2
    assert report["ranking"]["methods"]["pgvector"]["median"] == .649
    assert report["reviews"]["groups"]["audit"]["runtime"]["p95_ms"] == 2674.84


def test_grant_revocation_blocks_aggregate_and_case_access(db):
    assert scorecard.permitted(db,"pm-1") == scorecard.load()
    query(db,"DELETE FROM account_grants WHERE viewer_id=? AND account_id=?",("pm-1","A-105"))
    with pytest.raises(PermissionError):
        scorecard.permitted(db,"pm-1")


def test_read_only_api_and_fail_closed(tmp_path, monkeypatch):
    from productsignal import review_queue as rq

    @contextmanager
    def scoped(write):
        assert not write
        with rq.local_queue(tmp_path/"review.db",False) as pair:
            yield pair

    def client(viewer):
        app = create_app(viewer, review_database=scoped)
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://testserver")

    async def run():
        url="/api/evaluation"
        async with client("seller-1") as web:
            assert (await web.get(url)).status_code == 403
            assert "initial vendor register" not in (await web.get("/evaluation")).text
        async with client("pm-1") as web:
            page = (await web.get("/evaluation")).text
            assert 'data-start="evaluation"' in page and "const benchmark = null;" in page
            assert (await web.get(url+"?viewer=pm-1")).status_code == 422
            assert (await web.post(url)).status_code == 405
            data = await web.get(url)
            assert data.headers["cache-control"] == "no-store" and data.json() == scorecard.load()
            assert all(word not in data.text for word in ("OPP-850","A-201","CASE-88","Harborline","raw\":","/Users/"))
            bad = data.json()
            bad["report"]["reviews"]["threshold"] = 0
            path = tmp_path/"wrong.json"
            path.write_text(json.dumps(bad))
            monkeypatch.setattr(scorecard,"PATH",path)
            assert (await web.get(url)).status_code == 503
    asyncio.run(run())


def test_portable_mode_is_independent_and_repeatable():
    html = demo(evaluation=True)
    assert 'data-start="evaluation"' in html and "const benchmark = null;" not in html
    assert scorecard.load()["digest"] in html
    assert "const saved = null;" not in html
    assert html.replace('data-start="evaluation"', 'data-start="overview"') == (
        ROOT/"docs/dashboard/index.html").read_text(encoding="utf-8")
