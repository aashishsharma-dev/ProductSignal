"""Read-only candidate comparison. No semantic result can write a recommendation."""
from hashlib import sha256
from time import perf_counter

from .checks import exposure
from . import vectors
from .embeddings import TARGET, MODEL, REVISION, PRACTICE, local_encoder
from .excel import match_export, request_rows
from .fixtures import ROOT, query, read

REFERENCE = read(ROOT / "productsignal" / "semantic_reference.json")
DEFAULT_CUT = REFERENCE["summary"]["threshold"]



class ModelUnavailable(Exception):
    pass


def score_texts(texts, encoder=local_encoder):
    """If optional assets are missing, replay only exact known synthetic inputs."""
    try:
        return "local", encoder().scores(texts)
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        try:
            if (REFERENCE["summary"]["target"], REFERENCE["summary"]["revision"]) != (TARGET, REVISION):
                raise ModelUnavailable from error
            return "replay", [REFERENCE["scores"][sha256(t.encode()).hexdigest()] for t in texts]
        except KeyError:
            raise ModelUnavailable from error


def classify(texts, threshold, encoder=local_encoder):
    start = perf_counter()
    phrases = [match_export(text) for text in texts]
    mid = perf_counter()
    source, scores = score_texts(texts, encoder)
    elapsed = {"rules": round((mid-start)*1000, 3),
               "embedding": round((perf_counter()-mid)*1000, 3) if source == "local" else None}
    results = [
        {"text": text, "phrase": phrase, "rule": bool(phrase), "score": score,
         "semantic": score >= threshold}
        for text, phrase, score in zip(texts, phrases, scores, strict=True)
    ]
    return source, elapsed, results


def compare(db, viewer, day, threshold=DEFAULT_CUT, encoder=local_encoder, *, prefer_store=True):
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold out of range")
    if day is None:
        latest = db.execute("SELECT MAX(as_of) AS day FROM snapshots").fetchone()["day"]
        day = str(latest)
    if not query(db, "SELECT 1 FROM snapshots WHERE as_of = ?", (day,)).fetchone():
        return None

    # Never embed account names, amounts, source IDs or inaccessible text.
    stored = None
    if prefer_store and encoder is local_encoder:
        try:
            stored, ms = vectors.timed(vectors.lookup, db, viewer, day)
        except vectors.Incomplete:
            pass  # Recompute the complete scoped set, never report partial results.
    if stored is None:
        scoped = request_rows(db, viewer, day)
        source, elapsed, results = classify([row["body"] for row in scoped], threshold, encoder)
    else:
        scoped = sorted(stored, key=lambda r: r["record_id"])
        source = "pgvector"
        start = perf_counter()
        results = []
        for row in scoped:
            phrase = match_export(row["body"])
            results.append(dict(text=row["body"], phrase=phrase, rule=bool(phrase),
                                score=row["score"], semantic=row["score"] >= threshold))
        elapsed = {"rules": round((perf_counter()-start)*1000,3), "embedding": None, "lookup": ms}
    for result, row in zip(results, scoped, strict=True):
        result.update({k: row[k] for k in ("account_name", "account_id", "record_id", "thread_id",
                                          "opportunity_id", "stage", "amount_cents")})
    totals = {}
    for method in ("rule", "semantic"):
        ids = [result["record_id"] for result in results if result[method]]
        totals[method] = exposure(db, viewer, day, ids)

    _, _, examples = classify(PRACTICE, threshold, encoder)
    return dict(as_of=day, threshold=threshold, target=TARGET, model=MODEL, dimensions=384,
                source=source, elapsed_ms=elapsed, requests=results, metrics=totals,
                practice=examples, benchmark=REFERENCE["summary"])
