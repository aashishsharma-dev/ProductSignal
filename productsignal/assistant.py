"""Read-only, dated conversations over the same PM projection as the dashboard."""
from datetime import date

import httpx

from . import assistant_intent as language, briefing_ai, qwen
from .intent import INBOUND, OUT, WORKBOOK
from .review_queue import signature

HELP = {
    "unknown": ("I couldn’t match that question.", "Try one visible signal or an account name. I can check feedback, pipeline and approved guidance."),
    "unavailable": ("No matching signal in this review", "Choose a visible topic or change the review date. I can’t verify that request here."),
    "clarify": ("Which signal do you mean?", "Choose a topic below. I keep Excel downloads separate from inventory uploads when the review has split them."),
    "forecast": ("I can’t estimate a revenue outcome.", "The records show associations. They don’t establish how a product change would affect a sale."),
    "readonly": ("This conversation is read-only.", "I can explain a decision and draft a question. Only a reviewer can change the queue."),
    "date": ("Choose a review date first.", "Use the calendar above. Switching weeks starts a fresh conversation."),
}


def quantity(n, noun):
    return f"{n} {noun}{'' if n == 1 else 's'}"


def usd(cents):
    dollars, extra = divmod(cents, 100)
    return f"\u0024{dollars:,}" + (f".{extra:02d}" if extra else "")


def short(day):
    return date.fromisoformat(day).strftime("%b %d").replace(" 0", " ")


def topic(signal):
    if signal["guidance"]:
        return signal["guidance"]["topic"]
    rows = signal["evidence"]
    if rows and all(WORKBOOK.search(r["quote"]) and INBOUND.search(r["quote"])
                    and not OUT.search(r["quote"]) for r in rows):
        return "import"
    if signal["id"] == "workbooks" and signal["mixed"]:
        return "mixed"
    return None


def topics(board):
    # Never pick the first of several equally plausible groups after a PM split.
    pairs = [(topic(s), s) for s in board["signals"] if s["mentions"]]
    return {key: s for key, s in pairs if key and sum(k == key for k, _ in pairs) == 1}


def accounts(board):
    return {r["account_id"]: r["account_name"] for s in board["signals"] for r in s["evidence"]}


def suggestions(board):
    names = [f"Tell me about {language.NAMES[key]}" for key in topics(board)]
    return [language.WEEK, language.TOP, language.TOTAL, language.REOPEN, *names]


def menu(board):
    prompts = suggestions(board)
    example = ("Why did Excel exports reopen?" if topics(board).get("export", {}).get("change") == "reopened"
               else language.TOP)
    return dict(as_of=board["as_of"], weeks=board["weeks"], version=signature(board),
                questions=prompts, accounts=list(accounts(board).values()), storage=board["storage"],
                example=example, answer=answer(board, example, use_ai=False))


class Turn:
    """Each claim links by number to the exact records used for this turn."""
    def __init__(self, board):
        self.board = board
        self.sources = []
        self.sections = []

    def cite(self, kind, ref, title, text, when, meta=""):
        item = dict(kind=kind, ref=ref, title=title, text=text, date=when[:10], meta=meta)
        if item not in self.sources:
            self.sources.append(item)
        return self.sources.index(item) + 1

    def quote(self, row):
        return self.cite(row["source"], row["id"], row["account_name"], row["quote"],
                         row["updated_at"], row["voice"] + " · " + row["kind"])

    def section(self, label, text, refs=()):
        self.sections.append(dict(label=label, text=text, refs=list(dict.fromkeys(refs))))

    def signal(self, s):
        return [self.quote(r) for r in s["evidence"]]

    def review(self, s):
        history = "  ·  ".join(f"{short(h['week'])} {h['action']} (v{h['revision']})"
                              for h in reversed(s["decisions"]))
        previous = s["prior"]
        detail = f"{previous['accounts']} → " if previous else ""
        return self.cite("review", "PM review · " + s["status"], s["title"],
                         f"{detail}{quantity(s['accounts'], 'account')}. {history}".strip(),
                         self.board["as_of"], s["change"])

    def change(self, s):
        if s["mixed"]:
            self.section("Needs review", s["readout"], self.signal(s))
            return "Excel imports and exports are still grouped"
        new = [r for r in s["evidence"] if r["new_fact"]]
        refs = [self.quote(r) for r in new] or self.signal(s)
        self.section("Customer evidence", s["readout"], refs + [self.review(s)])
        if s["change"] == "reopened":
            last = next((d for d in s["decisions"] if d["action"] == "dismiss"), None)
            msg = f"The PM dismissed this signal on {short(last['week'])}. " if last else ""
            msg += "New evidence brought it back to the agenda." if new else "It returned to the review agenda."
            self.section("Review history", msg, [self.review(s)])
            if s["guidance"]:
                self.guidance(s)
            return language.NAMES.get(topic(s), s["title"]) + " reopened"
        self.section("Review status", f"{s['status'].capitalize()} · {quantity(s['mentions'],'mention')} across "
                     + quantity(s["accounts"], "account") + ".", [self.review(s), *self.signal(s)])
        return s["title"]

    def weekly(self, intent):
        b = self.board
        totals = b["totals"]
        if intent == "reopened":
            rows = [s for s in b["signals"] if s["change"] == "reopened"]
            if len(rows) == 1:
                return self.change(rows[0]), topic(rows[0])
            title = quantity(len(rows), "reopened signal")
        elif intent == "top":
            count = max((s["accounts"] for s in b["signals"]), default=0)
            rows = [s for s in b["signals"] if s["accounts"] == count and count]
            title = "Widest reach · " + quantity(count, "account")
        else:
            rows = [s for s in b["signals"] if s["section"] == "agenda"]
            title = quantity(len(rows), "signal") + " on the agenda"
        if intent == "week" and b["movement"]:
            m = b["movement"]
            past = b["previous"]["mentions"]
            msg = (f"Visible mentions moved from {past} to {totals['mentions']}. "
                   f"{m['added']} new, {m['returned']} returning, {m['removed']} removed.")
            ref = self.cite("review", "Weekly comparison", "Visible excerpts", msg, b["as_of"],
                            short(b["prior_date"]) + " → " + short(b["as_of"]))
            self.section("Since " + short(b["prior_date"]), msg, [ref])
        if not rows:
            self.section("Review", "No matching items in the visible weekly review.")
        for s in rows:
            label = s["title"]
            if intent == "action":
                label = "Suggestion · " + label
                text = recommendation(s)
            else:
                text = ("Reopened. " if s["change"] == "reopened" else "") + s["readout"]
            self.section(label, text, self.signal(s) + [self.review(s)])
        return title, topic(rows[0]) if len(rows) == 1 else None

    def feedback(self, rows, quotes):
        seen = {}
        for r in rows:
            seen.setdefault(r["account_id"], []).append(r)
        for group in seen.values():
            refs = [self.quote(r) for r in group]
            if quotes:
                for r, ref in zip(group, refs):
                    self.section(r["account_name"], "“" + r["quote"] + "”", [ref])
            else:
                self.section(group[0]["account_name"], quantity(len(group), "mention"), refs)
        return quantity(len(seen), "account") + " · " + quantity(len(rows), "mention")

    def pipeline(self, signal):
        totals = signal or self.board["totals"]
        for deal in totals["deals"]:
            oid = deal["opportunity_id"]
            signals = [s for s in self.board["signals"] if any(d["opportunity_id"] == oid for d in s["deals"])]
            ref = self.cite("crm", oid, deal["account_name"], usd(deal["amount_cents"]) + " · Open opportunity",
                            deal["updated_at"], "Salesforce")
            self.section(deal["account_name"], f"{oid} appears once in the total. "
                         + "Linked signals include " + " and ".join(s["title"] for s in signals) + ".",
                         [ref] + [self.quote(r) for s in signals for r in s["evidence"] if r["opportunity_id"] == oid])
        if not totals["deals"]:
            check = self.cite("review", "Open opportunity check", signal["title"] if signal else "All visible signals",
                              quantity(totals["mentions"], "mention") + " checked against open CRM records. "
                              "No opportunity matched both the account and opportunity ID.", self.board["as_of"])
            self.section("No open deal linked", "The visible evidence has no matching open CRM opportunity.",
                         [check] + (self.signal(signal) if signal else []))
        self.section("How to read this", "Each open opportunity counts once. A link does not establish a win or a loss.")
        return usd(totals["open_cents"]) + " in linked pipeline"

    def guidance(self, s):
        g = s["guidance"]
        if not g or not g["passage"] or not g["source"] or not g["answer"] or g["answer"] not in g["passage"]["text"]:
            self.section("Needs human review", "The available guidance doesn’t establish this capability. "
                         "Check with the product owner before making a commitment.", [self.quote(s["evidence"][0])])
            return "Insufficient product evidence"
        p = g["passage"]
        ref = self.cite("document", g["source"], p["title"], p["text"], p["effective"], p["section"])
        self.section("Approved guidance", g["answer"], [ref])
        return "Documented limitation" if g["action"] == "limitation" else p["section"]

    def discovery(self, s, complete):
        choices = briefing_ai.prepare(s)
        draft = s["draft"]
        mode = "Recorded Qwen" if draft else "No draft"
        if choices and complete:
            try:
                raw, _ = complete(*briefing_ai.inputs(choices))
                draft = briefing_ai.validate(raw, choices)
                mode = "Local Qwen"
            except (qwen.Unavailable, httpx.HTTPError, OSError, ValueError, TypeError, KeyError, IndexError):
                mode = "Recorded fallback" if draft else "No draft"
        if draft:
            row = next(r for r in s["evidence"] if r["id"] == draft["citation"])
            self.section("Suggested question", draft["question"], [self.quote(row)])
            self.section("Hypothesis", draft["hypothesis"], [self.quote(row)])
        else:
            self.section("Needs human review", "No validated question is available. Check the evidence with the buyer.",
                         self.signal(s))
        return "Buyer discovery", mode


def recommendation(s):
    # Avoid restating a reviewer’s free-text edit as the assistant's advice.
    return "Check the PM’s edited recommendation in the review queue." if s["edited"] else s["recommendation"]


def answer(board, question, focus=None, *, use_ai=True, complete=None):
    groups = topics(board)
    intent, key, via = language.route(question, focus, groups, accounts(board), use_ai=use_ai)
    turn = Turn(board)
    signal = groups.get(key)
    if intent in HELP:
        title, msg = HELP[intent]
        turn.section("", msg)
        key = None
    elif signal and signal["mixed"] and intent != "proof":
        title = turn.change(signal)
    elif intent == "account":
        rows = [r for s in board["signals"] for r in s["evidence"] if r["account_id"] == key]
        title = turn.feedback(rows, True)
        key = None
    elif intent == "money":
        title = turn.pipeline(signal)
    elif not signal:
        title, key = turn.weekly(intent)
    elif intent == "impact":
        title = turn.feedback(signal["evidence"], False)
        title += " · " + turn.pipeline(signal)
    elif intent in ("people", "proof"):
        title = turn.feedback(signal["evidence"], intent == "proof")
    elif intent == "docs":
        title = turn.guidance(signal)
    elif intent == "draft":
        title, via = turn.discovery(signal, complete)
    elif intent == "action":
        title = "Suggested next step"
        turn.section("For the PM", recommendation(signal), turn.signal(signal) + [turn.review(signal)])
        if signal["guidance"]:
            turn.guidance(signal)
    else:
        title = turn.change(signal)
    order = {"people":["proof","money","action"], "action":["draft","docs","proof"],
             "proof":["docs","money","action"], "money":["people","docs","action"],
             "docs":["action","people","draft"], "draft":["proof","people","change"]}
    follow = [language.ASK[i] for i in order.get(intent, ["people","money","action"])] if key else [
        p for p in suggestions(board) if language.normalize(p) != language.normalize(question)]
    if signal and signal["mixed"]:
        follow = [language.ASK["proof"], language.WEEK, language.TOP]
    if not key and intent in ("clarify", "week","money","unknown","unavailable","action"):
        follow.sort(key=lambda p: not p.startswith("Tell me"))
    return dict(title=title, focus=key, subject=language.NAMES.get(key), intent=intent, via=via,
                sections=turn.sections, sources=turn.sources, follow=follow[:4])
