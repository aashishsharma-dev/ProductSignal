"""Shared reporting checks and imports in the disposable PostgreSQL test cluster."""
import os

import pytest

from productsignal.fixtures import DATA, query, read
from productsignal.review import display, weekly_changes


def test_pm_sees_business_changes_separately_from_sync(db):
    result = weekly_changes(db, "pm-1")
    assert (result["prior"], result["current"]) == ("2027-01-08", "2027-01-15")
    assert len(result["new"]) == 10 and "N-103" not in result["new"]
    assert result["refresh_only"] == ["R-220"]
    assert not result["edited"] and not result["missing"]
    assert [(i["before"], i["state"]) for i in result["incidents"]] == [
        ("open", "resolved"), ("resolved", "reopened"), ("unseen", "conflict")]
    assert result["incidents"][0]["internal_tasks"] == ["I-110"]
    assert result["incidents"][1]["citations"][-1] == "C-311"
    deal, = result["deals"]
    assert deal["id"] == "O-106"
    assert deal["before"]["stage"] == "open"
    assert deal["after"]["stage"] == "closed_lost"
    assert deal["after"]["amount_cents"] == 9000000


def test_viewer_filter_precedes_comparison(db):
    report = weekly_changes(db, "seller-1")
    assert report["new"] == ["N-104", "N-105", "R-101", "Y-110"]
    assert not report["deals"]
    assert "C-311" not in display(report, "seller-1")
    assert [i["account"] for i in report["incidents"]] == ["A-101"]
    for viewer in ["seller-2", "unknown"]:
        report = weekly_changes(db, viewer)
        assert not any(report[k] for k in ("new", "edited", "refresh_only", "missing", "incidents", "deals"))


def test_missing_source_is_not_a_resolution_and_edit_is_material(db):
    query(db, "DELETE FROM records WHERE record_id = ? AND as_of = ?", ("C-310", "2027-01-15"))
    query(db, "UPDATE records SET body = ? WHERE record_id = ? AND as_of = ?",
          ("Permanent branding is now required.", "R-220", "2027-01-15"))
    result = weekly_changes(db, "pm-1")
    assert result["missing"] == ["C-310"]
    assert result["edited"] == ["R-220"] and not result["refresh_only"]


postgres_only = pytest.mark.skipif(not os.getenv("PS_TEST_SOCKET"),
                                   reason="Use ./scripts/test-postgres.sh for persistent imports")


@postgres_only
def test_replay_across_connections_and_no_overwrite():
    from productsignal.ingest import connect_local, import_friday, sync

    socket = os.environ["PS_TEST_SOCKET"]
    with connect_local(socket, user="fixture") as db:
        assert sync(db) == {"2027-01-08": True, "2027-01-15": True}
        receipts = db.execute("SELECT * FROM import_log ORDER BY batch_key").fetchall()
        first = weekly_changes(db, "pm-1")
    with connect_local(socket, user="fixture") as db:
        assert sync(db) == {"2027-01-08": False, "2027-01-15": False}
        assert receipts == db.execute("SELECT * FROM import_log ORDER BY batch_key").fetchall()
        assert db.execute("SELECT count(*) AS n FROM records").fetchone()["n"] == 32
        assert db.execute("SELECT count(*) AS n FROM prior_reviews").fetchone()["n"] == 1
        conflicting = read(DATA / "snapshots/2027-01-15.json")
        conflicting["opportunities"][0]["amount_cents"] = 1
        with pytest.raises(ValueError, match="Changed batch"):
            import_friday(db, conflicting, [])
        assert weekly_changes(db, "pm-1") == first


@postgres_only
def test_bad_friday_rolls_back_receipt_and_all_rows_then_can_retry():
    from productsignal.ingest import connect_local, import_friday, load_catalog, claim

    with connect_local(os.environ["PS_TEST_SOCKET"], user="fixture") as db:
        with db.transaction(force_rollback=True):
            catalog = read(DATA / "catalog.json")
            if claim(db, "catalog", catalog):
                load_catalog(db, catalog)
            week = read(DATA / "snapshots/2027-01-15.json")
            week["as_of"] = "2027-01-22"
            week["records"][-1]["body"] = "A conflicting duplicate at the end of the batch."
            with pytest.raises(ValueError, match="Conflicting versions"):
                import_friday(db, week, [])
            assert not db.execute("SELECT 1 FROM import_log WHERE batch_key = '2027-01-22'").fetchone()
            assert not db.execute("SELECT 1 FROM snapshots WHERE as_of = '2027-01-22'").fetchone()
            week["records"].pop()
            assert import_friday(db, week, [])
            assert not import_friday(db, week, [])
