"""Optional grouping preview. Only the current viewer's normalized texts enter comparisons."""
from itertools import combinations
import json

from .discovery import cluster, fingerprint, pair, LIMIT
from .embeddings import cosine, local_encoder
from .fixtures import ROOT
from .vectors import MODEL_KEY

SCORES = ROOT / "productsignal/feedback_scores.json"


def score_key(left, right):
    return "/".join(pair(fingerprint(left), fingerprint(right)))


def preview(items, *, live=False, recorded=None):
    if len(items) > LIMIT:
        return None
    texts = [r["body"] for r in items]
    ids = range(len(texts))
    if live and len(texts) > 1:
        vectors = local_encoder().encode(texts)
        scores = {(i, j): cosine(vectors[i], vectors[j]) for i, j in combinations(ids, 2)}
    else:
        if recorded is None and not SCORES.exists():
            return None
        data = recorded if recorded is not None else json.loads(SCORES.read_text())
        if data["model"] != MODEL_KEY:
            return None
        try:
            scores = {(i, j): data["pairs"][score_key(texts[i], texts[j])]
                      for i, j in combinations(ids, 2)}
        except KeyError:
            return None
    return [dict(indices=list(g), accounts=len({items[i]["account_id"] for i in g}))
            for g in cluster(ids, scores) if len(g) > 1]
