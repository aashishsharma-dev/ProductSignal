"""Measure the review-only second pass. Run with python -m evaluation.reasoning.run."""
from hashlib import file_digest
import json
import math
from statistics import median
from time import perf_counter

from evaluation.hybrid.run import BASE as PRIOR, verify as verify_prior
from evaluation.semantic.run import grade
from productsignal.fixtures import ROOT, read
from productsignal.hybrid import explain
from productsignal.qwen import MODEL, WEIGHTS, MODEL_SHA, session
from productsignal.reasoning import assess
from productsignal.semantic import classify, DEFAULT_CUT

BASE = ROOT / "evaluation/reasoning"


def verify():
    verify_prior()
    for line in (BASE / "frozen.sha256").read_text().splitlines():
        digest, name = line.split()
        with (ROOT / name).open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Modified frozen file " + name)


def summarize(rows, labels):
    if set(labels) != {r["id"] for r in rows} or len(rows) != len(labels):
        raise ValueError("Invalid label mapping")
    truth = [labels[r["id"]] for r in rows]
    stats = dict(n=len(rows), positives=sum(truth))
    for stage in ("before", "after"):
        reviews = [labels[r["id"]] for r in rows if r[stage] == "review"]
        stats[stage] = dict(reviews=len(reviews), positives_in_review=sum(reviews),
                            **grade(truth, [r[stage] == "include" for r in rows]))
    released = [r for r in rows if r["before"] == "review" and r["after"] != "review"]
    correct = sum(labels[r["id"]] == (r["after"] == "include") for r in released)
    attempts = [r for r in rows if r["attempted"]]
    durations = sorted(r["elapsed_ms"] for r in attempts)
    stats.update(released=len(released), correct=correct, wrong=len(released)-correct,
                 included=sum(r["after"]=="include" for r in released),
                 excluded=sum(r["after"]=="exclude" for r in released),
                 calls=len(attempts), failed=sum(r["answer"] is None for r in attempts),
                 tokens=sum(r["tokens"] or 0 for r in attempts), total_ms=round(sum(durations), 2),
                 median_ms=median(durations) if durations else None,
                 p95_ms=durations[math.ceil(len(durations)*.95)-1] if durations else None)
    return stats


def predict(folder, complete):
    items = read(folder / "inputs.json")
    source, _, predictions = classify([item["text"] for item in items], DEFAULT_CUT)
    if source != "local":
        raise RuntimeError("Re-evaluation requires live MiniLM")
    rows = []
    for item, p in zip(items, predictions, strict=True):
        decision = explain(p)["decision"]
        rows.append(dict(id=item["id"], score=p["score"], rule=p["rule"],
                         **assess(p["text"], decision, complete)))
    return rows


def run():
    verify()
    with WEIGHTS.open("rb") as file:
        if file_digest(file, "sha256").hexdigest() != MODEL_SHA:
            raise ValueError("Unexpected local model")
    start = perf_counter()
    folders = {"original": PRIOR, "challenge": BASE}
    with session() as complete:
        startup = round(1000*(perf_counter()-start), 2)
        predictions = {key: predict(folder, complete) for key,folder in folders.items()}
    # Only after both sets are complete can any grading data be opened.
    prior = read(PRIOR / "first-run.json")["records"]["fresh"]
    for row, old in zip(predictions["original"], prior, strict=True):
        if (row["id"], row["before"], row["rule"]) != (old["id"],old["decision"],old["rule"]):
            raise ValueError("Lesson 5 predictions changed")
    stats = {key: summarize(predictions[key], read(folder/"labels.json")) for key,folder in folders.items()}
    return dict(model=MODEL, threshold=DEFAULT_CUT, startup_ms=startup, api_usd=0, stats=stats, records=predictions)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
