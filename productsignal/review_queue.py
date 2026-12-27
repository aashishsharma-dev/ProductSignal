"""Lesson 11. Project dated, authorized evidence together with append-only PM decisions."""
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import feedback, extraction_report as er
from .discovery import fingerprint
from .extraction import ELIGIBLE, KINDS
from .fixtures import SQL, query, read
from .intent import INBOUND, OUT, WORKBOOK

WEEKS = ("2027-01-26", "2027-02-02", "2027-02-09")
OWNERS = ("Product discovery", "Sales enablement", "Customer success", "Support")
EXTRA = Path(__file__).with_name("review_replay.json")
# Curated routing for this three-topic pilot. Membership still comes from clustering.
ANCHORS = {
    "support/CASE-26/S2": ("workbooks", "Excel workbook workflows",
        "Separate requests to import files from requests to download reports."),
    "salesforce/OPP-850/S1": ("search", "Search across Microsoft 365 tenants",
        "Confirm tenant boundaries and the buyer’s procurement condition with the seller."),
    "sales_call/CALL-26/S3": ("retention", "Search log retention",
        "Check approved retention documentation before recommending a product change."),
}


class Conflict(Exception):
    """The client has an old view or the requested transition needs a fresh decision."""


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    as_of: str
    request_id: UUID
    signal: str = Field(min_length=1, max_length=160)
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    action: Literal["accept","dismiss","assign","edit","correct","exclude","split","restore","reopen"]
    reason: str = Field(min_length=1, max_length=400)
    evidence: str | None = Field(default=None, min_length=1, max_length=180)
    value: str | None = Field(default=None, min_length=1, max_length=300)

    @model_validator(mode="after")
    def validate_command(self):
        if self.as_of not in WEEKS or "\x00" in self.reason + (self.value or ""):
            raise ValueError("Invalid week or text")
        if (self.evidence is not None) != (self.action in {"correct","exclude","split","restore"}):
            raise ValueError("Select one cited excerpt for an evidence decision")
        if (self.value is not None) != (self.action in {"assign","edit","correct","split"}):
            raise ValueError("Check action details")
        if self.action == "assign" and self.value not in OWNERS:
            raise ValueError("Choose an available team")
        if self.action == "correct" and self.value not in KINDS:
            raise ValueError("Choose a valid intent")
        if self.action == "split" and len(self.value) > 90:
            raise ValueError("Shorten the new signal name")
        return self


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def signature(value):
    return fingerprint(encode(value))


def locator(item, span):
    return "/".join((item["source"], item["native_id"], span))


def candidates(db, viewer, week):
    items = feedback.inbox(db, viewer, date.fromisoformat(week))["items"]
    extra, scores = read(EXTRA), read(er.SCORES)
    if scores["model"] != extra["model"]:
        raise Conflict("Rebuild the weekly score replay.")
    scores["pairs"].update(extra["pairs"])
    labels = read(er.REPLAY) | extra["labels"]
    records = [er.classify(item, replay=labels) for item in items]
    groups = er.compare(items, records, "kind", scores)
    if groups is None or any(r["mode"] != "replay" for r in records):
        raise Conflict("Incomplete model coverage. Review the source inbox first.")
    result = {}
    for group in groups:
        rows = []
        for member in group["members"]:
            index, span = member["index"], member["span"]
            item = items[index]
            signal = next(s for s in records[index]["signals"] if s["key"] == span)
            row = {k: item[k] for k in ("account_id", "account_name", "source", "native_id",
                                       "updated_at", "voice", "opportunity_id")}
            row.update(id=locator(item, span), quote=signal["quote"], original=signal["kind"],
                       start=signal["start"], end=signal["end"])
            # Refreshes with identical wording keep decisions. Edited quotes need new review.
            row["key"] = signature([row["id"], row["account_id"], row["quote"]])
            rows.append(row)
        anchors = [ANCHORS[r["id"]] for r in rows if r["id"] in ANCHORS]
        if len(anchors) == 1:
            thread, title, next_step = anchors[0]
        else:
            # An unanchored or merged candidate can never inherit an unrelated dismissal.
            thread = signature(sorted(r["key"] for r in rows))
            title, next_step = "Unmapped evidence", "Verify the common need and account links."
        result[thread] = dict(title=title, recommendation=next_step, evidence=rows)
    return result


def basis(rows):
    # An exact repeat from the same account is one fact, even across channels.
    return sorted({signature([r["account_id"], " ".join(r["quote"].casefold().split()),
                              r["kind"], r["opportunity_id"]]) for r in rows if r["included"]})


def project(thread, candidate, state, history, version, locked):
    """Apply decisions to copies of the evidence. Never mutate the AI or source data."""
    buckets = {thread: []}
    for row in candidate["evidence"]:
        key = row["key"]
        change = state["changes"].get(key, {})
        kind = change.get("kind", row["original"])
        included = kind in ELIGIBLE and not change.get("excluded")
        target = change.get("target", thread)
        buckets.setdefault(target, []).append(dict(**row, kind=kind, included=included,
            excluded=bool(change.get("excluded")), separated=target != thread))

    for signal, rows in buckets.items():
        decision = state["decisions"].get(signal, {})
        status = decision.get("status", "pending")
        active = [r for r in rows if r["included"]]
        current = basis(rows)
        prior = decision.get("basis", [])
        added = set(current) - set(prior)
        removed = set(prior) - set(current)
        reason = None
        if status in ("dismissed", "accepted", "assigned") and (added or removed):
            reason = f"Evidence changed since {decision['week']} · {len(added)} added, {len(removed)} removed."
            status = "reopened"
        for r in rows:
            r["new"] = bool(reason and r["included"] and basis([r])[0] in added)
        workbooks = [r["quote"] for r in active if WORKBOOK.search(r["quote"])]
        mixed = any(INBOUND.search(t) for t in workbooks) and any(OUT.search(t) for t in workbooks)
        main = signal == thread
        title = candidate["title"] if main else decision["title"]
        step = candidate["recommendation"] if main else "Validate this need separately with the buyer."
        if main and thread == "workbooks" and workbooks and not mixed:
            if all(OUT.search(t) for t in workbooks):
                title = "Excel report exports"
                step = "Confirm the required workbook format and check existing export options."
            elif all(INBOUND.search(t) for t in workbooks):
                title = "Excel workbook imports"
                step = "Confirm the file format and check supported import workflows."
        yield dict(id=signal, parent=thread, version=version, title=title,
                   recommendation=decision.get("recommendation", step),
                   owner=decision.get("owner"), status=status, mixed=mixed, reopened_reason=reason,
                   accounts=len({r["account_id"] for r in active}), mentions=len(active),
                   evidence=rows, history=history, locked=locked)


def apply(cmd, card, state):
    """One human action per event. A split stays in the parent's review history."""
    signal, action = card["id"], cmd.action
    decision = state["decisions"].setdefault(signal, {})
    rows = card["evidence"]
    if action == "accept" and (card["mixed"] or not card["mentions"]):
        raise Conflict("Resolve mixed directions and keep supporting evidence before accepting.")
    if action in ("accept", "dismiss", "assign", "reopen"):
        decision.update(status={"accept":"accepted", "dismiss":"dismissed",
                                "assign":"assigned", "reopen":"pending"}[action],
                        week=cmd.as_of, basis=basis(rows))
        if action == "assign":
            decision["owner"] = cmd.value
    elif action == "edit":
        decision.update(recommendation=cmd.value, status="pending")
    else:
        row = next((r for r in rows if r["key"] == cmd.evidence), None)
        if not row:
            raise Conflict("Select an excerpt in this version of the signal.")
        change = state["changes"].setdefault(row["key"], {})
        if action == "correct":
            if cmd.value == row["kind"]:
                raise Conflict("Choose a different intent.")
            change["kind"] = cmd.value
        elif action == "exclude":
            if not row["included"]:
                raise Conflict("This quote is already set aside.")
            change["excluded"] = True
        elif action == "restore":
            # Undo one operation at a time. A split can be returned to its parent.
            if change.get("excluded"):
                change.pop("excluded")
            elif "target" in change:
                state["decisions"].pop(change.pop("target"), None)
            elif "kind" in change:
                change.pop("kind")
            else:
                raise Conflict("Nothing to restore.")
        elif action == "split":
            if row["separated"] or not row["included"] or card["mentions"] < 2:
                raise Conflict("Split one included excerpt from a multi-mention group.")
            child = "split-" + row["key"]
            change["target"] = child
            state["decisions"][child] = {"title":cmd.value}


def check_viewer(viewer):
    if viewer != "pm-1":
        raise PermissionError("PM review only")


def audit(event):
    command = json.loads(event["command_json"])
    snapshot = json.loads(event["snapshot_json"])
    return dict(signal=command["signal"], reviewer=event["reviewer"], revision=event["revision"], week=event["as_of"],
                created_at=event["created_at"], action=command["action"], reason=command["reason"],
                value=command["value"], title=snapshot["title"],
                recommendation=snapshot.get("recommendation"), evidence=snapshot["citations"])


def queue(source, db, viewer, week, cmd=None):
    """Caller owns a transaction. Scope and recompute before every read and write."""
    check_viewer(viewer)
    if week not in WEEKS or (cmd and cmd.as_of != week):
        raise ValueError("Unknown review week")
    grants = query(source, "SELECT account_id FROM account_grants WHERE viewer_id=? ORDER BY account_id",
                   (viewer,)).fetchall()
    # Free-text notes may refer to any visible account. Never reuse them across grant changes.
    scope = signature([r["account_id"] for r in grants])
    events = query(db, """SELECT * FROM signal_review_events WHERE reviewer=? AND grant_scope=?
                          ORDER BY revision""", (viewer, scope)).fetchall()
    if cmd:
        payload = encode(cmd.model_dump(mode="json"))
        duplicate = next((e for e in events if e["request_id"] == str(cmd.request_id)), None)
        if duplicate:
            if duplicate["command_json"] != payload:
                raise Conflict("Request ID was already used for a different decision.")
            cmd = None
    cards = []
    for thread, candidate in candidates(source, viewer, week).items():
        timeline = [e for e in events if e["thread_id"] == thread]
        past = [e for e in timeline if e["as_of"] <= week]
        locked = len(past) != len(timeline)
        state = json.loads(past[-1]["snapshot_json"])["state"] if past else {"changes":{}, "decisions":{}}
        version = signature([scope, week, thread, candidate, len(past)])
        history = [audit(e) for e in reversed(past)]
        family = list(project(thread, candidate, state, history, version, locked))
        cards.extend(family)
        card = next((c for c in family if cmd and c["id"] == cmd.signal), None)
        if not card:
            continue
        if locked or cmd.version != version:
            raise Conflict("This view has changed or a later week was reviewed. Refresh before saving.")
        citations = [dict(id=r["id"], updated_at=r["updated_at"], quote=r["quote"], kind=r["kind"],
                          included=r["included"], start=r["start"], end=r["end"])
                     for r in card["evidence"] if not cmd.evidence or r["key"] == cmd.evidence]
        apply(cmd, card, state)
        # Preserve the proposed text the PM actually saw, even if a template later changes.
        snapshot = encode(dict(state=state, title=card["title"], citations=citations,
                               recommendation=card["recommendation"]))
        query(db, """INSERT INTO signal_review_events
             (reviewer,grant_scope,thread_id,revision,request_id,as_of,created_at,command_json,snapshot_json)
             VALUES (?,?,?,?,?,?,?,?,?)""", (viewer, scope, thread, len(past)+1, str(cmd.request_id),
             week, datetime.now(timezone.utc).isoformat(), payload, snapshot))
        return queue(source, db, viewer, week)
    if cmd:
        raise Conflict("Signal unavailable in this view.")
    cards.sort(key=lambda c:(not c["mixed"], c["title"]))
    return dict(as_of=week, reviewer=viewer, cards=cards, teams=OWNERS, kinds=KINDS,
                storage="SQLite" if isinstance(db, sqlite3.Connection) else "PostgreSQL")


@contextmanager
def local_queue(path, write):
    """Keep fixture decisions on disk across local restarts, isolated from the real database."""
    path.parent.mkdir(exist_ok=True, parents=True)
    with closing(feedback.fixture(review=True)) as source, closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.executescript((SQL / "review_schema.sql").read_text())
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield source, db


@contextmanager
def postgres_queue(socket, write):
    """Serialize local PM writes. All other application connections remain read only."""
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(host=socket, dbname="postgres", user="productsignal", row_factory=dict_row) as db:
        if write:
            db.execute("SELECT pg_advisory_xact_lock(24371011)")
            db.execute("LOCK TABLE account_grants IN SHARE MODE")
        else:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        yield db, db
