"""Frozen alternatives. This module has no access to grade files or expected assignments."""
from collections import defaultdict
import re

from productsignal import scaled, signal_spans

# A domain-aware dictionary for topics known from the development corpus.
# Apply to selected evidence only. First match wins. No per-record exceptions.
RULES = {
    "Spreadsheet imports": r"\b(import\w*|upload\w*|inventory|supplier workbook)\b",
    "Excel exports": r"\b(excel|xlsx|workbook|worksheet\w*|spreadsheet)\b",
    "PDF scheduling": r"\bpdfs?\b",
    "Retention": r"\b(retention|deletion|expire\w*|keep .*logs?)\b",
    "Permissions": r"\b(permission\w*|restricted|access by role|files each user|removes? .*access)\b",
    "Federated search": r"\b(tenant\w*|sharepoint|365|subsidiar\w*|director(?:y|ies)|microsoft|switch accounts)\b",
    "Authentication": r"\b(sso|login|sign[ -](?:in|on)|signing in|identity provider|redirect)\b",
    "Offline": r"\b(offline|coverage|no signal|lose the network)\b",
    "Pricing": r"\b(seat\w*|pay|license\w*|price\w*|budget|quote)\b",
    "Slow results": r"\b(slow\w*|delay|times? out|minute|spinning)\b",
    "Workspace training": r"\b(workspace|onboarding|shared library|new starters)\b",
}
POLICIES = {"keywords":"Keyword rules", "standard":"MiniLM", "strict":"MiniLM strict"}


def keywords(data):
    picks = signal_spans.inspect(data)
    buckets = defaultdict(list)
    for row in data["feedback"]:
        pick = picks[row["id"]]
        if pick.eligible:
            for title,pattern in RULES.items():
                if re.search(pattern,pick.quote,re.I):
                    buckets[title].append(row)
                    break
    deals = {o["id"]:o for o in data["deals"]}
    result = []
    for title,records in buckets.items():
        ids = [r["id"] for r in records]
        if len({r["account_id"] for r in records})>=3 and len({picks[k].quote for k in ids})>=2:
            result.append(dict(title=title,ids=ids,**scaled.exposure(records,deals)))
    return result


def run(data, policy, scores=None):
    if policy=="keywords":
        return keywords(data)
    if policy not in POLICIES or scores is None:
        raise ValueError("Select a known policy and the corresponding scores")
    report = scaled.discover(data,scores,floor=4500 if policy=="strict" else scaled.FLOOR)
    return [dict(title=s["title"],ids=[e[0] for e in s["evidence"]],
                 open_cents=s["open_cents"],open_deals=s["open_deals"])
            for s in report["signals"]]
