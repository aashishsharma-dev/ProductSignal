"""Evaluate both classifiers from identical text, opening answers only after prediction."""
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from productsignal.embeddings import MODEL, REVISION, TARGET, local_encoder
from productsignal.excel import match_export

BASE = Path(__file__).resolve().parent


def read(file):
    return json.loads((BASE / file).read_text())


def grade(truth, predictions):
    pairs = list(zip(truth, predictions, strict=True))
    tp = sum(x and y for x, y in pairs)
    fp = sum(not x and y for x, y in pairs)
    fn = sum(x and not y for x, y in pairs)
    tn = len(pairs) - tp - fp - fn
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None,
                accuracy=(tp+tn)/len(pairs))


def calibrate(labels, scores):
    def rank(cut):
        metrics = grade(labels, [x >= cut for x in scores])
        return (metrics["f1"] or 0, metrics["precision"] or 0, cut)
    return max((i/100 for i in range(1, 101)), key=rank)


def evaluate():
    for line in (BASE / "frozen.sha256").read_text().splitlines():
        expected, file = line.split()
        if sha256((BASE / file).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed benchmark file {file}")
    protocol = read("protocol.json")
    if (MODEL, REVISION, TARGET) != tuple(protocol[k] for k in ("model", "revision", "target")):
        raise ValueError("Runtime and frozen experiment disagree")
    start = perf_counter()
    encoder = local_encoder()
    run = dict(model=MODEL, revision=REVISION, target=TARGET,
               startup_ms=round(1000*(perf_counter()-start), 2), api_usd=0)
    details = {}
    for split in ("dev", "held-out"):
        items = read(f"{split}/inputs.json")
        texts = [row["text"] for row in items]
        start = perf_counter()
        rules = [bool(match_export(t)) for t in texts]
        middle = perf_counter()
        scores = encoder.scores(texts)
        end = perf_counter()
        if split == "held-out":
            predicted = [s >= run["threshold"] for s in scores]
        labels = read(f"{split}/labels.json")
        if len(labels) != len(items) or set(labels) != {r["id"] for r in items}:
            raise ValueError("Mismatched labels")
        truth = [labels[r["id"]] for r in items]
        if split == "dev":
            run["threshold"] = calibrate(truth, scores)
            predicted = [s >= run["threshold"] for s in scores]
        run[split] = dict(n=len(items), rules=grade(truth, rules), semantic=grade(truth, predicted),
                          rules_ms=round((middle-start)*1000, 4), semantic_ms=round((end-middle)*1000, 3))
        details[split] = [dict(id=item["id"], rule=r, cosine=s, semantic=p, expected=y)
                          for item, r, s, p, y in zip(items, rules, scores, predicted, truth, strict=True)]
    return run, details


if __name__ == "__main__":
    summary, rows = evaluate()
    print(json.dumps(summary, indent=2))
    print(json.dumps(rows))
