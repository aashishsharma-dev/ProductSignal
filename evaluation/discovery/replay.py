"""Export exact pair scores only from isolated, authorized synthetic fixtures."""
from productsignal.discovery import SAMPLE_DAY, scores, source_rows, pair, fingerprint
from productsignal.vectors import MODEL_KEY, TOPICS


def export(db):
    result = dict(model=MODEL_KEY, topics=TOPICS, pairs={}, presets={t: {} for t in TOPICS})
    for viewer in ["pm-1", "seller-2"]:
        for day, expanded in [("2027-01-08", False), (SAMPLE_DAY, True)]:
            rows = source_rows(db, viewer, day, expanded)
            links, targets = scores(db, viewer, day, expanded, rows)
            keys = {k: fingerprint(row["body"]) for k, row in rows.items()}
            for (a, b), value in links.items():
                result["pairs"]["/".join(pair(keys[a], keys[b]))] = value
            for topic, values in targets.items():
                result["presets"][topic].update({keys[k]: v for k, v in values.items()})
    return result
