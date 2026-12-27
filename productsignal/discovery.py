"""Small-batch complete-link clustering. Only the comparison path uses preset topics."""
from itertools import combinations
from math import isfinite
from statistics import mean
import sqlite3

from .checks import exposure
from .intent import validate
from .fixtures import ROOT, SQL, SAMPLE_DAY, query, read
from .vectors import MODEL_KEY, TOPICS, Incomplete, digest

PAIR_SQL = (SQL / "discovery_pairs.sql").read_text()
FLOOR = .36
PRESET_CUT = .42
MIN_ACCOUNTS = 3
LIMIT = 100


def source_rows(db, viewer, day, expanded):
    rows = query(db, """
        SELECT r.record_id, r.account_id, a.name AS account_name, r.body,
               r.opportunity_id, o.amount_cents, o.stage, r.extra
        FROM visible_discovery r JOIN accounts a ON a.account_id=r.account_id
        LEFT JOIN opportunities o ON o.account_id=r.account_id
          AND o.as_of=r.as_of AND o.opportunity_id=r.opportunity_id
        WHERE r.viewer_id=? AND r.as_of=? AND r.extra<=?
        ORDER BY r.record_id
    """, (viewer, day, int(expanded))).fetchall()
    if len(rows) > LIMIT:
        raise Incomplete("Use a smaller batch for exact clustering.")
    result = {r["record_id"]: dict(r) for r in rows}
    if len(result) != len(rows):
        raise Incomplete("Conflicting source identities.")
    return result


def pair(a, b):
    return (a, b) if a < b else (b, a)


def fingerprint(text):
    return digest(text).hex()


def scores(db, viewer, day, expanded, rows):
    """Never substitute a missing vector or guess a score for new fixture text."""
    pairs, presets = {}, {topic: {} for topic in TOPICS}
    if isinstance(db,sqlite3.Connection):
        data = read(ROOT / "productsignal/discovery_replay.json")
        if data["model"] != MODEL_KEY or data["topics"] != TOPICS:
            raise Incomplete("Incompatible recorded scores.")
        keys = {k: fingerprint(r["body"]) for k,r in rows.items()}
        try:
            for a, b in combinations(rows, 2):
                pairs[pair(a, b)] = data["pairs"]["/".join(pair(keys[a], keys[b]))]
            for t in TOPICS:
                presets[t] = {k: data["presets"][t][h] for k,h in keys.items()}
        except KeyError as error:
            raise Incomplete("No exact replay for this text.") from error
    else:
        params = dict(viewer=viewer, day=day, expanded=int(expanded), model=MODEL_KEY,
                      topics=list(TOPICS), hashes=[digest(t) for t in TOPICS.values()])
        for row in db.execute(PAIR_SQL, params):
            a, b, score = row["lhs"], row["rhs"], row["score"]
            if score is None or not isfinite(score):
                raise Incomplete("Missing or invalid embedding. Refresh vectors.")
            value = round(max(-1.0, min(1.0, score)), 6)
            if row["preset"]:
                presets[b][a] = value
            elif a != b:
                pairs[pair(a, b)] = value
    expected = len(rows) * (len(rows) - 1) // 2
    if len(pairs) != expected or any(set(r) != set(rows) for r in presets.values()):
        raise Incomplete("Incomplete similarity scores.")
    return pairs, presets


def cluster(ids, similarities, floor=FLOOR):
    """Merge the closest two groups, requiring every cross-pair to clear the floor."""
    def weakest(left, right):
        return min(similarities[pair(a, b)] for a in left for b in right)

    groups = [(k,) for k in sorted(ids)]
    while len(groups) > 1:
        # Sorted IDs break ties. No preset scores, labels or amounts enter the merge.
        left, right = max(combinations(groups, 2), key=lambda g: weakest(*g))
        if weakest(left, right) < floor:
            break
        groups.remove(left)
        groups.remove(right)
        groups.append(tuple(sorted(left + right)))
        groups.sort()
    return groups


def representative(group, similarities):
    """Medoid, the actual request with the highest mean similarity to its peers."""
    def average(a):
        return mean(similarities[pair(a, b)] for b in group if b != a)

    return max(sorted(group), key=average)


def describe(db, viewer, day, expanded, group, rows, pairs):
    metrics = exposure(db, viewer, day, group, discovery=expanded)
    center = representative(group, pairs)
    links = sorted((pairs[pair(a, b)], a, b) for a, b in combinations(group, 2))
    matches = [t for t in TOPICS if any(t in rows[k]["presets"] for k in group)]
    return dict(
        representative=center, excerpt=rows[center]["body"], metrics=metrics,
        presets=matches, evidence=[rows[k] for k in group], weakest=links[0][0],
        links=[dict(score=s, left=a, right=b) for s, a, b in links],
    )


def discover(db, viewer, *, expanded=True, day=SAMPLE_DAY, floor=FLOOR, minimum=MIN_ACCOUNTS):
    if not 0 <= floor <= 1 or minimum < 2:
        raise ValueError("Invalid grouping settings.")
    if not query(db, "SELECT 1 FROM snapshots WHERE as_of=?", (day,)).fetchone():
        return None
    if expanded and day != SAMPLE_DAY:
        raise ValueError("Extra examples only exist for January 15.")
    rows = source_rows(db, viewer, day, expanded)
    pairs, presets = scores(db, viewer, day, expanded, rows)
    groups = cluster(rows, pairs, floor)

    # Known-topic audit only. This never changes membership or pair scores.
    hits = {t: sorted(k for k, s in values.items() if s >= PRESET_CUT)
            for t, values in presets.items()}
    for key, row in rows.items():
        row["presets"] = [t for t, ids in hits.items() if key in ids]
        row["export_check"] = None
        if "excel" in row["presets"]:
            row["export_check"] = validate(row["body"], rule=False, semantic=True)

    signals, small, singles = [], [], []
    for group in groups:
        if len(group) == 1:
            singles.append(rows[group[0]])
            continue
        candidate = describe(db, viewer, day, expanded, group, rows, pairs)
        if candidate["metrics"]["accounts"] >= minimum:
            signals.append(candidate)
        else:
            small.append(candidate)
    signals.sort(key=lambda g: (-g["metrics"]["accounts"], -g["weakest"], g["representative"]))
    return dict(as_of=day, expanded=expanded, floor=floor, minimum=minimum,
                source="replay" if isinstance(db, sqlite3.Connection) else "pgvector",
                requests=len(rows), comparisons=len(pairs), signals=signals,
                below_minimum=small, singletons=singles, preset_matches=hits, preset_cut=PRESET_CUT)
