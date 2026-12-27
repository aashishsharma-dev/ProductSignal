"""Prediction first. Only the assertion code is allowed to read the dev label."""
import asyncio
import json

import httpx
import pytest

from productsignal.api import create_app
from productsignal.excel import excel_signal, match_export
from productsignal.fixtures import ROOT, insert, query, read

JAN8, JAN15 = "2027-01-08", "2027-01-15"
ROUTE = "/api/signals/excel-export"


@pytest.mark.parametrize("text", [
    "Can we EXPORT TO EXCEL?", "Allow an XLSX download.",
    "Send the report as a native Excel workbook.",
    "Please export an Office Open XML spreadsheet.",
    "Please add an Excel export.",
])
def test_recognizes_delivery_language(text):
    assert match_export(text)


@pytest.mark.parametrize("text", [
    "We upload an .xlsx file.", "Please import an Excel workbook.",
    "Can we download CSV and open it in Excel?",
    "Do not export to Excel.", "We don’t need the XLSX download.",
    "Our analysts prefer Excel workbooks.", "Download the invoice. I use Excel workbooks.",
    "Please export to xlsxbackup.", "Can I export a spreadsheet?",
])
def test_withholds_ambiguous_or_unrelated_requests(text):
    assert match_export(text) is None


def test_p02_end_to_end_against_frozen_development_case(db):
    report = excel_signal(db, "pm-1")
    labels = read(ROOT / "evaluation/dev/labels.json")
    expected = next(item for item in labels if item["id"] == "P02")
    metrics = report["current"]["metrics"]
    old = report["previous"]["metrics"]
    assert {**metrics, "prior_accounts": old["accounts"],
            "prior_open_cents": old["open_cents"]} == expected["facts"]
    assert report["change"] == dict(mentions=1, accounts=1, opportunities=1,
                                     open_cents=8000000, lost_cents=0)
    assert report["recommendation"]["evidence_ids"] == expected["evidence"]
    for field in ("category", "action"):
        assert report["recommendation"][field] == expected[field]
    assert [item["account_name"] for item in report["current"]["evidence"]] == [
        "Springfield Transit Authority", "Northlake University", "Harborline Foods"]
    assert [d["amount_cents"] for d in report["current"]["deals"]] == [12000000, 12000000, 8000000]
    assert report["guidance"]["document_id"] == "KB-12"
    assert "KB-13" not in json.dumps(report)


def test_more_mentions_do_not_add_deals_or_trigger_discovery(db):
    insert(db, "records", dict(as_of=JAN8, record_id="test-extra", account_id="A-102",
           opportunity_id="O-102", thread_id="T-20", occurred_on=JAN8, updated_on=JAN8,
           source="request", event_type="comment", body="We still need an XLSX download."))
    report = excel_signal(db, "pm-1", JAN8)
    assert report["current"]["metrics"] == dict(mentions=3, accounts=2, opportunities=2,
                                                 open_cents=24000000, lost_cents=0)
    assert len(report["current"]["deals"]) == 2
    assert report["recommendation"]["action"] == "monitor"


def test_unlinked_and_lost_deals(db):
    query(db, "UPDATE records SET opportunity_id = NULL WHERE record_id = ? AND as_of = ?", ("R-501", JAN15))
    query(db, "UPDATE opportunities SET stage = 'closed_lost' WHERE opportunity_id = ? AND as_of = ?",
          ("O-103", JAN15))
    result = excel_signal(db, "pm-1")
    assert result["current"]["metrics"] == dict(mentions=3, accounts=3, opportunities=2,
                                                open_cents=12000000, lost_cents=12000000)
    assert result["previous"]["metrics"]["open_cents"] == 24000000


@pytest.mark.parametrize("statement", [
    "UPDATE documents SET status='draft' WHERE document_id='KB-12'",
    "UPDATE documents SET published_on='2027-02-01' WHERE document_id='KB-12'",
    "UPDATE documents SET body='Workbooks now supported.' WHERE document_id='KB-12'",
    "UPDATE documents SET status='approved' WHERE document_id='KB-13'",
])
def test_without_verified_guidance_do_not_claim_gap(db, statement):
    db.execute(statement)
    result = excel_signal(db, "pm-1")
    assert result["guidance"] is None
    assert result["recommendation"]["action"] == "verify_capability"
    assert result["recommendation"]["category"] == "insufficient_evidence"


def test_revocation_applies_to_both_dates(db):
    query(db, "DELETE FROM account_grants WHERE viewer_id = ? AND account_id = ?", ("pm-1", "A-102"))
    report = excel_signal(db, "pm-1")
    assert report["current"]["metrics"]["open_cents"] == 20000000
    assert report["previous"]["metrics"]["open_cents"] == 12000000
    assert "R-201" not in json.dumps(report)
    assert report["recommendation"]["action"] == "monitor"


def test_empty_scope_has_no_citations(db):
    result = excel_signal(db, "no-grant")
    assert not result["current"]["evidence"] and not result["previous"]["evidence"]
    assert not any(result["current"]["metrics"].values())
    assert not result["recommendation"]["evidence_ids"]
    assert result["recommendation"]["action"] == "no_action"


def request(path=ROUTE, viewer="pm-1", method="GET"):
    async def call():
        transport = httpx.ASGITransport(app=create_app(viewer))
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path)
    return asyncio.run(call())


def test_http_contract_and_source_isolation():
    reply = request()
    assert reply.status_code == 200 and reply.headers["cache-control"] == "no-store"
    assert reply.json()["current"]["metrics"]["open_cents"] == 32000000
    assert not any(token in reply.text for token in ("R-701", "O-201", "Project Redwood", "A-201"))
    first = request(ROUTE + "?as_of=2027-01-08").json()
    assert first["previous"] is first["change"] is None
    assert first["current"]["metrics"]["open_cents"] == 24000000
    assert request("/openapi.json").json()["paths"][ROUTE]["get"]["parameters"][0]["name"] == "as_of"


def test_server_selects_identity_and_rejects_scope_override():
    seller = request(viewer="seller-1")
    assert seller.json()["current"]["metrics"]["open_cents"] == 12000000
    assert "Harborline" not in seller.text and "Northlake" not in seller.text
    assert request(ROUTE + "?viewer=pm-1", "seller-1").status_code == 422
    other = request(viewer="seller-2").json()
    assert [r["record_id"] for r in other["current"]["evidence"]] == ["R-701"]
    assert other["recommendation"]["action"] == "monitor"


def test_invalid_date_missing_snapshot_and_write():
    assert request(ROUTE + "?as_of=2027-02-31").status_code == 422
    assert request(ROUTE + "?as_of=2027-01-09").status_code == 404
    assert request(method="POST").status_code == 405


def test_walkthrough_uses_live_endpoint_without_embedding_customer_data():
    page = request("/", "seller-1")
    assert page.status_code == 200
    assert ROUTE in page.text and "const snapshots = null;" in page.text
    assert "Harborline" not in page.text and "Redwood" not in page.text
