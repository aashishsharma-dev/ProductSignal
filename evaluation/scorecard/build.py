"""Regrade saved synthetic runs without loading a model or opening the live PM queue."""
import argparse
from contextlib import closing
import json
from math import ceil, isfinite
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

from evaluation.discovery import run as discovery
from evaluation.extraction import run as extraction
from evaluation.knowledge import run as knowledge
from evaluation.reasoning import compare
from evaluation.semantic.run import grade
from productsignal import scorecard, review_queue
from productsignal.caution import cautious
from productsignal.excel import match_export
from productsignal.fixtures import DATA, ROOT, SAMPLE_DAY, offline, read
from productsignal.discovery import source_rows
from productsignal.intent import validate
from productsignal.reasoning import assess
from productsignal.semantic import DEFAULT_CUT

LAB = ROOT / "evaluation"
GROUPS = {"audit": compare.AUDIT, "original": compare.PRIOR, "challenge": compare.BASE}


def checked(condition, message):
    if not condition:
        raise ValueError(message)


def check_ids(ids, labels):
    checked(len(ids) == len(set(ids)) and set(ids) == set(labels), "Missing or duplicate case IDs")


def replay(items, records):
    """Validate saved scores and replay each policy on the same recorded answer."""
    predictions = []
    for item, row in zip(items, records, strict=True):
        case, text = item["id"], item["text"]
        checked(case == row["id"] and set(item) == {"id", "text"}, "Misaligned prediction")
        score, rule = row["score"], bool(match_export(text))
        checked(isfinite(score) and -1 <= score <= 1 and rule == row["rule"], "Invalid matcher result")
        baseline = validate(text, rule, score >= DEFAULT_CUT)
        checked(row["before"] == baseline["decision"], "First pass changed")
        standard = assess(text, row["before"], lambda *_: (row["raw"], row["tokens"]))
        checked(all(standard[k] == row[k] for k in ("answer", "after", "reason", "attempted")),
                "Second pass changed")
        guarded = cautious(text, standard)
        choices = {"rules": "include" if rule else "exclude",
                   "minilm": "include" if score >= DEFAULT_CUT else "exclude",
                   "baseline": row["before"], "standard": standard["after"], "cautious": guarded["after"]}
        reasons = dict(baseline=baseline["reason"], standard=standard["reason"], cautious=guarded["reason"])
        predictions.append(dict(id=case, text=text, score=score, choices=choices, reasons=reasons,
                                model=row["answer"], ms=row["elapsed_ms"] if row["attempted"] else None,
                                tokens=row["tokens"]))
    return predictions


def metrics(cases, method):
    """Separate deferred items from errors. Count only includes for automatic recall."""
    truth = [c["expected"] for c in cases]
    votes = [c["choices"][method] for c in cases]
    result = grade(truth, [v == "include" for v in votes])
    deferred = [y for y, v in zip(truth, votes) if v == "review"]
    errors = result["fp"] + result["fn"] - sum(deferred)
    decided = len(votes) - len(deferred)
    return {k: result[k] for k in ("tp", "fp", "fn", "precision", "recall", "f1")} | dict(
        reviews=len(deferred), held_positive=sum(deferred), decided=decided, errors=errors,
        decided_accuracy=(decided-errors)/decided if decided else None)


def reviews():
    compare.verify_audit()
    first = read(compare.BASE / "first-run.json")
    final = read(compare.AUDIT / "first-run.json")
    checked(first["threshold"] == DEFAULT_CUT, "Frozen threshold changed")
    rows = {**first["records"], "audit": final["records"]}
    groups = {}
    for name, folder in GROUPS.items():
        cases = replay(read(folder / "inputs.json"), rows[name])
        labels = read(folder / "labels.json")
        check_ids([c["id"] for c in cases], labels)
        checked(all(type(v) is bool for v in labels.values()), "Expected binary labels")
        for case in cases:
            case["expected"] = labels[case["id"]]
        groups[name] = dict(cases=cases, positives=sum(labels.values()),
                            methods={k: metrics(cases,k) for k in cases[0]["choices"]})
    # Reconcile independently with the existing Lesson 6 grader.
    original = compare.report()
    for name, group in groups.items():
        for method in ("standard", "cautious"):
            prior = original["sets"][name][method]
            summary = group["methods"][method]
            checked(all(prior["after"][k] == summary[k] for k in
                        ("tp", "fp", "fn", "reviews", "precision", "recall", "f1")), "Grader disagreement")
            summary.update(correct=prior["correct"], wrong=prior["wrong"], released=prior["released"])
        timing = original["sets"][name]["standard"]
        group["runtime"] = {k: timing[k] for k in
                            ("calls", "tokens", "total_ms", "median_ms", "p95_ms", "failed")}
    return dict(model=first["model"], threshold=DEFAULT_CUT, groups=groups)


def retrieval():
    predictions, _ = knowledge.predict()
    inputs = read(knowledge.HERE / "questions.json")
    labels = read(knowledge.HERE / "labels.json")
    check_ids([r[0] for r in inputs], labels)
    check_ids(list(predictions), labels)
    results = {}
    for prefix, split in (("R", "reserved"), ("D", "development")):
        cases = []
        for key, day, question in inputs:
            if not key.startswith(prefix):
                continue
            p = predictions[key]
            cases.append(dict(id=key, date=day, text=question, expected=labels[key],
                              lexical=p["lexical"], hits=p["hybrid"], selected=p["selected"]))
        known = [c for c in cases if c["expected"]]
        unknown = [c for c in cases if not c["expected"]]
        results[split] = dict(cases=cases, known=len(known), unknown=len(unknown),
            lexical=sum(c["expected"] == c["lexical"] for c in known),
            first=sum(c["hits"][:1] == [c["expected"]] for c in known),
            top3=sum(c["expected"] in c["hits"] for c in known),
            cited=sum(c["selected"] == c["expected"] for c in known),
            abstained=sum(c["selected"] is None for c in unknown),
            unsupported=sum(c["selected"] is not None and c["selected"] != c["expected"] for c in cases))
    checked(sum(len(r["cases"]) for r in results.values()) == len(inputs), "Unexpected retrieval split")
    return results


def classification():
    # Publish just the separate, account-free challenge texts.
    stats = extraction.run()["challenge"]
    root = extraction.HERE
    messages = read(root / "challenge.json")
    recorded = read(root / "challenge-run.json")
    labels = read(root / "challenge-labels.json")
    check_ids([k for k,_ in messages], labels)
    check_ids(list(recorded), labels)
    cases = []
    for key, text in messages:
        for span, expected in zip(recorded[key]["signals"], labels[key], strict=True):
            checked(text[span["start"]:span["end"]] == span["quote"], "Changed quote")
            cases.append(dict(id=key+"/"+span["key"], text=span["quote"], expected=expected,
                              rule=span["rule"], model=span["model"] or "review", kind=span["kind"],
                              note=span["note"] or recorded[key]["reason"]))
    return dict(cases=cases, messages=len(messages),
                correct={m: stats[m]["correct"] for m in ("rule","model","kind")})


def grouping():
    results = discovery.run()
    checked(results == read(discovery.HERE/"first-run.json"), "Grouping replay changed")
    with closing(offline(expanded=True)) as db:
        count = len(source_rows(db, "pm-1", SAMPLE_DAY, True))
    def compact(method):
        return dict(**method["all_pairs"], exact=method["exact"])
    return dict(requests=count, expected=results[0]["expected_signals"],
                presets=compact(results[0]["presets"]),
                trials=[dict(floor=r["floor"], **compact(r["clustering"])) for r in results])


def ranking():
    data = read(LAB / "vectors/first-run.json")
    n = data["repeats"]
    output = {}
    for method, row in data["rank_ms"].items():
        values = sorted(row["samples_ms"])
        checked(len(values) == n and all(isfinite(x) and x >= 0 for x in values), "Invalid timings")
        output[method] = dict(median=median(values), p95=values[ceil(n*.95)-1])
    sample = next(r for r in data["parity"] if r["topic"] == data["topic"] and r["day"] == data["day"])
    return dict(trials=n, requests=sample["rows"], methods=output)


def build():
    scope = review_queue.signature(sorted(read(DATA/"catalog.json")["grants"]["pm-1"]))
    report = dict(reviews=reviews(), retrieval=retrieval(), classification=classification(),
                  grouping=grouping(), ranking=ranking(), scope=scope)
    return dict(version=1, digest=review_queue.signature(report), report=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Replace the derived display report after grading")
    args = parser.parse_args()
    packet = build()
    if args.write:
        with NamedTemporaryFile("w", dir=scorecard.PATH.parent, delete=False, encoding="utf-8") as out:
            json.dump(packet, out, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
            out.write("\n")
        Path(out.name).replace(scorecard.PATH)
    checked(packet == scorecard.load(), "Display report differs from replay. Inspect the changes.")
    print("Verified scorecard", packet["digest"][:12])
    for name, group in packet["report"]["reviews"]["groups"].items():
        m = group["methods"]
        print(name, "reviews", m["baseline"]["reviews"], "->", m["cautious"]["reviews"],
              "new errors", m["cautious"]["wrong"])


if __name__ == "__main__":
    main()
