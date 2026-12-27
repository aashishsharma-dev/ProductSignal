"""Dashboard integration checks on isolated synthetic data."""
import asyncio
import json
import os

import httpx
import pytest

from evaluation.briefing.record import example
from evaluation.dashboard.demo import build as portable
from productsignal import dashboard, feedback, review_queue as review
from productsignal.api import create_app
from productsignal.fixtures import DATA, ROOT, query
from productsignal.ingest import connect_local, sync

PM = "pm-1"
JAN, QUIET, FEB = review.WEEKS


@pytest.fixture
def pair(tmp_path):
    if os.getenv("PS_TEST_SOCKET"):
        with connect_local(os.environ["PS_TEST_SOCKET"], user="fixture") as db:
            with db.transaction(force_rollback=True):
                sync(db)
                feedback.ingest(db)
                feedback.followup(db)
                feedback.followup(db, DATA / "review/weeks.json")
                yield db, db
    else:
        with review.local_queue(tmp_path / "dashboard.db", True) as dbs:
            yield dbs


def reviewed(pair):
    example(pair, "split", "workbooks", JAN, "IDEA-26", "Excel inventory imports")
    example(pair, "dismiss", "workbooks", JAN)
    example(pair, "correct", "search", FEB, "OPP-850", "blocker")


def topic(d, key):
    return next(s for s in d["signals"] if s["id"] == key)


def test_weekly_reconciliation_and_time_boundaries(pair):
    reviewed(pair)
    events = "SELECT * FROM signal_review_events ORDER BY created_at"
    before = query(pair[1], events).fetchall()
    first, quiet, current = [dashboard.build(*pair, PM, day) for day in review.WEEKS]
    assert query(pair[1], events).fetchall() == before
    assert first["previous"] is first["movement"] is None
    assert quiet["totals"]["agenda"] == 0
    assert quiet["movement"] == dict(added=0, returned=0, removed=0)
    for report in (first, quiet):
        assert not any(s["id"] == "workbooks" for s in report["signals"])
        assert "CALL-09" not in json.dumps(report)
    assert current["previous"] == dashboard.summary(quiet)
    assert current["previous"]["mentions"] == 9
    assert current["movement"] == dict(added=3, returned=2, removed=0)
    assert current["totals"]["mentions"] == sum(current["channels"].values()) == 14
    assert current["channels"] == dict(sales_call=3, support=3, portal=3, success=2, email=2, salesforce=1)
    assert current["totals"]["accounts"] == 5
    assert current["totals"]["agenda"] == 3
    assert current["totals"]["reopened"] == 1
    x = topic(current, "workbooks")
    assert x["change"] == "reopened" and x["prior"] == {"accounts": 2, "mentions": 2}
    assert x["accounts"] == 3 and x["evidence"][0]["native_id"] == "CALL-09"
    assert x["evidence"][0]["new_account"]
    assert len(x["decisions"]) == 2 and "reason" not in x["decisions"][0]


def test_single_deal_trace_and_document_scope(pair):
    reviewed(pair)
    jan = dashboard.build(*pair, PM, JAN)
    feb = dashboard.build(*pair, PM, FEB)
    totals = feb["totals"]
    assert sum(s["open_cents"] for s in feb["signals"]) == 170_000_000
    assert totals["open_cents"] == 85_000_000
    deal, = totals["deals"]
    assert deal["opportunity_id"] == "OPP-850" and set(deal["signals"]) == {"search","retention"}
    assert topic(feb,"search")["guidance"]["source"] is None
    assert topic(feb,"search")["guidance"]["action"] == "review"
    assert topic(feb,"workbooks")["guidance"]["action"] == "limitation"
    assert "30 days" in topic(jan,"retention")["guidance"]["answer"]
    assert "60 days" in topic(feb,"retention")["guidance"]["answer"]
    for s in feb["signals"]:
        if s["guidance"] and s["guidance"]["source"]:
            assert s["guidance"]["answer"] in s["guidance"]["passage"]["text"]
        if s["draft"]:
            assert s["draft"]["citation"] in {r["id"] for r in s["evidence"]}


def test_no_export_claim_for_mixed_or_unmapped_groups(pair):
    raw = dashboard.build(*pair, PM, JAN)
    mixed = topic(raw, "workbooks")
    assert mixed["mixed"] and mixed["guidance"] is None
    example(pair,"split","workbooks",JAN,"IDEA-26","Excel report exports")
    clean = dashboard.build(*pair, PM, JAN)
    split = next(s for s in clean["signals"] if s["id"].startswith("split-"))
    assert split["guidance"] is None
    assert topic(clean,"workbooks")["guidance"]["topic"] == "export"


def test_decisions_change_view_and_visibility_revocation_is_retroactive(pair):
    reviewed(pair)
    example(pair, "assign", "retention", FEB, value="Support")
    result = dashboard.build(*pair, PM, FEB)
    assert result["totals"]["follow_up"] == 1
    assert topic(result, "retention")["owner"] == "Support"
    if pair[0] is not pair[1]:
        pair[0].execute("PRAGMA query_only = OFF")
    query(pair[0], "DELETE FROM account_grants WHERE account_id=? AND viewer_id=?", ("A-105", PM))
    scoped = dashboard.build(*pair, PM, FEB)
    assert scoped["totals"]["open_cents"] == scoped["previous"]["open_cents"] == 0
    assert not scoped["totals"]["deals"]
    assert all(not s["decisions"] for s in scoped["signals"])
    assert all(k not in json.dumps(scoped) for k in ("Harborline", "OPP-850", "MSG-25", "A-201", "CASE-88"))


def test_dashboard_http_contract(tmp_path):
    def client(viewer):
        app = create_app(viewer, review_database=lambda write:review.local_queue(tmp_path/"web.db",write))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")

    async def check():
        url = "/api/dashboard"
        async with client(PM) as web:
            page = (await web.get("/dashboard")).text
            assert page == (await web.get("/")).text
            assert url in page and "Harborline" not in page and "const saved = null;" in page
            assert "excel-export" in (await web.get("/weekly")).text
            latest = await web.get(url)
            assert latest.headers["cache-control"] == "no-store"
            assert latest.json()["as_of"] == FEB
            first = await web.get(url+"?as_of="+JAN)
            assert first.json()["previous"] is None
            for param in ("as_of=2028-01-01","viewer=seller-1","live=true"):
                assert (await web.get(url+"?"+param)).status_code == 422
            assert (await web.post(url, json={})).status_code == 405
        async with client("seller-1") as web:
            assert (await web.get(url)).status_code == 403
            assert "excel-export" in (await web.get("/")).text

    asyncio.run(check())


def test_offline_demo_is_reproducible_without_saved_state():
    html = portable()
    assert html == (ROOT/"docs/dashboard/index.html").read_text(encoding="utf-8")
    assert "const saved = null;" not in html
    assert "Synthetic briefing exercise" not in html
    assert "/Users/" not in html and "127.0.0.1" not in html
