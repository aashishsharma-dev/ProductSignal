"""A dated, read-only projection of visible feedback, CRM links and PM decisions."""
from datetime import date

from . import feedback, review_queue as review


def records(db, viewer, day):
    return {(r["source"], r["native_id"]): r
            for r in feedback.inbox(db, viewer, date.fromisoformat(day))["items"]}


def evidence(card, inbox):
    """Resolve every citation back to the currently authorized source version."""
    rows = []
    for r in card["evidence"]:
        if not r["included"]:
            continue
        item = inbox.get((r["source"], r["native_id"]))
        if (not item or any(item[k] != r[k] for k in ("updated_at", "account_id", "opportunity_id"))
                or not (0 <= r["start"] < r["end"] <= len(item["body"]))
                or item["body"][r["start"]:r["end"]] != r["quote"]):
            raise review.Conflict("A source citation changed. Refresh the review queue.")
        rows.append({k: r[k] for k in ("id", "source", "native_id", "account_id", "account_name",
                                      "voice", "updated_at", "start", "end", "quote", "kind",
                                      "opportunity_id")})
    return rows


def exposure(rows, inbox):
    # A message may identify an opportunity, but only its visible CRM row sets the amount.
    deals = {}
    for r in rows:
        key = r["opportunity_id"]
        crm = inbox.get(("salesforce", key))
        if key and crm and crm["stage"] == "open" and crm["account_id"] == r["account_id"]:
            deals[key] = {k: crm[k] for k in ("opportunity_id", "account_name", "updated_at",
                                              "amount_cents", "stage")}
    return dict(open_cents=sum(d["amount_cents"] for d in deals.values()), deals=list(deals.values()))


def fact(row):
    # Match review.basis without a timestamp or channel. Retain the quote for auditing.
    return (row["account_id"], " ".join(row["quote"].casefold().split()),
            row["kind"], row["opportunity_id"])


def describe(rows):
    return dict(accounts=len({r["account_id"] for r in rows}), mentions=len(rows), evidence=rows)


def decisions(card):
    # Split cards share a log. A dismissal on the parent is not a decision on the child.
    return [dict(week=h["week"], revision=h["revision"], action=h["action"], reviewer=h["reviewer"])
            for h in card["history"] if h["signal"] == card["id"]]


def group(card, prior, current, previous, has_baseline):
    rows = evidence(card, current)
    old = evidence(prior, previous) if prior else []
    facts, before = set(map(fact, rows)), set(map(fact, old))
    buyers = {r["account_id"] for r in old}
    for r in rows:
        r["new_account"] = bool(prior and r["account_id"] not in buyers)
        r["new_fact"] = bool(prior and fact(r) not in before)
    history = decisions(card)
    status = card["status"]
    if not rows:
        section, change = "monitor", "insufficient"
    elif status in ("assigned", "accepted"):
        section, change = "follow_up", status
    elif status == "reopened" and (not prior or prior["status"] != "reopened" or facts != before):
        section, change = "agenda", "reopened"
    elif not has_baseline:
        section, change = "agenda", "baseline"
    elif not prior:
        section, change = "agenda", "new"
    elif facts != before:
        section, change = "agenda", "changed"
    elif status != prior["status"] or history != decisions(prior):
        section, change = "agenda", "reviewed"
    else:
        section, change = "monitor", "unchanged"
    # Do not allow a PM's free-text edit to become a verified claim.
    edited = any(d["action"] == "edit" for d in history)
    step = card["recommendation"] if rows else "Check the source before taking action."
    return dict(id=card["id"], title=card["title"], status=status, section=section, change=change,
                owner=card["owner"], mixed=card["mixed"], recommendation=step, edited=edited,
                decisions=history, prior=describe(old) if prior else None,
                **describe(rows), **exposure(rows, current))


def priority(c):
    return ({"agenda": 0, "follow_up": 1, "monitor": 2}[c["section"]],
            c["change"] != "reopened", not any(e["kind"] == "blocker" for e in c["evidence"]),
            -c["accounts"], c["id"])


def facts(source, store, viewer, day):
    """Both weeks use the same snapshot of current permissions and saved decisions."""
    now = review.queue(source, store, viewer, day)
    index = review.WEEKS.index(day)
    baseline = review.WEEKS[index-1] if index else None
    old = {}
    if baseline:
        old = {c["id"]: c for c in review.queue(source, store, viewer, baseline)["cards"]}
    current = records(source, viewer, day)
    previous = records(source, viewer, baseline) if baseline else {}
    signals = [group(c, old.get(c["id"]), current, previous, bool(baseline))
               for c in now["cards"] if c["status"] != "dismissed"]
    signals.sort(key=priority)
    for s in signals:
        s["readout"] = readout(s)
    all_rows = [r for s in signals for r in s["evidence"]]
    totals = exposure(all_rows, current)
    totals.update(accounts=len({r["account_id"] for r in all_rows}),
                  mentions=len(all_rows), agenda=sum(s["section"] == "agenda" for s in signals),
                  reopened=sum(s["change"] == "reopened" for s in signals),
                  follow_up=sum(s["section"] == "follow_up" for s in signals))
    return dict(as_of=day, prior_date=baseline, storage=now["storage"], reviewer=viewer,
                totals=totals, signals=signals)


def readout(s):
    """A verifiable change sentence for the executive summary. Keep guesses separate."""
    if s["mixed"]:
        return "The group combines imports and exports. Check the direction before counting demand."
    n = s["accounts"]
    noun = "account" if n == 1 else "accounts"
    if not n:
        return "No included excerpts remain. The evidence is insufficient."
    prior = s["prior"]
    if not prior:
        return f"{n} distinct {noun} in this review."
    old = prior["accounts"]
    new = {r["account_name"] for r in s["evidence"] if r["new_account"]}
    if n == old + 1 and len(new) == 1:
        return f"{next(iter(new))} brings this group from {old} to {n} accounts."
    if n != old:
        return f"The account count moved from {old} to {n}."
    if s["change"] == "reviewed":
        return f"The PM updated the review. The group still covers {n} {noun}."
    if s["change"] in ("reopened", "changed"):
        return f"Evidence changed across a group of {n} {noun}. The account count held steady."
    return f"The group still covers {n} {noun}."
