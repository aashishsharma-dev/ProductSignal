"""Record only the extra local model outputs needed for the weekly simulation."""
from contextlib import closing
from datetime import date
from itertools import combinations
import json

from productsignal import feedback, extraction as ex, extraction_report as er
from productsignal.embeddings import local_encoder, cosine
from productsignal.feedback_groups import score_key
from productsignal.fixtures import read
from productsignal.second_pass import on_demand


def record():
    existing = read(er.REPLAY)
    scores = read(er.SCORES)
    extra, pairs = {}, {}
    with closing(feedback.fixture(review=True)) as db, on_demand() as complete:
        records = feedback.inbox(db, "pm-1", date(2027, 2, 9))["items"]
        texts = []
        for item in records:
            body = item["body"]
            spans = ex.split(body)
            key = ex.cache_key(body, spans)
            if key not in existing:
                extra[key] = ex.predict(body, complete)
            texts.extend(s.quote for s in spans)
    vectors = local_encoder().encode(texts)
    for i,j in combinations(range(len(texts)), 2):
        key = score_key(texts[i], texts[j])
        if key not in scores["pairs"]:
            pairs[key] = cosine(vectors[i], vectors[j])
    return dict(model=scores["model"], labels=extra, pairs=pairs)


if __name__ == "__main__":
    print(json.dumps(record(), sort_keys=True, indent=2))
