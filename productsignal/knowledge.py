"""Product knowledge pilot. Filter the library before ranking any passages."""
import json
from pathlib import Path
import re
import sqlite3

from . import vectors
from .embeddings import cosine, local_encoder
from .extraction import UNTRUSTED
from .fixtures import DATA, query, read
from .review_queue import WEEKS, signature

LIBRARY = DATA / "knowledge/library.json"
REPLAY = Path(__file__).with_name("knowledge_replay.json")
QUESTIONS = {
    "retention": "How long do you retain assistant search logs?",
    "export": "Can we export reports as native Excel workbooks?",
    "search": "Can one assistant search across multiple Microsoft 365 tenants?",
    "schedule": "Can we schedule weekly PDF reports by email?",
    "security": "Does Meridian Cloud encrypt stored files?",
}
# The release note is a complete paragraph. Preserve its limitations in the evidence.
CATALOG = {
    "KB-11": ("Cloud security", "cloud", "encryption", "guidance"),
    "KB-12": ("Report formats", "reports", "excel_export", "limitation"),
}
STOP = set("a an are as be by can could do does for how i in is it its my of on or our the this to we what which who will with you your".split())


def eligible(doc, day):
    return (doc["status"] == "approved" and doc["audience"] == "customer"
            and doc["published"] <= day and doc["effective"] <= day
            and (not doc["until"] or day < doc["until"]))


def passages(db, day, library=None):
    if day not in WEEKS:
        raise ValueError("Invalid weekly cutoff")
    docs = list(read(LIBRARY) if library is None else library)
    # Only the original reviewed catalog paragraphs can inherit these content tags.
    originals = {r["document_id"]: r for r in read(DATA/"catalog.json")["documents"]}
    for r in query(db, """SELECT * FROM documents WHERE status='approved'
                       AND published_on<=? ORDER BY document_id""", (day,)).fetchall():
        # PostgreSQL returns DATE objects, while SQLite uses ISO strings.
        r = dict(r, published_on=str(r["published_on"]))
        key = r["document_id"]
        if key not in CATALOG or r != originals.get(key):
            continue
        section, subject, field, kind = CATALOG[key]
        docs.append(dict(id=key, version=1, status="approved", audience="customer",
                         published=r["published_on"], effective=r["published_on"], until=None,
                         title=r["title"], sections=[dict(section=section, subject=subject, field=field,
                         kind=kind, text=r["body"])]))
    rows = []
    for doc in docs:
        if not eligible(doc, day):
            continue
        for i, section in enumerate(doc["sections"], 1):
            if UNTRUSTED.search(section["text"]):
                continue
            rows.append(dict(**{k: doc[k] for k in ("id","title","version","effective","published","until")},
                        ref=f"{doc['id']} v{doc['version']} §{i}", **section))
    return sorted(rows, key=lambda r:r["ref"])


def content(r):
    return f"{r['title']}. {r['section']}. {r['text']}"


def tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.casefold())) - STOP


def lexical(question, row):
    a,b = tokens(question), tokens(content(row))
    return round(2 * len(a & b) / max(1, len(a)+len(b)), 6)


def prepare(db, encoder=local_encoder):
    """Store only the customer-safe passages used on the three supported dates."""
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(7012413)")
        texts = {content(r) for day in WEEKS for r in passages(db, day)}
        missing = sorted(t for t in texts if not db.execute(
            "SELECT 1 FROM knowledge_vectors WHERE model_key=%s AND passage_hash=%s",
            (vectors.MODEL_KEY,vectors.digest(t))).fetchone())
        if missing:
            with db.cursor() as cursor:
                cursor.executemany("INSERT INTO knowledge_vectors VALUES (%s,%s,%s::vector)",
                    [(vectors.MODEL_KEY,vectors.digest(t),json.dumps(v.tolist(),allow_nan=False))
                     for t,v in zip(missing,encoder().encode(missing),strict=True)])
    return dict(created=len(missing), reused=len(texts)-len(missing))


def score_key(question, text):
    return signature([vectors.MODEL_KEY, question, text])


def semantic(db, question, rows, encoder=local_encoder, saved=None):
    texts = [content(r) for r in rows]
    if not texts:
        return [], "lexical"
    # Pass only allowed digests into the SQL similarity calculation.
    if not isinstance(db, sqlite3.Connection):
        hashes = [vectors.digest(t) for t in texts]
        cached = db.execute("""SELECT count(*) AS n FROM knowledge_vectors
            WHERE model_key=%s AND passage_hash=ANY(%s)""", (vectors.MODEL_KEY,hashes)).fetchone()
        if cached["n"] == len(set(hashes)):
            try:
                v = encoder().encode([question])[0]
                scores = db.execute("""SELECT passage_hash, 1-(embedding <=> %s::vector) AS score
                    FROM knowledge_vectors WHERE model_key=%s AND passage_hash=ANY(%s)""",
                    (json.dumps(v.tolist(),allow_nan=False),vectors.MODEL_KEY,hashes)).fetchall()
                by_hash = {r["passage_hash"]:round(r["score"],6) for r in scores}
                return [by_hash[h] for h in hashes], "pgvector"
            except (ImportError, OSError, RuntimeError, ValueError):
                pass
    if saved is None:
        saved = read(REPLAY)["scores"] if REPLAY.exists() else {}
    known = [saved.get(score_key(question,t)) for t in texts]
    if all(v is not None for v in known):
        return known, "replay"
    try:
        vs = encoder().encode([question, *texts])
        return [cosine(vs[0],v) for v in vs[1:]], "minilm"
    except (ImportError, OSError, RuntimeError, ValueError):
        return [None]*len(rows), "lexical"


def scope(question):
    """Only interpret a small set of single-topic English product questions."""
    q = question.casefold()
    def has(expr):
        return bool(re.search(r"\b(?:"+expr+r")\b",q))
    if (has("custom|configure|configurable|extend|shorten|price|cost|region|europe|gdpr|legal|"
            "guarantee|roadmap|when will|certified|exceptions?|delete|backups?|customers?|"
            "contract|compliance|why|opt out|never|not|without|import|upload|residency|customize|change|pivot|macros?|mobile|certification|patch|release date|free|enterprise plan")
            or re.search(r"\d",q.replace("365","")) or q.count("?") > 1):
        return None
    intents = set()
    if has("logs?|history|queries|records?"):
        if has("retain|retains|retained|retention|long|keep|kept|store|stored|saved|expire|duration|days"):
            if has("audit"):
                intents.add(("admin","retention"))
            if has("assistant|search|query|queries"):
                intents.add(("assistant","retention"))
        if has("view|see|access|read") and has("assistant|search") and has("who|admins?|administrators?|roles?"):
            intents.add(("assistant","access"))
    if has("excel|xlsx|workbooks?") and has("export|exports|exporting|download|output|save|receive|deliver|generate|supported|support"):
        intents.add(("reports","excel_export"))
    if has("pdf") and has("schedule|scheduled|weekly|email") and not has("daily|monthly"):
        intents.add(("reports","schedule_pdf"))
    if has("encrypt|encrypted|encrypts|encryption") and has("files?|connections?|cloud|storage"):
        intents.add(("cloud","encryption"))
    if has("microsoft|365|tenants?"):
        if has("across|multiple|several|different|cross|both|two|many|multi|separate|more than"):
            intents.add(("microsoft","multiple_tenants"))
        elif has("permission|permissions|rights"):
            intents.add(("microsoft","permissions"))
        elif has("one|single|within") and has("search"):
            intents.add(("microsoft","one_tenant"))
    return next(iter(intents)) if len(intents)==1 else None


def retrieve(db, day, question, *, library=None, encoder=local_encoder, saved=None):
    rows = passages(db, day, library)
    reason = None
    if UNTRUSTED.search(question) or re.search(
            r"(?i)\b(instructions?|prompt|system message|bypass|pretend|reveal|password|disclose|"
            r"developer|hidden|instead|act as|roleplay|forget|policy override)\b|[<>\[\]{}]",question):
        return dict(query=question, as_of=day, eligible=len(rows), engine="blocked",
                    hits=[], source=None, reason="Use one product question without instructions or special markup.")
    sims, engine = semantic(db,question,rows,encoder,saved)
    for r,score in zip(rows,sims,strict=True):
        lex = lexical(question,r)
        r.update(lexical=lex, similarity=score,
                 rank_score=lex if score is None else round(.7*score+.3*lex,6))
    hits = sorted(rows,key=lambda r:(-r["rank_score"],r["ref"]))[:3]
    target = scope(question)
    matches = [r for r in rows if (r["subject"],r["field"]) == target]
    chosen = None
    if not target:
        reason = "The question needs a clearer product scope or covers a topic outside this library."
    elif not matches:
        reason = "The approved passages do not establish that capability for the requested scope."
    elif len(matches)>1:
        reason = "Multiple active passages address this policy. Ask the document owner to reconcile them."
    elif matches[0] not in hits or matches[0]["rank_score"] < (.12 if engine=="lexical" else .25):
        reason = "The search did not find a strong enough match in the top three passages."
    else:
        chosen = matches[0]["ref"]
    return dict(query=question, as_of=day, eligible=len(rows), engine=engine,
                hits=hits, source=chosen, reason=reason)


def signal_context(source, store, viewer, day, topic):
    """Customer evidence explains why to ask. Only documentation can support the answer."""
    from . import briefing
    signal = {"retention":"retention", "export":"workbooks", "search":"search"}.get(topic)
    if not signal:
        return None
    report = briefing.facts(source,store,viewer,day)
    card = next((s for s in report["signals"] if s["id"]==signal),None)
    if not card or not card["mentions"]:
        return None
    rows = card["evidence"]
    if topic=="export":
        rows = [r for r in rows if re.search(r"\b(?:download|export)\b",r["quote"],re.I)]
    if not rows:
        return None
    # The current version time can be a timestamp refresh, so label this as a revision.
    r = max(rows,key=lambda x:(x["new_account"],x["updated_at"]))
    return dict(signal=signal, accounts=len({e["account_id"] for e in rows}), excerpt=r["quote"],
                account=r["account_name"], source=r["id"], updated_at=r["updated_at"])
