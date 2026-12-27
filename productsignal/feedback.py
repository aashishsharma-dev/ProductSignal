"""Import approved synthetic file exports. This module never contacts the source systems."""
import argparse
from contextlib import closing
import csv
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
import json
import re
import sqlite3

from .fixtures import DATA, SQL, query, seed

EXPORTS = DATA / "feedback"
FRIDAY = date(2027, 1, 22)


@dataclass(frozen=True)
class Adapter:
    filename: str
    identity: str
    customer: str
    event: str
    updated: str
    content: str
    voice: str
    extra: tuple[str, ...] = ()


# Only these fields from these exports can become evidence. Import CRM before linked mail.
ADAPTERS = {
    "salesforce": Adapter("opportunities.csv", "Id", "AccountId", "CreatedDate",
                          "LastModifiedDate", "Description", "Seller",
                          ("Stage", "Amount", "CurrencyIsoCode")),
    "sales_call": Adapter("calls.json", "call_id", "organization", "started_at",
                          "transcript_ready", "turns", "Customer"),
    "support": Adapter("cases.jsonl", "number", "customer", "opened_at",
                       "updated_at", "description", "Customer"),
    "portal": Adapter("ideas.json", "ideaKey", "submittedBy", "submittedAt",
                      "submittedAt", "request", "Customer"),
    "success": Adapter("meetings.csv", "meeting_key", "client_code", "held_at",
                       "saved_at", "csm_note", "Customer success manager"),
    "email": Adapter("messages.jsonl", "message_id", "customer_ref", "sent_at",
                     "sent_at", "plain_text", "Customer", ("crm_opportunity",)),
}


def unique_fields(items):
    row = dict(items)
    if len(row) != len(items):
        raise ValueError("Ambiguous JSON field")
    return row


def exports(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        if path.suffix == ".csv":
            reader = csv.DictReader(handle, strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("Missing or ambiguous CSV header")
            yield from reader
        elif path.suffix == ".jsonl":
            for line in handle:
                if line.strip():
                    yield json.loads(line, object_pairs_hook=unique_fields)
        else:
            rows = json.load(handle, object_pairs_hook=unique_fields)
            if path.name == "ideas.json":
                rows = rows["ideas"]
            if not isinstance(rows, list):
                raise ValueError("Expected an array of records")
            yield from rows


def text(value):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError("Missing or invalid text")
    return value


def key(value):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", text(value)):
        raise ValueError("Invalid identifier")
    return value


def utc(value):
    stamp = datetime.fromisoformat(text(value))
    if stamp.tzinfo is None:
        raise ValueError("Timestamp must include an offset")
    return stamp.astimezone(timezone.utc).isoformat(timespec="microseconds")


def normalize(source, raw, identities):
    spec = ADAPTERS[source]
    required = {spec.identity, spec.customer, spec.event, spec.updated, spec.content, *spec.extra}
    if not isinstance(raw, dict) or set(raw) != required:
        raise ValueError("Unexpected export fields")
    native_id = key(raw[spec.identity])
    external = raw[spec.customer]
    if source == "portal":
        if not isinstance(external, dict) or set(external) != {"tenant"}:
            raise ValueError("Unexpected submitter")
        external = external["tenant"]
    account = key(identities[source][key(external)])
    occurred, updated = utc(raw[spec.event]), utc(raw[spec.updated])
    if updated < occurred:
        raise ValueError("Revision precedes event")

    body = raw[spec.content]
    if source == "sales_call":
        statements = []
        if not isinstance(body, list):
            raise ValueError("Expected transcript turns")
        for turn in body:
            if not isinstance(turn, dict) or set(turn) != {"speaker", "text"}:
                raise ValueError("Invalid turn")
            if turn["speaker"] not in ("seller", "customer"):
                raise ValueError("Unknown speaker")
            line = text(turn["text"])
            if turn["speaker"] == "customer":
                statements.append(line)
        body = "\n".join(statements)

    deal = stage = cents = None
    if source == "salesforce":
        deal, stage = native_id, raw["Stage"]
        if stage not in ("open", "closed_lost", "closed_won"):
            raise ValueError("Unknown CRM stage")
        if raw["CurrencyIsoCode"] != "USD" or not re.fullmatch(
                r"[0-9]{1,15}(?:\.[0-9]{1,2})?", text(raw["Amount"])):
            raise ValueError("Expected USD with at most two decimals")
        cents = int(Decimal(raw["Amount"]) * 100)
    elif source == "email" and raw["crm_opportunity"] is not None:
        deal = key(raw["crm_opportunity"])

    return dict(source=source, native_id=native_id, account_id=account,
                occurred_at=occurred, updated_at=updated, body=text(body),
                opportunity_id=deal, stage=stage, amount_cents=cents,
                raw_json=json.dumps(raw, sort_keys=True, ensure_ascii=False, allow_nan=False))


def store(db, row):
    """Return True for a new immutable revision. Conflicting retries roll back."""
    identity = row["source"], row["native_id"]
    owner = row["account_id"], row["occurred_at"]
    query(db, """INSERT INTO feedback_items VALUES (?, ?, ?, ?)
                 ON CONFLICT (source,native_id) DO NOTHING""", (*identity, *owner))
    prior = query(db, """SELECT account_id, occurred_at FROM feedback_items
                         WHERE source=? AND native_id=?""", identity).fetchone()
    if (prior["account_id"], prior["occurred_at"]) != owner:
        raise ValueError("Cannot reassign a record or change its creation time")
    if row["opportunity_id"] and row["source"] != "salesforce":
        target = query(db, """SELECT 1 FROM feedback_items WHERE source='salesforce'
                              AND native_id=? AND account_id=?""",
                       (row["opportunity_id"], row["account_id"])).fetchone()
        if not target:
            raise ValueError("Unverified opportunity or account mismatch")
    revision = (*identity, row["updated_at"])
    fields = ("body", "opportunity_id", "stage", "amount_cents", "raw_json")
    values = tuple(row[k] for k in fields)
    inserted = query(db, """INSERT INTO feedback_versions VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT (source,native_id,updated_at) DO NOTHING
                            RETURNING native_id""", (*revision, *values)).fetchone()
    if inserted:
        return True
    stored = query(db, """SELECT * FROM feedback_versions
                          WHERE source=? AND native_id=? AND updated_at=?""", revision).fetchone()
    if tuple(stored[k] for k in fields) != values:
        raise ValueError("Different content with the same revision time")
    return False


def ingest(db, root=EXPORTS):
    """One atomic file bundle. Keep operational counts internal to the importer."""
    identities = json.loads((root / "identities.json").read_text(), object_pairs_hook=unique_fields)
    inserted = skipped = 0
    with (db if isinstance(db, sqlite3.Connection) else db.transaction()):
        for source, spec in ADAPTERS.items():
            number = 0
            try:
                for raw in exports(root / spec.filename):
                    number += 1
                    if store(db, normalize(source, raw, identities)):
                        inserted += 1
                    else:
                        skipped += 1
            except (KeyError, TypeError, ValueError, OverflowError, csv.Error) as exc:
                raise ValueError(f"Check {spec.filename} near entry {max(1, number)}") from exc
    return dict(inserted=inserted, skipped=skipped)


def followup(db, bundle=DATA / "extraction/tuesday.json"):
    """Reuse the source contracts for additional synthetic batches."""
    identities = json.loads((EXPORTS / "identities.json").read_text(), object_pairs_hook=unique_fields)
    with (db if isinstance(db, sqlite3.Connection) else db.transaction()):
        for entry in exports(bundle):
            row = normalize(entry["source"], entry["raw"], identities)
            # Preserve the actual filename with the payload for mixed-source bundles.
            row["raw_json"] = json.dumps({"_file": bundle.name, "payload": entry["raw"]},
                                         sort_keys=True, ensure_ascii=False, allow_nan=False)
            store(db, row)


def fixture(*, review=True):
    db = sqlite3.connect(":memory:")
    try:
        seed(db)
        db.executescript((SQL / "feedback_schema.sql").read_text())
        ingest(db)
        followup(db)
        if review:
            followup(db, DATA / "review/weeks.json")
        db.execute("PRAGMA query_only = ON")
        return db
    except Exception:
        db.close()
        raise


def inbox(db, viewer, day=FRIDAY):
    # Use revision time for the cutoff. A correction next Monday cannot change Friday.
    rows = query(db, """
        SELECT * FROM visible_feedback
        WHERE viewer_id=? AND updated_at<=?
        ORDER BY occurred_at, source, native_id, updated_at
    """, (viewer, day.isoformat() + "T23:59:59.999999+00:00")).fetchall()
    current = {}
    for version in rows:
        row = dict(version)
        row.pop("viewer_id")
        raw = json.loads(row.pop("raw_json"))
        identity = row["source"], row["native_id"]
        spec = ADAPTERS[row["source"]]
        filename = spec.filename
        if "_file" in raw:
            filename, raw = raw["_file"], raw["payload"]
        history = current[identity]["history"] if identity in current else []
        history.append(dict(updated_at=row["updated_at"], body=row["body"], raw=raw))
        current[identity] = dict(**row, voice=spec.voice, filename=filename,
                                 body_field=spec.content, account_field=spec.customer,
                                 history=history)
    items = list(current.values())
    # Only authoritative, visible CRM rows carry deal amounts. Each has one current version.
    deals = [r for r in items if r["source"] == "salesforce"]
    return dict(as_of=day.isoformat(), storage="SQLite" if isinstance(db, sqlite3.Connection)
                else "PostgreSQL", records=len(items), versions=len(rows),
                accounts=len({r["account_id"] for r in items}),
                channels=len({r["source"] for r in items}), opportunities=len(deals),
                open_cents=sum(r["amount_cents"] for r in deals if r["stage"] == "open"),
                items=items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=FRIDAY)
    parser.add_argument("--viewer", choices=("pm-1", "seller-1", "seller-2"), default="pm-1")
    parser.add_argument("--compare", action="store_true", help="Use the optional local MiniLM model")
    args = parser.parse_args()
    with closing(fixture()) as db:
        result = inbox(db, args.viewer, args.as_of)
    print(result["as_of"], result["records"], "records from", result["accounts"], "accounts")
    for item in result["items"]:
        print(item["source"], item["native_id"], item["account_name"], item["body"])
    if args.compare and result["items"]:
        from .feedback_groups import preview
        groups = preview(result["items"], live=True)
        if groups is None:
            parser.error("Too many records for exact clustering")
        for group in groups:
            print("Related", [result["items"][i]["native_id"] for i in group["indices"]],
                  "across", group["accounts"], "accounts")


if __name__ == "__main__":
    main()
