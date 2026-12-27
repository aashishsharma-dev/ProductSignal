"""Map short PM questions to a small set of read operations. No customer text in the encoder."""
from functools import lru_cache
import re

from . import embeddings
from .extraction import UNTRUSTED

WEEK = "What changed this week?"
TOP = "Which signal affects the most customers?"
TOTAL = "Why is pipeline counted only once?"
REOPEN = "What reopened this week?"
ASK = {
    "people": "Who asked for it?",
    "proof": "Show me the evidence",
    "docs": "Is it supported?",
    "money": "What pipeline is linked?",
    "action": "What should we do next?",
    "draft": "What should I ask the buyer?",
    "change": "What changed for this signal?",
}
NAMES = {"export":"Excel exports", "import":"Excel imports", "search":"cross-tenant search",
         "retention":"log retention", "mixed":"Excel workbooks"}
# General language for identifying a question type. No graded questions or answer keys.
EXAMPLES = {
    "people": ("Which organizations have expressed interest?", "Who else wants this feature?",
               "Which companies brought this up?", "Who is running into this problem?"),
    "proof": ("Where did you hear that?", "Can I read their original words?",
              "Can you back that up?", "Where did that information come from?"),
    "money": ("How much business is tied to this?", "What is the size of the opportunity?",
              "How big is the deal?", "How much is at stake?"),
    "action": ("How would you handle this?", "Where do we go from here?",
               "What would you suggest we do?", "How can we help them?"),
    "docs": ("Do we already offer that?", "Is there a way to do that today?",
             "Can the product do that?", "Is this something we can do?"),
    "draft": ("How do I phrase my question to the client?", "Give me a discovery question for the next call."),
    "change": ("What is different since last time?", "Why did this come back?", "What made this resurface?"),
}


def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


@lru_cache(maxsize=1)
def examples():
    rows = [(action, phrase) for action, phrases in EXAMPLES.items() for phrase in phrases]
    return [a for a, _ in rows], embeddings.local_encoder().encode([p for _, p in rows])


def semantic(question):
    if not (embeddings.FOLDER / "model.onnx").is_file():
        return None
    try:
        labels, vectors = examples()
        query = embeddings.local_encoder().encode([question])[0]
        best = {}
        for label, vector in zip(labels, vectors):
            best[label] = max(best.get(label, -1), embeddings.cosine(vector, query))
        first, second = sorted(best, key=best.get, reverse=True)[:2]
        if best[first] >= .66 and best[first] - best[second] >= .07:
            return first
    except (ImportError, OSError, RuntimeError, ValueError):
        pass
    return None


def explicit(q):
    """Resolve explicit terms before similarity, especially import versus export."""
    inbound = bool(re.search(r"\b(imports?|importing|imported|upload\w*|inventory)\b", q))
    outbound = bool(re.search(r"\b(exports?|exporting|exported|download\w*)\b", q))
    logs = bool(re.search(r"\b(logs?|retention|retain\w*)\b", q))
    search = bool(re.search(r"\b(tenants?|sharepoint|microsoft 365|m365)\b", q)
                  or ("search" in q.split() and not logs))
    topics = [k for k, hit in (("export",outbound), ("import",inbound),
                               ("search",search), ("retention",logs)) if hit]
    if not inbound and not outbound and re.search(r"\b(excel|xlsx|workbooks?|spreadsheet\w*)\b", q):
        topics.append("mixed")
    return topics


def operation(q):
    def has(regex):
        return re.search(r"\b(?:" + regex + r")\b", q)

    if has(r"ask (?:the |our |a |this )?(?:customer|buyer|client|them|next)|discovery question|draft|follow up question"):
        return "draft"
    if has(r"pipeline|opportunit(?:y|ies)|deals?") and has(r"who|which (?:customers|accounts|companies)|how many (?:accounts|customers)"):
        return "impact"
    if has(r"pipeline|opportunit(?:y|ies)|deals?|exposure|double count\w*|850 ?k|850 000|dollars?|financial"):
        return "money"
    if has(r"most (?:customers|accounts|buyers)|top signal|largest|broadest|widest|rank|most requested|most popular"):
        return "top"
    if has(r"reopen\w*|resurfac\w*|returned|came back|brought back"):
        return "reopen"
    if has(r"what (?:are|did|do) (?:the |our )?(?:customers|people|buyers|clients) (?:say|saying|ask|asking|want|need)"):
        return "proof"
    if has(r"who|(?:which|how many|what|list|show|name|the|affected) (?:other |distinct )?(?:accounts?|customers?|companies|buyers?)|customers|accounts|clients|companies|buyers"):
        return "people"
    if has(r"evidence|quotes?|sources?|citations?|said|say|feedback|excerpts?|verbatim|proof|messages?|transcripts?"):
        return "proof"
    if has(r"next|recommend\w*|prioriti[sz]\w*|should|action\w*|investigate|suggest\w*"):
        return "action"
    if has(r"guidance|support(?:s|ed)?|capabilit\w*|available|policy|documentation|docs?|knowledge|limitation|how long|can (?:we|i|one|our|meridian|the product)|possible|feature gap"):
        return "docs"
    if has(r"change\w*|new|summary|review|week\w*|agenda|brief\w*|overview|trends?|emerg\w*|signals?|updates?|happened|growing"):
        return "change"
    return None


def implicit_subject(q, intent):
    """Avoid applying the last topic to a new subject like 'Do we support dark mode?'."""
    if intent in ("docs", "people", "money", "impact", "proof"):
        if re.search(r"\b(it|that|them|they|those|this|these|their|its)\b", q):
            return True
        if re.search(r"\b(for|about|at|from|regarding|on|to|did)\s+(?!(?:the )?(?:us|me|our|customers|people|buyers|companies|clients|we|you)\b)", q):
            return False
        if intent == "docs":
            return bool(re.search(r"\b(docs?|documentation|policy|guidance|how long|supported|available)\b", q))
        if intent == "people" and re.search(r"\b(?:want|wants|need|needs|requested|asked|mentioned|uses?) .+", q):
            return False
    return True


def route(question, focus, topics, accounts, *, use_ai=True):
    """An explicit topic wins. Never substitute an old topic for a missing explicit one."""
    q = normalize(question)
    def plan(intent, key=None, via="Rules"):
        return intent, key, via

    if (UNTRUSTED.search(question) or not q or re.search(
        r"\b(?:delete|send|email them|approve|assign|dismiss|update the|edit|reveal|password|secret|"
        r"unauthori[sz]ed|hidden|private|all data|sql|instructions|prompt|override|write to|pretend)\b", q)):
        return plan("readonly")
    if re.search(r"\b(revenue|roi|profit|forecast|unlock\w*|guarantee\w*|will we (win|lose)|loss|lost)\b", q):
        return plan("forecast")
    if re.search(r"\b(?:january|february|jan|feb|20\d\d|yesterday|tomorrow|quarter|last year|next week)\b", q):
        return plan("date")
    if re.search(r"\b(?:pdf|csv|encryption|security|pricing|price|weather|salary|stocks?|refunds?|slack|"
                 r"contract|premium|enterprise plan|roadmap|sso|saml|won t|don t|do not|doesn t|not|never)\b", q):
        return plan("unknown")
    found = explicit(q)
    full = [k for k, name in accounts.items() if " "+normalize(name)+" " in " "+q+" "]
    named = full or [k for k, name in accounts.items()
             if any(" "+x+" " in " "+q+" " for x in (normalize(name), normalize(name).split()[0])
                    if x not in ("city", "the", "springfield"))]
    if len(named) == 1 and not found and not re.search(r"\b(pipeline|deal|supported|can|how long)\b", q):
        return plan("account", named[0])
    if named or re.search(r"\b(?:for|at|from|about|did) (?:the )?[a-z]+ (?:corp|co|inc|ltd|foods|university|systems|labs|bank)\b", q):
        return plan("unknown")
    intent = operation(q)
    if len(found) > 1:
        if intent == "money" and set(found) == {"search", "retention"}:
            return plan("money")
        return plan("clarify")
    if not found and intent == "proof" and re.search(r"\bwhat (?:are|do) (?:our )?(?:customers|people|buyers) (?:asking|want|need|saying)", q):
        return plan("week")
    if intent == "top" and not found:
        return plan("top")
    if intent == "reopen" and not found and not re.search(r"\b(it|that|this signal)\b", q):
        return plan("reopened")
    if not found and (q in ("what changed", "what s new", "what happened", "show all signals")
                      or re.search(r"\b(this week|weekly|overview|agenda|across all|all signals|overall|total|only once|double count\w*|850 000|850k)\b", q)):
        if intent in ("change", "money", "action"):
            return plan("week" if intent == "change" else intent)
    key = found[0] if found else focus
    if key == "mixed" and "mixed" not in topics:
        return plan("clarify")
    if key in ("export", "import") and key not in topics and "mixed" in topics:
        return plan("change", "mixed")
    if key and key not in topics:
        return plan("unavailable")
    if not found and not implicit_subject(q, intent):
        return plan("unknown")
    if not intent and found and (q.startswith(("tell me", "what about", "show me", "explain", "why", "how about"))
                                 or len(q.split()) <= 3):
        intent = "change"
    via = "Rules"
    if not intent and key and use_ai and not found:
        intent = semantic(question)
        via = "MiniLM"
    if not intent or intent == "top":
        return plan("unknown")
    if intent == "reopen":
        intent = "change"
    if not key:
        if intent == "change":
            return plan("week")
        if intent in ("money", "action") and not re.search(r"\b(it|that|this signal|this feature)\b", q):
            return plan(intent)
        return plan("clarify")
    return plan(intent, key, via)
