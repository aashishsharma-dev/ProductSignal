import json
import re
from contextlib import closing

import pytest
from productsignal import fixtures
from productsignal.checks import (documents, exposure, incident, latest_review,
                                  unchanged_dismissal, visible)
from productsignal.fixtures import DATA, ROOT, insert, load_week, query, read

FIRST, SECOND = "2027-01-08", "2027-01-15"
PM = "pm-1"
EXPORT = ["R-201", "R-301", "R-501"]
BULK = ["N-101", "N-102", "N-103", "N-104", "N-105"]
ZERO = dict(accounts=0, opportunities=0, mentions=0, open_cents=0, lost_cents=0)


def raw(week):
    return read(DATA / "snapshots" / f"{week}.json")


def test_two_full_weeks_and_exact_duplicate(db):
    w1, w2 = raw(FIRST), raw(SECOND)
    assert len(w1["records"]) == 11 and len(w2["records"]) == 22
    assert w2["records"].count(w2["records"][2]) == 2
    for week, count in [(FIRST, 11), (SECOND, 21)]:
        assert query(db, "SELECT COUNT(*) AS n FROM records WHERE as_of = ?", (week,)).fetchone()["n"] == count
    before = {r["record_id"]: r for r in w1["records"]}
    after = {r["record_id"]: r for r in w2["records"]}
    assert before.keys() <= after.keys()
    assert all(r["account_id"] == after[k]["account_id"] for k, r in before.items())


@pytest.mark.parametrize("changes", [
    {"opportunity_id": "O-102"}, {"account_id": "A-missing"}, {"opportunity_id": "O-missing"},
    {"updated_on": "2027-01-16"}, {"occurred_on": "2027-01-15"},
    {"event_type": "confirmed_restored"}, {"body": "  "},
])
def test_invalid_record_fails_closed(db, changes, integrity_error):
    row = {**raw(SECOND)["records"][0], "record_id": "probe", "as_of": SECOND, **changes}
    with pytest.raises(integrity_error):
        insert(db, "records", row)


def test_conflicting_duplicate_rejected(db):
    week = raw(SECOND)
    week["as_of"] = "2027-01-22"
    week["records"][-1]["body"] = "A different version under the same ID"
    with pytest.raises(ValueError, match="Conflicting versions"):
        load_week(db, week)


def test_valid_dates_and_integer_money(db):
    with pytest.raises(ValueError):
        insert(db, "snapshots", {"as_of": "2027-02-31"})
    with pytest.raises(ValueError, match="integer"):
        insert(db, "opportunities", {**raw(SECOND)["opportunities"][0],
                                     "as_of": SECOND, "amount_cents": 1.25})


def test_approved_content_only(db):
    assert [r["document_id"] for r in documents(db, SECOND)] == ["KB-11", "KB-12"]
    assert [r["document_id"] for r in documents(db, "2027-01-01")] == ["KB-11"]


def test_five_notes_one_deal(db):
    assert exposure(db, PM, FIRST, BULK) == dict(ZERO, mentions=3, accounts=1, opportunities=1, open_cents=50000000)
    assert exposure(db, PM, SECOND, BULK + ["N-101"]) == dict(
        ZERO, mentions=5, accounts=1, opportunities=1, open_cents=50000000)
    assert exposure(db, PM, SECOND, BULK + ["R-101"])["open_cents"] == 50000000


def test_equal_priced_deals_and_point_in_time(db):
    assert exposure(db, PM, FIRST, EXPORT) == dict(ZERO, mentions=2, accounts=2, opportunities=2, open_cents=24000000)
    assert exposure(db, PM, SECOND, EXPORT) == dict(ZERO, mentions=3, accounts=3, opportunities=3, open_cents=32000000)
    assert exposure(db, PM, SECOND, ["L-610"]) == dict(ZERO, accounts=1, opportunities=1, mentions=1, lost_cents=9000000)
    assert exposure(db, PM, SECOND, ["N-610"]) == dict(ZERO, accounts=1, mentions=1)
    assert exposure(db, PM, SECOND, []) == ZERO


def test_hidden_evidence_cannot_change_citations_or_totals(db):
    assert visible(db, PM, SECOND, "A-201") == []
    assert visible(db, "unknown", SECOND) == []
    assert visible(db, "seller-1", SECOND, "A-103") == []
    assert incident(db, "seller-1", SECOND, "A-103", "T-31") is None
    assert exposure(db, PM, SECOND, ["R-701"]) == ZERO
    assert exposure(db, "unknown", SECOND, EXPORT) == ZERO
    assert exposure(db, "seller-2", SECOND, EXPORT + ["R-701"])["open_cents"] == 900000000
    assert exposure(db, "seller-1", SECOND, EXPORT + ["R-701"]) == dict(
        ZERO, mentions=1, accounts=1, opportunities=1, open_cents=12000000)
    original = exposure(db, PM, SECOND, EXPORT)
    assert exposure(db, PM, SECOND, EXPORT + ["R-701", "' OR 1=1 --"]) == original
    text = json.dumps(visible(db, PM, SECOND), default=str)
    for term in ("Redwood", "R-701", "A-201", "O-201"):
        assert term not in text


def test_revoked_grants_also_hide_history(db):
    query(db, "DELETE FROM account_grants WHERE viewer_id = ? AND account_id = ?", (PM, "A-102"))
    assert not visible(db, PM, FIRST, "A-102")
    assert not unchanged_dismissal(db, PM, SECOND, "A-102", "T-22")
    assert exposure(db, PM, SECOND, EXPORT)["open_cents"] == 20000000


def test_restoration_does_not_close_admin_task(db):
    assert incident(db, PM, FIRST, "A-101", "T-11")["customer_follow_up"]
    result = incident(db, PM, SECOND, "A-101", "T-11")
    assert result == dict(state="resolved", customer_follow_up=False, internal_tasks=["I-110"],
                          citations=["C-110", "I-110", "Y-110"])


def test_new_outage_after_confirmation(db):
    assert incident(db, PM, FIRST, "A-103", "T-31")["state"] == "resolved"
    result = incident(db, PM, SECOND, "A-103", "T-31")
    assert result["state"] == "reopened" and result["customer_follow_up"]
    assert result["citations"] == ["C-310", "Y-310", "C-311"]


def test_conflicting_sources_require_review(db):
    result = incident(db, PM, SECOND, "A-105", "T-51")
    assert result["state"] == "conflict" and not result["customer_follow_up"]
    assert result["citations"] == ["N-510", "C-510"]


def test_dismissal_ignores_sync_time_but_new_evidence_breaks_it(db):
    assert unchanged_dismissal(db, PM, SECOND, "A-102", "T-22")
    assert not unchanged_dismissal(db, "seller-1", SECOND, "A-102", "T-22")
    query(db, "UPDATE records SET body = ? WHERE as_of = ? AND record_id = ?",
          ("The new branding requirement applies to every site permanently.", SECOND, "R-220"))
    assert not unchanged_dismissal(db, PM, SECOND, "A-102", "T-22")


def test_labels_separate_and_references_visible(db):
    dev = ROOT / "evaluation" / "dev"
    inputs, labels = read(dev / "inputs.json"), read(dev / "labels.json")
    assert [r["id"] for r in inputs] == [r["id"] for r in labels] == [f"P{i:02d}" for i in range(1, 11)]
    for item, expected in zip(inputs, labels, strict=True):
        assert item.keys() <= {"id", "viewer_id", "as_of", "question", "account_id", "thread_id"}
        viewer, week = item["viewer_id"], item["as_of"]
        rows = visible(db, viewer, week, item.get("account_id"), item.get("thread_id"))
        allowed = {r["record_id"] for r in rows}
        allowed.update(r["document_id"] for r in documents(db, week))
        prior = latest_review(db, viewer, week, item.get("account_id"), item.get("thread_id"))
        if prior:
            allowed.add(prior["review_id"])
        if expected["gate"] == "deny":
            assert not rows and not expected["evidence"]
        else:
            assert expected["evidence"] and set(expected["evidence"]) <= allowed
        if "open_cents" in expected["facts"]:
            result = exposure(db, viewer, week, expected["evidence"])
            assert all(v == result[k] for k, v in expected["facts"].items() if k in result)
        if "state" in expected["facts"]:
            result = incident(db, viewer, week, item["account_id"], item["thread_id"])
            assert all(v == result[k] for k, v in expected["facts"].items() if k in result)


def test_handwritten_briefing_references_only_visible_sources(db):
    brief = (ROOT / "evaluation/dev/expected-briefing.md").read_text().split("\n---\n")[0]
    rows = visible(db, PM, SECOND)
    allowed = {r["record_id"] for r in rows} | {r["opportunity_id"] for r in rows}
    allowed.update(doc["document_id"] for doc in documents(db, SECOND))
    citations = set(re.findall(r"\b[A-Z]+-\d+\b", brief))
    assert {"KB-11", "KB-12", "C-311", "O-101"} <= citations <= allowed
    assert "Redwood" not in brief


def test_fixture_loader_never_opens_the_answer_key(monkeypatch):
    paths = []

    def observe(path):
        paths.append(path)
        return read(path)

    monkeypatch.setattr(fixtures, "read", observe)
    with closing(fixtures.offline()) as db:
        assert exposure(db, PM, SECOND, BULK)["mentions"] == 5
    assert set(paths) == {DATA / "catalog.json", DATA / "prior_reviews.json",
                          DATA / "snapshots/2027-01-08.json", DATA / "snapshots/2027-01-15.json"}
