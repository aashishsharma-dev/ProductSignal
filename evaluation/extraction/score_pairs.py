"""Record exact, transferable pair scores on each authorized synthetic snapshot."""
from contextlib import closing
from datetime import date
from itertools import combinations
import json

from productsignal import feedback, extraction
from productsignal.embeddings import cosine, local_encoder
from productsignal.feedback_groups import MODEL_KEY, score_key


def export():
    pairs = {}
    with closing(feedback.fixture()) as db:
        for day in (feedback.FRIDAY, date(2027, 1, 25), extraction.TUESDAY):
            records = feedback.inbox(db, "pm-1", day)["items"]
            for texts in ([r["body"] for r in records],
                          [s.quote for r in records for s in extraction.split(r["body"])]):
                vectors = local_encoder().encode(texts)
                for i, j in combinations(range(len(texts)), 2):
                    pairs[score_key(texts[i], texts[j])] = cosine(vectors[i], vectors[j])
    return dict(model=MODEL_KEY, pairs=pairs)


if __name__ == "__main__":
    print(json.dumps(export(), sort_keys=True, indent=2))
