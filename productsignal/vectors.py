"""Content-addressed MiniLM storage and exact search on approved request text."""
from hashlib import sha256
import json
import sqlite3
from time import perf_counter

from .checks import exposure
from .embeddings import MODEL, REVISION, TARGET, cosine, local_encoder
from .excel import request_rows
from .fixtures import SQL, query

MODEL_KEY = f"{MODEL}@{REVISION}:masked-mean:unit:256:v1"
TOPICS = {
    "excel": TARGET,
    "security": "Send the customer our approved cloud security overview document for their security review.",
    "greeting": "Customize the greeting on the console with the company mascot for a special event.",
}
SEARCH = (SQL / "vector_search.sql").read_text()


class Incomplete(Exception):
    """A partial or stale index must never produce a partial business total."""


def enabled(db):
    if isinstance(db, sqlite3.Connection):
        return False
    return db.execute("SELECT to_regclass('request_vectors') IS NOT NULL AS ok").fetchone()["ok"]


def digest(text):
    return sha256(text.encode("utf-8")).digest()


def prepare(db, viewer, encoder=local_encoder, model=MODEL_KEY, *, expanded=False):
    """Write only missing vectors. The query targets never contain customer data."""
    if not enabled(db):
        return None
    counts = []
    with db.transaction():
        # Serialize refreshes across local importers. An interrupted write rolls back.
        db.execute("SELECT pg_advisory_xact_lock(7012384)")
        missing = [t for t in TOPICS.values() if not db.execute(
            "SELECT 1 FROM query_vectors WHERE model_key=%s AND query_hash=%s",
            (model, digest(t))).fetchone()]
        if missing:
            engine = encoder()
            for text in missing:
                vector = engine.target if text == TARGET else engine.encode([text])[0]
                db.execute("INSERT INTO query_vectors VALUES (%s,%s,%s::vector)",
                           (model, digest(text), json.dumps(vector.tolist(),allow_nan=False)))
        source = "visible_discovery" if expanded else "(SELECT * FROM visible_records WHERE source='request') AS inputs"
        for snapshot in db.execute("SELECT as_of FROM snapshots ORDER BY as_of").fetchall():
            day = snapshot["as_of"]
            rows = db.execute(f"""
                WITH scoped AS MATERIALIZED (
                    SELECT DISTINCT account_id, body, sha256(convert_to(body,'UTF8')) AS hash
                    FROM {source} WHERE viewer_id=%s AND as_of=%s
                )
                SELECT s.*, v.embedding IS NULL AS needed
                FROM scoped s LEFT JOIN request_vectors v
                  ON v.model_key=%s AND v.account_id=s.account_id AND v.body_hash=s.hash
                ORDER BY s.account_id, s.hash
            """, (viewer, day, model)).fetchall()
            new = [r for r in rows if r["needed"]]
            if new:
                vectors = encoder().encode([r["body"] for r in new])
                with db.cursor() as cursor:
                    cursor.executemany("""
                        INSERT INTO request_vectors(account_id,model_key,body_hash,embedding)
                        VALUES (%s,%s,%s,%s::vector)
                    """, [(r["account_id"],model,r["hash"],json.dumps(v.tolist(),allow_nan=False))
                          for r,v in zip(new,vectors,strict=True)])
            counts.append(dict(day=str(day), created=len(new), reused=len(rows)-len(new)))
    return dict(requests=counts, queries_created=len(missing))


def lookup(db, viewer, day, topic="excel", model=MODEL_KEY):
    if not enabled(db):
        raise Incomplete("Stored search requires PostgreSQL and pgvector")
    params = dict(viewer=viewer,day=day,model=model,target=digest(TOPICS[topic]))
    rows = db.execute(SEARCH, params).fetchall()
    for r in rows:
        if r["similarity"] is None:
            raise Incomplete("Missing or stale vector. Restart the API to refresh.")
        r["score"] = round(max(-1., min(1., r.pop("similarity"))), 6)
    return rows


def python_search(db, viewer, day, target, encoder=local_encoder):
    """Previous approach, with an already encoded query for a fair comparison."""
    rows = request_rows(db, viewer, day)
    if rows:
        vectors = encoder().encode([r["body"] for r in rows])
        for row, vector in zip(rows, vectors, strict=True):
            row["score"] = cosine(vector, target)
    return sorted(rows, key=lambda r: (-r["score"],r["record_id"]))


def timed(search, *args):
    start = perf_counter()
    rows = search(*args)
    return rows, round((perf_counter()-start)*1000, 3)


def selection(db, viewer, day, rows, threshold):
    ids = [r["record_id"] for r in rows if r["score"] >= threshold]
    return {"ids":ids, "metrics":exposure(db,viewer,day,ids)}


def search(db, viewer, day, topic, threshold, compare=False, encoder=local_encoder):
    """Compute candidate totals using the same scoped exposure SQL in both paths."""
    if day is None:
        day = str(db.execute("SELECT max(as_of) AS day FROM snapshots").fetchone()["day"])
    if not query(db,"SELECT 1 FROM snapshots WHERE as_of=?",(day,)).fetchone():
        return None
    if topic not in TOPICS or not 0 <= threshold <= 1:
        raise ValueError("Unknown topic or invalid cutoff")
    rows, elapsed = timed(lookup,db,viewer,day,topic)
    pg = dict(**selection(db,viewer,day,rows,threshold), elapsed_ms=elapsed, encoded=0)
    reference, scores, status = None, {}, "off"
    if compare:
        try:
            engine = encoder()
            target = engine.target if topic=="excel" else engine.encode([TOPICS[topic]])[0]
            baseline, latency = timed(python_search,db,viewer,day,target,encoder)
            scores = {r["record_id"]:r["score"] for r in baseline}
            reference = dict(**selection(db,viewer,day,baseline,threshold),
                             elapsed_ms=latency,encoded=len(baseline))
            status = "measured"
        except (ImportError, OSError, ValueError, RuntimeError):
            status = "unavailable"
    for row in rows:
        row["python_score"] = scores.get(row["record_id"])
    return dict(as_of=day,topic=topic,target=TOPICS[topic],threshold=threshold,
                dimensions=384,model=MODEL_KEY,pgvector=pg,python=reference,
                comparison=status,requests=rows)
