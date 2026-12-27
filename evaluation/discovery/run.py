"""Compare grouping methods using the same permitted requests. Run from the repository root."""
from contextlib import closing
from hashlib import sha256
from itertools import combinations
import json

from productsignal.discovery import discover
from productsignal.fixtures import offline, read, ROOT

HERE = ROOT / "evaluation/discovery"


def pairs(groups):
    return {pair for group in groups for pair in combinations(sorted(group), 2)}


def grade(predicted, expected):
    tp = len(predicted & expected)
    return dict(tp=tp, fp=len(predicted - expected), fn=len(expected - predicted),
                precision=round(tp / len(predicted), 4) if predicted else None,
                recall=round(tp / len(expected), 4) if expected else None)


def evaluate(report, labels):
    grouped = report["signals"] + report["below_minimum"]
    rows = {r["record_id"]: r for r in report["singletons"]}
    rows.update({r["record_id"]: r for g in grouped for r in g["evidence"]})
    if sorted(sum(labels.values(), [])) != sorted(rows):
        raise ValueError("Expected and observed source IDs disagree")
    expected = [set(ids) for k, ids in labels.items() if k != "singletons"]
    observed = [{r["record_id"] for r in g["evidence"]} for g in grouped]
    qualifying = [g for g in expected if len({rows[i]["account_id"] for i in g}) >= report["minimum"]]
    result = dict(floor=report["floor"], expected_signals=len(qualifying))
    new = {k for k, r in rows.items() if r["extra"]}
    for name, groups in [("presets", list(map(set, report["preset_matches"].values()))),
                         ("clustering", observed)]:
        found = [g for g in groups if len({rows[i]["account_id"] for i in g}) >= report["minimum"]]
        predicted, truth = pairs(groups), pairs(expected)
        result[name] = dict(all_pairs=grade(predicted, truth),
                            new_only=grade(predicted & pairs([new]), truth & pairs([new])),
                            false_pairs=[list(p) for p in sorted(predicted - truth)],
                            missed=[list(p) for p in sorted(truth - predicted)],
                            candidates=len(found), exact=sum(g in found for g in qualifying))
    return result


def run():
    for line in (HERE / "frozen.sha256").read_text().splitlines():
        expected, path = line.split()
        if sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Frozen file changed {path}")
    with closing(offline(expanded=True)) as db:
        reports = [discover(db, "pm-1", floor=f) for f in (.36, .30, .50)]
    labels = read(HERE / "groups.json")
    return [evaluate(report, labels) for report in reports]


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
