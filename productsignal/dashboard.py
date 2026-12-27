"""One read-only PM view of the dated briefing, its evidence and product guidance."""
from collections import Counter
from pathlib import Path

from . import briefing, briefing_ai, knowledge, knowledge_ai, review_queue
from .intent import INBOUND, OUT, WORKBOOK


def topic_for(signal):
    """Only the reviewed pilot topics have a mapped product question."""
    if not signal["mentions"] or signal["mixed"]:
        return None
    if signal["id"] in ("search", "retention"):
        return signal["id"]
    if signal["id"] == "workbooks":
        quotes = [r["quote"] for r in signal["evidence"]]
        if all(WORKBOOK.search(q) and OUT.search(q) and not INBOUND.search(q) for q in quotes):
            return "export"
    return None


def guidance(db, day, signal):
    topic = topic_for(signal)
    if not topic:
        return None
    packet = knowledge.retrieve(db, day, knowledge.QUESTIONS[topic])
    answer = knowledge_ai.compose(packet)
    citation = next((p for p in answer["hits"] if p["ref"] == answer["source"]), None)
    result = {k: answer[k] for k in ("query", "answer", "action", "source", "reason", "mode")}
    result.update(topic=topic, passage=None)
    if citation:
        result["passage"] = {k: citation[k] for k in ("title", "section", "effective", "text")}
    return result


def summary(report):
    totals = report["totals"]
    return dict(signals=len(report["signals"]),
                **{k: totals[k] for k in ("accounts", "mentions", "open_cents", "agenda")})


def movement(signals, previous):
    """Compare excerpt identities, independent of corrected intent or refreshed timestamps."""
    def keys(rows):
        return {(r["account_id"], r["id"]) for r in rows}

    prior_visible = {s["id"] for s in previous}
    old = keys(r for s in previous for r in s["evidence"])
    now = keys(r for s in signals for r in s["evidence"])
    hidden = keys(r for s in signals if s["id"] not in prior_visible and s["prior"]
                  for r in s["prior"]["evidence"])
    return dict(added=len(now - old - hidden), returned=len((now - old) & hidden),
                removed=len(old - now))


def build(source, store, viewer, day):
    """Do not reconstruct the prior dashboard from today's surviving signals."""
    current = briefing_ai.compose(briefing.facts(source, store, viewer, day))
    prior_day = current["prior_date"]
    previous = changes = None
    if prior_day:
        old = briefing.facts(source, store, viewer, prior_day)
        previous = summary(old)
        changes = movement(current["signals"], old["signals"])

    channels = Counter()
    signals = current["signals"]
    for signal in signals:
        channels.update(r["source"] for r in signal["evidence"])
        signal["guidance"] = guidance(source, day, signal)
        # Retain the old group size for a reopening, never ship old excerpts as current evidence.
        if signal["prior"]:
            signal["prior"] = {k: signal["prior"][k] for k in ("accounts", "mentions")}
        signal["evidence"].sort(key=lambda r: (r["new_fact"], r["updated_at"]), reverse=True)

    totals = current["totals"]
    totals.update(summary(current))
    for deal in totals["deals"]:
        deal["signals"] = [s["id"] for s in signals if any(
            d["opportunity_id"] == deal["opportunity_id"] for d in s["deals"])]
    return dict(as_of=day, weeks=review_queue.WEEKS, prior_date=prior_day, previous=previous, movement=changes,
                reviewer=viewer, storage=current["storage"], totals=totals, channels=dict(channels),
                signals=signals)


def page(*, evaluation=False, assistant=False, enterprise=False, scaled=False, quality=False):
    """Inline the same assets in the local app and downloadable, server-free demo."""
    here = Path(__file__).parent
    html = (here / "dashboard.html").read_text(encoding="utf-8")
    if evaluation:
        html = html.replace('data-start="overview"', 'data-start="evaluation"')
    if assistant:
        html = html.replace('data-start="overview"', 'data-start="assistant"')
    if enterprise:
        html = html.replace('data-start="overview"', 'data-start="enterprise"')
    if scaled:
        html = html.replace('data-start="overview"', 'data-start="scaled"')
    if quality:
        html = html.replace('data-start="overview"', 'data-start="quality"')
    for asset in ("quality.css", "quality.js", "scaled.css", "scaled.js", "dashboard.css", "evaluation.css", "assistant.css", "enterprise.css",
                  "dashboard.js", "evaluation.js", "assistant.js", "enterprise.js"):
        html = html.replace(f"/* {asset} */", (here / asset).read_text(encoding="utf-8"))
    return html
