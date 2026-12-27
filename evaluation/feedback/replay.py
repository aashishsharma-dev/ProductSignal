"""Reproduce the local demo's pair scores without embedding labels or identities."""
from contextlib import closing
from datetime import date
from itertools import combinations
import json

from productsignal.embeddings import cosine, local_encoder
from productsignal.feedback import fixture, inbox, FRIDAY
from productsignal.feedback_groups import MODEL_KEY, score_key


def export():
    pairs = {}
    with closing(fixture()) as db:
        for day in (FRIDAY, date(2027, 1, 25)):
            rows = inbox(db, "pm-1", day)["items"]
            texts = [r["body"] for r in rows]
            vectors = local_encoder().encode(texts)
            for i, j in combinations(range(len(texts)), 2):
                pairs[score_key(texts[i], texts[j])] = cosine(vectors[i], vectors[j])
    return {"model": MODEL_KEY, "pairs": pairs}


if __name__ == "__main__":
    print(json.dumps(export(), indent=2, sort_keys=True))
