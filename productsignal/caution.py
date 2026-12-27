"""Optional policy applied after the original structured-output experiment."""
import re


def cautious(text, result):
    if result["before"] != "review" or result["after"] == "review":
        return result
    quote = result["answer"]["quote"]
    reason = None
    # Demand the full statement for these short records, allowing punctuation at the edges.
    if text.strip(" \t\n.!?") != quote.strip(" \t\n.!?"):
        reason = "The quote omits part of the message. Check the full request."
    elif re.search(r"\b(?:csv|pdf|tsv|html|json|xml file|google sheets|numbers format)\b", text, re.I):
        reason = "Another file format appears. Verify which one the buyer actually wants."
    if reason:
        return dict(result, after="review", reason=reason)
    return result
