"""Grade a fixed, local replay. No labels are sent to the inference or grouping code."""
from contextlib import closing
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from productsignal import extraction_report as er, extraction as ex, feedback
from productsignal.fixtures import ROOT, read

HERE = Path(__file__).parent


def metrics(examples):
    rows = []
    for key, body, spans, expected in examples:
        for span, truth in zip(spans, expected, strict=True):
            assert span["quote"] and span["quote"] == body[span["start"]:span["end"]]
            rows.append((key + "/" + span["key"], span, truth))
    result = dict(excerpts=len(rows), verified_slices=len(rows))
    for method in ("rule", "model", "kind"):
        observed = [(key, span[method] or "review", truth) for key, span, truth in rows]
        misses = [(key, guess, truth) for key, guess, truth in observed if guess != truth]
        result[method] = dict(correct=len(rows)-len(misses),
            missed=sum(g not in ex.ELIGIBLE and t in ex.ELIGIBLE for _, g, t in observed),
            inappropriate=sum(g in ex.ELIGIBLE and t not in ex.ELIGIBLE for _, g, t in observed),
            reviews=sum(g == "review" for _, g, _ in observed),
            errors=[dict(span=k, predicted=g, expected=t) for k, g, t in misses])
    return result


def grade(groups, ids, truth):
    predicted = set()
    for group in groups:
        items = sorted({ids[m["index"]] for m in group["members"]})
        predicted.update(combinations(items, 2))
    matched = len(predicted & truth)
    return dict(correct=matched, false=len(predicted - truth), missed=len(truth - predicted),
                precision=round(matched / len(predicted), 3) if predicted else None,
                recall=round(matched / len(truth), 3),
                incorrect_pairs=[list(p) for p in sorted(predicted - truth)])


def run():
    for line in (HERE / "frozen.sha256").read_text().splitlines():
        expected, path = line.split()
        if sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Changed example {path}")
    with closing(feedback.fixture()) as db:
        items = feedback.inbox(db, "pm-1", ex.TUESDAY)["items"]
        result = er.report(db, "pm-1")
    records = result["records"]
    assert all(r["mode"] == "replay" for r in records)
    baseline = er.compare(items, records, "rule", read(er.SCORES))
    challenge = read(HERE / "challenge-run.json")
    labels = read(HERE / "dev.json")
    ids = [r["native_id"] for r in records]
    assert set(ids) == set(labels)
    topics = {key: {entry[1] for entry in seq if len(entry) > 1} for key, seq in labels.items()}
    truth = {(a,b) for a,b in combinations(sorted(ids), 2) if topics[a] & topics[b]}
    dev = metrics((key, r["body"], r["signals"], [x[0] for x in labels[key]])
                  for key, r in zip(ids, records, strict=True))
    answers = read(HERE / "challenge-labels.json")
    extra = metrics((key, text, challenge[key]["signals"], answers[key])
                    for key, text in read(HERE / "challenge.json"))
    return dict(development=dev, challenge=extra,
                grouping={"expected":len(truth),
                          "whole":grade(result["whole"], ids, truth),
                          "rule":grade(baseline, ids, truth),
                          "guarded":grade(result["extracted"], ids, truth)})


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
