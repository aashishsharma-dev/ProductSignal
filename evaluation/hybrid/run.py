"""Re-score two frozen sets. Keep individual outcomes out of the API."""
from hashlib import sha256
import json
from time import perf_counter

from evaluation.semantic.run import grade
from productsignal.embeddings import REVISION, TARGET, local_encoder
from productsignal.fixtures import ROOT, read
from productsignal.intent import validate
from productsignal.semantic import DEFAULT_CUT, classify

BASE = ROOT / "evaluation" / "hybrid"
OLD = BASE.parent / "semantic"


def verify():
    for base, root in [(BASE, ROOT), (OLD, OLD)]:
        for line in (base / "frozen.sha256").read_text().splitlines():
            digest, name = line.split()
            if sha256((root / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"Changed file {name}")
    policy = read(BASE / "protocol.json")
    if (policy["threshold"], policy["revision"], read(OLD / "protocol.json")["target"]) != (
            DEFAULT_CUT, REVISION, TARGET):
        raise ValueError("Frozen model configuration mismatch")


def summarize(rows, labels):
    if len(rows) != len(labels) or set(labels) != {r["id"] for r in rows}:
        raise ValueError("Mismatched labels")
    truth = [labels[r["id"]] for r in rows]
    report = {k: grade(truth, [r[k] for r in rows]) for k in ("rule", "semantic", "union", "validated")}
    reviews = [labels[r["id"]] for r in rows if r["decision"] == "review"]
    return dict(n=len(rows), positives=sum(truth), reviews=len(reviews),
                positives_in_review=sum(reviews), **report)


def run():
    verify()
    local_encoder()  # Warm startup separately.
    report = {"threshold": DEFAULT_CUT}
    records, times = {}, {}
    for name, folder in [("regression", OLD / "held-out"), ("fresh", BASE)]:
        items = read(folder / "inputs.json")
        source, timing, predictions = classify([r["text"] for r in items], DEFAULT_CUT)
        if source != "local":
            raise RuntimeError("A fresh run requires the live local model.")
        start = perf_counter()
        decisions = [validate(p["text"], p["rule"], p["semantic"]) for p in predictions]
        timing["validation"] = round(1000 * (perf_counter() - start), 3)
        times[name] = timing
        rows = [dict(id=item["id"], rule=p["rule"], semantic=p["semantic"], score=p["score"],
                     union=d["candidate"], decision=d["decision"], validated=d["decision"] == "include")
                for item, p, d in zip(items, predictions, decisions, strict=True)]
        records[name] = rows
        report[name] = summarize(rows, read(folder / "labels.json"))
    return dict(summary=report, records=records, batch_ms=times, api_usd=0)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
