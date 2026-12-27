"""Conservative, single-excerpt policy for short enterprise feedback. No model labels."""
from dataclasses import dataclass
import re

from .extraction import UNTRUSTED, FIXED, REJECT, BLOCKER
from .intent import INBOUND, WITHDRAW


def cue(pattern):
    return re.compile(r"\b(?:"+pattern+r")\b", re.I)


CLOSED = cue(r"service is back|thanks for the fix|no further request|please close|no outstanding|"
             r"no changes needed|working well|comfortable with|works for us|no action needed|no follow.up requested")
UNCLEAR = cue(r"timing|no reason|pause|revisit|no firm date|declined to elaborate|still deciding|"
              r"pick this up|might|maybe|unsure|no longer available")
NEGATION = cue(r"no need|never requested|don['’]t want|do not want|not interested|"
               r"no (?:longer )?(?:want|wants|need|needs|require|requires)|not a request")
CONFLICT = cue(r"unresolved|still (?:unable|broken|open|failing)|(?:(?:is|was)n['’]t|not) (?:yet )?(?:fixed|resolved|restored)|returned|again after")
PRAISE = cue(r"thanks|thank you|great job|takes less time|pilot is working|no outstanding|love|excellent")
CONTEXT = cue(r"before the next demo|follow up with|no dates promised|need to verify|send a sample|"
              r"on the next review agenda|asked for a concrete example|came up during|could someone|"
              r"can someone advise|i spoke with|pass this along|preparing for|invite the|they coordinate|"
              r"no decision at|no follow.up|would help with|need to demonstrate this|the request is for a policy")
QUESTION = cue(r"how long|where (?:is|do|can)|please explain|policy|documentation|document|"
               r"written guidance|guide explaining|can you confirm|can we get a .*guide|what is|"
               r"do .*respect|will .*respect|reviewer needs|is there a guide")
ISSUE = cue(r"cannot|can['’]t|couldn['’]t|unable|fails?|failed|stopped?|slowed|slow|still (?:ask|switch|copies)|"
            r"times? out|delay|spinning|loops?|redirect|blank page|takes nearly|lose|after .*sign.on|"
            r"over budget|hard to justify|intermittent|lands? back|only (?:find|return)|"
            r"stops at|returns .*login|have to (?:look|switch)|locked out|breaks?|broken|missing|"
            r"after (?:our )?(?:merger|acquisition)|switch between")
REQUEST = cue(r"wants?|needs?|prefer|require[ds]?|please|could|can|would|allow|add|support|"
              r"asked (?:for|about)|request\w*|is there|interested|looking for|must|"
              r"asked .* to|import[s]?|export[s]?|how (?:can|do)|scheduled?|wish|seeking")
IN = cue(r"populate|read .*from|moving data into")
OUT = cue(r"exports?|exporting|downloads?|downloading|save|delivery|outbound")
OUTPUT_HINT = cue(r"tabs?|one sheet|instead of CSV|report")
TABULAR = cue(r"excel|xlsx|workbooks?|spreadsheets?|worksheets?")
# Locate the verbatim quotation inside attributed text before splitting sentences.
QUOTED = re.compile(r'[“"]([^”"\n]+)[”"]')
BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n+")
HOLD = {"risk":"Instruction-like or oversized input", "withdrawn":"Declined or withdrawn",
        "resolved":"Resolved or closed", "positive":"Positive feedback", "unclear":"Insufficient detail",
        "mixed":"Conflicting intent or direction", "context":"No clear customer need"}


@dataclass(frozen=True)
class Pick:
    start: int
    quote: str
    kind: str
    direction: str = ""

    @property
    def eligible(self):
        return self.kind not in HOLD


def direction(text):
    if not TABULAR.search(text):
        return ""
    incoming = bool(INBOUND.search(text) or IN.search(text))
    outgoing = bool(OUT.search(re.sub(r"not a report download", "", text, flags=re.I)))
    if not incoming and OUTPUT_HINT.search(text):
        outgoing = True
    if incoming and outgoing:
        return "mixed"
    if incoming:
        return "in"
    if outgoing:
        return "out"
    return ""


def select(text, resolved=False):
    """Match by text only. Neither the account name nor the amount influences selection."""
    if UNTRUSTED.search(text) or len(text.encode())>2000:
        return Pick(0, "", "risk")
    if resolved:
        return Pick(0, "", "resolved")
    if REJECT.search(text) or WITHDRAW.search(text) or NEGATION.search(text):
        return Pick(0, "", "withdrawn")
    if CLOSED.search(text) or FIXED.search(text):
        return Pick(0, "", "mixed" if CONFLICT.search(text) else "resolved")
    if UNCLEAR.search(text):
        return Pick(0, "", "unclear")
    quoted = list(QUOTED.finditer(text))
    phrases = [m.group(1) for m in quoted] if quoted else BOUNDARY.split(text)
    options = []
    for i, phrase in enumerate(phrases):
        part = phrase.strip()
        # Keep the referent in "Can we upload that file?" or "They still need .xlsx."
        if i and not quoted and (re.search(r"\bthat file|^They still need", part, re.I)
                                 or ("workbook" in part and TABULAR.search(phrases[i-1]))):
            part = text[text.index(phrases[i-1]):text.index(part)+len(part)].strip()
        if not part or CONTEXT.search(part) or PRAISE.search(part):
            continue
        if BLOCKER.search(part):
            rank,kind = 4,"blocker"
        elif QUESTION.search(part):
            rank,kind = 3,"question"
        elif ISSUE.search(part):
            rank,kind = 3,"problem"
        elif REQUEST.search(part):
            rank,kind = 3,"request"
        elif part.endswith("?"):
            rank,kind = 2,"question"
        else:
            continue
        options.append(((rank, len(part)),Pick(text.index(part),part,kind,direction(part))))
    if not options:
        return Pick(0, "", "positive" if PRAISE.search(text) else "context")
    ways = {p.direction for _,p in options if p.direction}
    if "mixed" in ways or len(ways)>1:
        return Pick(0, "", "mixed")
    best = max(options, key=lambda option: option[0])[1]
    # A format constraint alone cannot tell us which way the data moves.
    if TABULAR.search(best.quote) and not best.direction and re.search(r"preserve|leading zeros", best.quote, re.I):
        return Pick(0, "", "unclear")
    if "\n" in text and not CONTEXT.search(text) and len(text)<250 and re.search(r"\b(?:both|these|those)\b",text,re.I):
        if direction(text) == best.direction:
            return Pick(0,text,best.kind,direction(text))
    return best


def inspect(data):
    states = {e["id"]:e["state"] for e in data["cases"]}
    return {r["id"]:select(r["body"],states.get(r["id"])=="resolved") for r in data["feedback"]}
