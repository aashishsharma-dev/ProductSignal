"""Load tiny, full snapshots for exercises. No network, model or answer key."""
import json
from datetime import date
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SQL = ROOT / "sql"

# Declared columns prevent input text from becoming a SQL identifier.
COLUMNS = {
    "accounts": "account_id name",
    "account_grants": "viewer_id account_id",
    "documents": "document_id title status published_on body",
    "snapshots": "as_of",
    "opportunities": "as_of opportunity_id account_id stage amount_cents",
    "records": "as_of record_id account_id opportunity_id thread_id occurred_on updated_on source event_type body",
    "prior_reviews": "review_id reviewer_id as_of record_id decision reason",
}


def query(db, statement, values=()):
    """Bind values using each driver's parameter notation for our fixed SQL."""
    if not isinstance(db, sqlite3.Connection):
        statement = statement.replace("?", "%s")
    return db.execute(statement, values)


def insert(db, table, row):
    columns = COLUMNS[table].split()
    if set(row) != set(columns):
        raise ValueError(f"Unexpected fields in {table}")
    for key in ("as_of", "occurred_on", "updated_on", "published_on"):
        if key in row and date.fromisoformat(row[key]).isoformat() != row[key]:
            raise ValueError(f"Use YYYY-MM-DD for {key}")
    if "amount_cents" in row and type(row["amount_cents"]) is not int:
        raise ValueError("Expected integer USD cents")
    slots = ", ".join("?" for _ in columns)
    query(db, f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({slots})",
          tuple(row[k] for k in columns))


def load_week(db, week):
    as_of = week["as_of"]
    insert(db, "snapshots", {"as_of": as_of})
    for group, key in [("opportunities", "opportunity_id"), ("records", "record_id")]:
        seen = {}
        for row in week[group]:
            if "as_of" in row:
                raise ValueError("Snapshot date belongs on the envelope only")
            identity = row[key]
            if identity in seen:
                if row != seen[identity]:
                    raise ValueError(f"Conflicting versions of {identity} on {as_of}")
                continue
            seen[identity] = row
            insert(db, group, {"as_of": as_of, **row})


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def seed(db):
    schema = (SQL / "schema.sql").read_text()
    if isinstance(db, sqlite3.Connection):
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(schema)
    else:
        db.execute(schema)
    load_catalog(db, read(DATA / "catalog.json"))
    for path in sorted((DATA / "snapshots").glob("*.json")):
        week = read(path)
        if path.stem != week["as_of"]:
            raise ValueError("Snapshot name and reporting date disagree")
        load_week(db, week)
    for review in read(DATA / "prior_reviews.json"):
        insert(db, "prior_reviews", review)


SAMPLE_DAY = "2027-01-15"


def load_samples(db):
    """Lesson 8 demo rows live outside the imported weekly records."""
    for key, account, deal, text in read(DATA / "discovery.json"):
        fields = (SAMPLE_DAY, key, account, deal, text)
        query(db, """INSERT INTO discovery_samples(as_of,record_id,account_id,opportunity_id,body)
                     VALUES (?,?,?,?,?) ON CONFLICT(as_of,record_id) DO NOTHING""", fields)
        row = query(db, """SELECT account_id,opportunity_id,body FROM discovery_samples
                           WHERE as_of=? AND record_id=?""", fields[:2]).fetchone()
        if tuple(row[k] for k in ("account_id","opportunity_id","body")) != fields[2:]:
            raise ValueError("Conflicting discovery sample " + key)


def offline(*, expanded=False):
    db = sqlite3.connect(":memory:")
    seed(db)
    db.executescript((SQL / "discovery_schema.sql").read_text())
    if expanded:
        load_samples(db)
    db.execute("PRAGMA query_only = ON")
    return db


def load_catalog(db, catalog):
    for group in ("accounts", "documents"):
        for row in catalog[group]:
            insert(db, group, row)
    for viewer, accounts in catalog["grants"].items():
        for account in accounts:
            insert(db, "account_grants", {"viewer_id": viewer, "account_id": account})
