"""Compare two release policies using the same saved predictions. Reserve a third set."""
from hashlib import file_digest
import json
from time import perf_counter

from evaluation.reasoning.run import BASE, PRIOR, predict, read, session, summarize, verify, WEIGHTS, MODEL_SHA
from productsignal.caution import cautious
from productsignal.fixtures import ROOT
from productsignal.intent import validate
from productsignal.semantic import DEFAULT_CUT

AUDIT = BASE / "audit"
REFERENCE = ROOT / "productsignal/reasoning_report.json"


def verify_audit():
    verify()
    for line in (AUDIT / "frozen.sha256").read_text().splitlines():
        digest, name = line.split()
        with (ROOT / name).open("rb") as f:
            if file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("Modified audit file " + name)


def audit():
    verify_audit()
    with WEIGHTS.open("rb") as f:
        if file_digest(f, "sha256").hexdigest() != MODEL_SHA:
            raise ValueError("Unexpected model")
    start = perf_counter()
    with session() as complete:
        startup = round((perf_counter()-start)*1000,2)
        rows = predict(AUDIT, complete)
    return dict(startup_ms=startup, records=rows)


def report():
    verify_audit()
    first = read(BASE / "first-run.json")
    later = read(AUDIT / "first-run.json")
    sets = dict(first["records"], audit=later["records"])
    output = dict(model=first["model"], threshold=DEFAULT_CUT, sets={})
    for name, folder in [("original",PRIOR),("challenge",BASE),("audit",AUDIT)]:
        inputs = read(folder / "inputs.json")
        rows = sets[name]
        adjusted = []
        for item, row in zip(inputs, rows, strict=True):
            if item["id"] != row["id"]:
                raise ValueError("Prediction order changed")
            adjusted.append(cautious(item["text"], row))
        labels = read(folder / "labels.json")
        standard = summarize(rows, labels)
        guarded = summarize(adjusted, labels)
        cases = []
        for item, row, guard in zip(inputs, rows, adjusted, strict=True):
            if row["before"] != "review":
                continue
            text = item["text"]
            initial = validate(text,row["rule"],row["score"] >= DEFAULT_CUT)
            case = dict(id=item["id"], text=text, score=row["score"], baseline=initial["reason"],
                        answer=row["answer"], elapsed_ms=row["elapsed_ms"])
            for key, outcome in [("standard",row),("cautious",guard)]:
                decision = outcome["after"]
                correct = (decision == "include") == labels[row["id"]]
                case[key] = dict(decision=decision, reason=outcome["reason"],
                                 grade="Pending" if decision=="review" else "Correct" if correct else "Error")
            cases.append(case)
        output["sets"][name] = dict(standard=standard, cautious=guarded, cases=cases)
    return output


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
