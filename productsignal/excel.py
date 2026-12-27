"""Explainable baseline for one direction of report delivery, with no model calls."""
from datetime import date, timedelta
import re

from .checks import documents, exposure
from .fixtures import query

# Demo policy. Count independent buyers, never the number of requests.
DISCOVERY_ACCOUNTS = 3
FORMAT = re.compile(
    r"(?<!\w)(?:\.?xlsx|(?:native\s+)?excel\s+workbooks?|office\s+open\s+xml\s+spreadsheets?"
    r"|excel(?=\s+(?:export|download)\b)|(?<=to )excel|(?<=as )excel)\b",
    re.I,
)
DELIVERY = re.compile(
    r"\b(?:exports?|downloads?|deliver(?:ed)?|arrive|send|receive)\b", re.I
)
AMBIGUOUS = re.compile(
    r"\b(?:import(?:ing|s)?|upload(?:ing|s)?|csv|pdf|no|not|never|without|instead of"
    r"|don['’]t|can['’]t|isn['’]t|doesn['’]t)\b",
    re.I,
)
# Human-reviewed, version-specific reference. Never infer a gap from an empty search.
RELEASE_TEXT = (
    "The January release exports reports as CSV or PDF only. "
    "Native Excel workbooks (.xlsx, Office Open XML spreadsheet files) are unsupported. "
    "Changing a file extension does not convert a CSV file."
)


def match_export(text):
    """Expose the exact phrase that matched. Ignore unrelated sentences."""
    for sentence in re.split(r"(?<=[.!?;])\s+|\n+", text):
        phrase = FORMAT.search(sentence)
        if phrase and DELIVERY.search(sentence) and not AMBIGUOUS.search(sentence):
            return phrase.group()
    return None


def approved_gap(db, day):
    relevant = [doc for doc in documents(db, day)
                if re.search(r"\b(?:excel|xlsx|office open xml)\b", doc["body"], re.I)]
    if len(relevant) != 1 or day[:7] != "2027-01":
        return None
    doc = relevant[0]
    if doc["document_id"] == "KB-12" and doc["body"] == RELEASE_TEXT:
        return doc
    return None


def request_rows(db, viewer, day):
    """Scope before reading text. Preserve a match even if it has no linked deal."""
    rows = query(db, """
        SELECT r.record_id, r.thread_id, r.account_id, a.name AS account_name, r.body,
               r.opportunity_id, o.stage, o.amount_cents
        FROM visible_records AS r
        JOIN accounts AS a ON a.account_id = r.account_id
        LEFT JOIN opportunities AS o ON o.as_of = r.as_of
          AND o.account_id = r.account_id AND o.opportunity_id = r.opportunity_id
        WHERE r.viewer_id = ? AND r.as_of = ? AND r.source = 'request'
        ORDER BY r.record_id
    """, (viewer, day))
    return [dict(row) for row in rows]


def workbook_requests(db, viewer, day):
    rows = request_rows(db, viewer, day)
    evidence, deals = [], {}
    for row in rows:
        phrase = match_export(row["body"])
        if not phrase:
            continue
        evidence.append({"record_id": row["record_id"], "account_id": row["account_id"],
                         "account_name": row["account_name"], "excerpt": row["body"],
                         "matched_phrase": phrase, "opportunity_id": row["opportunity_id"]})
        if row["opportunity_id"]:
            deals[row["opportunity_id"]] = {
                key: row[key] for key in ("opportunity_id", "account_id", "stage", "amount_cents")
            }
    # SQL independently computes the totals from authorized source IDs.
    ids = [item["record_id"] for item in evidence]
    return {"as_of": day, "evidence": evidence, "deals": list(deals.values()),
            "metrics": exposure(db, viewer, day, ids)}


def excel_signal(db, viewer, as_of=None):
    latest = db.execute("SELECT MAX(as_of) AS day FROM snapshots").fetchone()["day"]
    if not latest:
        return None
    day = as_of or str(latest)
    previous = (date.fromisoformat(day) - timedelta(days=7)).isoformat()
    available = {str(row["as_of"]) for row in query(
        db, "SELECT as_of FROM snapshots WHERE as_of IN (?, ?)", (day, previous))}
    if day not in available:
        return None

    current = workbook_requests(db, viewer, day)
    prior = workbook_requests(db, viewer, previous) if previous in available else None
    change = None
    if prior:
        change = {key: value - prior["metrics"][key] for key, value in current["metrics"].items()}

    sources = [r["record_id"] for r in current["evidence"]]
    guidance = approved_gap(db, day) if sources else None
    if not sources:
        category, action = "insufficient_evidence", "no_action"
    elif not guidance:
        category, action = "insufficient_evidence", "verify_capability"
    else:
        sources.append(guidance["document_id"])
        category = "product_gap"
        action = ("open_discovery" if current["metrics"]["accounts"] >= DISCOVERY_ACCOUNTS
                  else "monitor")
    return {"signal": "excel_export", "currency": "USD", "current": current,
            "previous": prior, "change": change, "guidance": guidance,
            "recommendation": {"category": category, "action": action,
                               "evidence_ids": sources, "discovery_accounts": DISCOVERY_ACCOUNTS}}
