"""Cross-source evidence, history, identity and visibility in both storage engines."""
import asyncio
from contextlib import closing
from datetime import date
import json
import os
import shutil
import sqlite3

import httpx
import pytest

from productsignal.api import create_app
from productsignal.embeddings import FOLDER
from productsignal.feedback import EXPORTS, FRIDAY, fixture, inbox, ingest
from productsignal.feedback_groups import preview
from productsignal.fixtures import SQL, query
from productsignal.ingest import connect_local, sync

MONDAY = date(2027, 1, 25)


@pytest.fixture
def empty(db):
    sql = (SQL / "feedback_schema.sql").read_text()
    if isinstance(db, sqlite3.Connection):
        db.executescript(sql)
    else:
        db.execute(sql)
    return db


def test_idempotent_import_and_temporal_visibility(empty):
    assert ingest(empty) == {"inserted": 8, "skipped": 1}
    assert ingest(empty) == {"inserted": 0, "skipped": 9}
    assert not inbox(empty, "pm-1", date(2027, 1, 17))["items"]
    for index in range(5):
        assert inbox(empty, "pm-1", date(2027, 1, 18+index))["records"] == index+1
    friday = inbox(empty, "pm-1")
    assert friday["versions"] == friday["accounts"] == friday["channels"] == friday["records"] == 5
    assert "Correction" not in json.dumps(friday)
    call, case, deal, idea, note = friday["items"]
    assert call["occurred_at"] == "2027-01-18T15:15:00.000000+00:00"
    assert call["body"] == call["history"][0]["raw"]["turns"][1]["text"]
    assert "What would" not in call["body"]
    assert case["voice"] == "Customer" and note["voice"] == "Customer success manager"
    assert deal["voice"] == "Seller" and idea["account_id"] == "A-106"
    assert preview(friday["items"]) == [dict(indices=[0, 1, 3], accounts=3)]
    monday = inbox(empty, "pm-1", MONDAY)
    assert (monday["records"], monday["accounts"], monday["versions"]) == (6, 5, 7)
    assert friday["open_cents"] == monday["open_cents"] == 85_000_000
    assert monday["opportunities"] == 1
    email = monday["items"][-1]
    assert email["account_id"] == deal["account_id"]
    assert email["opportunity_id"] == deal["opportunity_id"]
    assert email["amount_cents"] is None
    updated = monday["items"][1]
    assert updated["history"][0]["body"] == case["body"]
    assert "Correction" in updated["body"]
    assert preview(monday["items"]) == [dict(indices=[2, 3, 5], accounts=2)]
    monday["items"][1]["body"] = "previously unseen text"
    assert preview(monday["items"]) is None


def test_out_of_order_revisions_and_no_double_count_on_stage_change(empty, tmp_path):
    root = shutil.copytree(EXPORTS, tmp_path / "feedback")
    cases = root / "cases.jsonl"
    cases.write_text("\n".join(reversed(cases.read_text().splitlines())))
    deals = root / "opportunities.csv"
    update = deals.read_text().splitlines()[1].replace(
        "2027-01-20T14:00:00Z,open,", "2027-01-25T20:22:00Z,closed_lost,")
    with deals.open("a") as out:
        out.write(update + "\n")
    ingest(empty, root)
    assert inbox(empty, "pm-1")["open_cents"] == 85_000_000
    later = inbox(empty, "pm-1", MONDAY)
    assert "Correction" in later["items"][1]["body"]
    assert later["open_cents"] == 0 and later["opportunities"] == 1


@pytest.mark.parametrize("filename,original,replacement", [
    ("messages.jsonl", "OPP-850", "OPP-UNKNOWN"),
    ("identities.json", '"buyer-55":"A-105"', '"buyer-55":"A-101"'),
    ("meetings.csv", "client-01", "unknown"),
    ("calls.json", '"speaker":"customer"', '"speaker":"seller"'),
    ("opportunities.csv", "850000.00", "850000.001"),
    ("opportunities.csv", "USD", "CAD"),
    ("ideas.json", "09:25:00-05:00", "09:25:00"),
    ("cases.jsonl", "Our AI search", "Other search"),
    ("messages.jsonl", '"sent_at"', '"secret":"disallowed","sent_at"'),
])
def test_invalid_batch_is_atomic(empty, tmp_path, filename, original, replacement):
    path = shutil.copytree(EXPORTS, tmp_path / "feedback") / filename
    assert original in path.read_text()
    path.write_text(path.read_text().replace(original, replacement, 1))
    with pytest.raises(ValueError):
        ingest(empty, path.parent)
    assert not empty.execute("SELECT 1 FROM feedback_items").fetchone()
    assert not empty.execute("SELECT 1 FROM feedback_versions").fetchone()


def test_replay_cannot_replace_prior_account_or_version(empty, tmp_path):
    ingest(empty)
    before = inbox(empty, "pm-1", MONDAY)
    root = shutil.copytree(EXPORTS, tmp_path / "feedback")
    cases = root / "cases.jsonl"
    for changed in ["cust-88", "cust-47"]:
        cases.write_text((EXPORTS / "cases.jsonl").read_text().replace("cust-47", changed)
                         .replace("Our AI search", "A changed report"))
        with pytest.raises(ValueError):
            ingest(empty, root)
        assert inbox(empty, "pm-1", MONDAY) == before


def test_scope_excludes_history_summary_and_groups_after_revocation(empty):
    ingest(empty)
    seller = inbox(empty, "seller-1", MONDAY)
    assert seller["records"] == 2 and seller["versions"] == 3 and not seller["open_cents"]
    assert "OPP-850" not in json.dumps(seller) and "private payroll" not in json.dumps(seller)
    assert inbox(empty, "seller-2")["items"][0]["native_id"] == "CASE-88"
    query(empty, "DELETE FROM account_grants WHERE viewer_id=?", ("seller-1",))
    assert not inbox(empty, "seller-1", MONDAY)["items"]


def test_feedback_api():
    async def run(viewer):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(viewer)),
                                     base_url="http://testserver") as client:
            assert (await client.get("/feedback")).status_code == 200
            res = await client.get("/api/feedback")
            assert res.status_code == 200 and res.headers["cache-control"] == "no-store"
            assert "CASE-88" not in res.text and "Correction" not in res.text
            follow = await client.get("/api/feedback?as_of=2027-01-25")
            if viewer == "pm-1":
                assert len(res.json()["items"]) == 5
                assert "Correction" in follow.text and follow.json()["groups"][0]["accounts"] == 2
            else:
                assert "OPP-850" not in follow.text and "buyer-55" not in follow.text
                assert follow.json()["groups"] == []
            for bad in ["viewer=pm-1", "as_of=bad", "path=other"]:
                assert (await client.get("/api/feedback?"+bad)).status_code == 422
            assert (await client.post("/api/feedback")).status_code == 405
    for viewer in ("pm-1", "seller-1"):
        asyncio.run(run(viewer))


@pytest.mark.skipif(not os.getenv("PS_TEST_SOCKET"), reason="Use the private PostgreSQL test cluster")
def test_alembic_postgres_matches_replay():
    with connect_local(os.environ["PS_TEST_SOCKET"], user="fixture") as db, closing(fixture()) as offline:
        with db.transaction(force_rollback=True):
            sync(db)
            before = db.execute("SELECT * FROM import_log ORDER BY batch_key").fetchall()
            ingest(db)
            assert before == db.execute("SELECT * FROM import_log ORDER BY batch_key").fetchall()
            for viewer in ("pm-1", "seller-1", "seller-2"):
                for day in (FRIDAY, MONDAY):
                    assert inbox(db, viewer, day) == dict(inbox(offline, viewer, day), storage="PostgreSQL")


@pytest.mark.skipif(not (FOLDER / "model.onnx").exists(), reason="Optional local encoder")
def test_live_minilm_matches_offline_groups():
    pytest.importorskip("openvino")
    pytest.importorskip("tokenizers")
    with closing(fixture()) as db:
        for day in (FRIDAY, MONDAY):
            rows = inbox(db, "pm-1", day)["items"]
            assert preview(rows, live=True) == preview(rows)
