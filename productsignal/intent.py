"""Small, auditable intent policy for short English workbook requests only."""
import re


def cue(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b", re.I)


WORKBOOK = cue(r"xlsx|excel|office open xml spreadsheet|native workbook")
OUT = cue(r"exports?|exporting|download(?:s|able|ing)?|send|sent|email(?:ed)?|deliver(?:y|ed)?|"
          r"receive|arrive|sav(?:e|ed|ing)|provide|give|get|output|generate|issue|produce")
ASK = cue(r"need(?:s|ed)?|want(?:s|ed)?|requir(?:e|es|ed)|please|can|could|would|must|"
          r"request(?:s|ing|ed)?|let us|looking for|like to|wish|hope|asking for")
COMMAND = re.compile(r"^\s*(?:give|send|provide|add|enable|export|email|download|save|generate)\b", re.I)
INBOUND = cue(r"import(?:s|ing|ed)?|upload(?:s|ing|ed)?|ingest(?:s|ing|ed)?|read(?:ing)? (?:our|my|an existing)")
CONTRAST = cue(r"but|however|yet|except")
WITHDRAW = cue(r"no longer|no (?:need|requirement|request|more)|no (?:an? |native )?(?:excel|xlsx|workbook)|"
               r"never|do not|don['’]t|does not|doesn['’]t|not (?:need(?:ed)?|necessary|required|interested)|"
               r"withdraw(?:n|ing)?|cancel(?:led)?|drop the request|without (?:an? )?excel")
PRAISE = cue(r"thanks?|thank you|works? (?:well|great|fine|perfectly)|love|happy with|already|great job|excellent")
UNCERTAIN = cue(r"maybe|might|possibly|undecided|unsure|hypothetical|if we|used to|whether|"
                r"not|cannot|can['’]t|isn['’]t|no|instead of (?:an? )?(?:excel|xlsx)")
OTHER = cue(r"csv|pdf|google sheets|template|add-in|plugin|macro|connector")
# Compare the direction of the substitution. "XLSX instead of CSV" is still a request.
REPLACED = cue(r"(?:instead of|rather than) (?:an? )?(?:flat |plain )?(?:csv|pdf)")


def validate(text, rule, semantic):
    """A hit from either retriever gets checked. Preserve uncertainty explicitly."""
    def result(status, reason, *matches):
        return dict(candidate=bool(rule or semantic), decision=status, reason=reason,
                    cues=list(dict.fromkeys(m.group() for m in matches if m)))

    if not (rule or semantic):
        return result("skip", "Neither retriever selected this text.")
    sentences = [s for s in re.split(r"(?<=[.!?;])\s+|\n+", text) if s.strip()]
    asks, concerns = [], []
    inbound, withdrawn, praise = INBOUND.search(text), WITHDRAW.search(text), PRAISE.search(text)
    for sentence in sentences:
        fmt = WORKBOOK.search(sentence)
        if not fmt:
            continue
        delivery = OUT.search(sentence)
        ask = ASK.search(sentence) or COMMAND.search(sentence)
        if ask and delivery and not WITHDRAW.search(sentence):
            asks.append((ask, delivery, fmt))
        risk = UNCERTAIN.search(sentence) or OTHER.search(REPLACED.sub("", sentence))
        if risk:
            concerns.append(risk)
    if withdrawn:
        if asks or CONTRAST.search(text):
            return result("review", "Check which request is still active.", withdrawn)
        return result("exclude", "The wording declines or withdraws the request.", withdrawn)
    if inbound:
        if asks:
            return result("review", "Both inbound and outbound cues appear. Check direction.", inbound, *asks[0])
        return result("exclude", "The buyer describes bringing a file into the system.", inbound)
    if praise:
        if asks:
            return result("review", "Existing functionality and a possible new request overlap.", praise, *asks[0])
        return result("exclude", "The text describes an existing capability or gives feedback.", praise)
    if concerns:
        return result("review", "Check the requested format, timing or qualification.", *concerns)
    if not asks:
        return result("review", "A clear request, outbound action and Excel format must occur together.",
                      WORKBOOK.search(text), OUT.search(text))
    return result("include", "The same sentence requests outbound Excel delivery.", *asks[0])
