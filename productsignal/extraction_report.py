"""Report only on authorized current source revisions, with a separate one-record live path."""
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from . import feedback, feedback_groups, qwen
from .extraction import ELIGIBLE, Span, TUESDAY, extract
from .fixtures import read
from .intent import INBOUND, OUT, WORKBOOK
from .second_pass import on_demand

REPLAY = Path(__file__).with_name("extraction_replay.json")
SCORES = Path(__file__).with_name("extraction_scores.json")


class Signal(Span):
    kind: str
    model: str | None
    rule: str
    note: str | None
    eligible: bool


class Result(BaseModel):
    mode: Literal["live", "replay", "review"]
    elapsed_ms: int | None
    tokens: int | None
    reason: str | None
    signals: list[Signal]


class Source(Result):
    source: str
    native_id: str
    account_name: str
    voice: str
    updated_at: str
    body: str


class Member(BaseModel):
    index: int
    span: str | None


class Related(BaseModel):
    mixed_direction: bool
    accounts: int
    members: list[Member]


class Report(BaseModel):
    as_of: str
    installed: bool
    records: list[Source]
    whole: list[Related] | None
    extracted: list[Related] | None


def classify(item, **options):
    source = {k: item[k] for k in ("source", "native_id", "account_name", "voice",
                                   "updated_at", "body")}
    return dict(**source, **extract(item["body"], **options))


def compare(items, records, method, scores=None, *, live=False):
    units = []
    for index, (item, record) in enumerate(zip(items, records, strict=True)):
        if method == "whole":
            excerpts = [(None, item["body"])]
        else:
            excerpts = [(s["key"], s["quote"]) for s in record["signals"]
                        if s[method] in ELIGIBLE]
        for key, quote in excerpts:
            units.append(dict(body=quote, account_id=item["account_id"], index=index, span=key))
    groups = feedback_groups.preview(units, recorded=scores, live=live)
    if groups is None:
        return None
    result = []
    for group in groups:
        members = [dict(index=units[i]["index"], span=units[i]["span"]) for i in group["indices"]]
        if len({m["index"] for m in members}) > 1:
            # Display an audit warning without editing the predictions or evaluation.
            workbooks = [units[i]["body"] for i in group["indices"]
                         if WORKBOOK.search(units[i]["body"])]
            mixed = any(INBOUND.search(t) for t in workbooks) and any(OUT.search(t) for t in workbooks)
            result.append(dict(accounts=group["accounts"], members=members, mixed_direction=mixed))
    return result


def report(db, viewer, day=TUESDAY):
    items = feedback.inbox(db, viewer, day)["items"]
    replay = read(REPLAY) if REPLAY.is_file() else {}
    scores = read(SCORES) if SCORES.is_file() else None
    records = [classify(r, replay=replay) for r in items]
    ready = all(r["mode"] == "replay" for r in records)
    return dict(as_of=day.isoformat(), installed=qwen.installed(), records=records,
                whole=compare(items, records, "whole", scores),
                extracted=compare(items, records, "kind", scores) if ready else None)


def live_one(db, viewer, day, source, native_id):
    items = feedback.inbox(db, viewer, day)["items"]
    item = next((r for r in items if (r["source"], r["native_id"]) == (source, native_id)), None)
    if item is None:
        return None
    with on_demand() as complete:
        return classify(item, complete=complete)
