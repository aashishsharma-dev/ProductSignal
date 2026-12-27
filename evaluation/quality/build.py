"""Reproduce the two synthetic evaluations or time fresh local inference."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from productsignal import enterprise, scaled, signal_spans
from productsignal.fixtures import ROOT, read
from productsignal.review_queue import signature
from .grade import grade
from .predict import POLICIES, run

HERE = Path(__file__).parent
OUTPUT = ROOT/"productsignal/quality_report.json"
SCORES = HERE/"challenge.scores.json"
BENCH = HERE/"timings.json"
FROZEN = "911659640e114ed42cc44f2690edd4509893c6c4e92057a2b03ba6ee09b95ff1"


def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")


def inputs():
    manifest = read(HERE/"freeze.json")
    if signature(manifest)!=FROZEN:
        raise ValueError("Unexpected benchmark version")
    audit = enterprise.snapshot()
    if signature(audit)!=manifest["snapshot"]:
        raise ValueError("Enterprise scope or source drift")
    for path,expected in manifest["artifacts"].items():
        if sha256((ROOT/path).read_bytes()).hexdigest()!=expected:
            raise ValueError("Frozen input or policy changed: "+path)
    accounts = {r["account_id"] for r in audit["accounts"]}
    challenge = read(HERE/"challenge.json")
    if any(set(r)!={"id","body","source","account_id"} or r["account_id"] not in accounts for r in challenge):
        raise ValueError("Unexpected input fields or account")
    rows = [dict(r,occurred=audit["weeks"][-1],opportunity_id=None) for r in challenge]
    return dict(audit=audit,challenge=dict(accounts=audit["accounts"],weeks=audit["weeks"][-1:],
                                          feedback=rows,deals=[],cases=[]))


def model_run(data):
    return scaled.record(data,historical=False)


def time_runs(data, repeats=5):
    elapsed = {}
    for key,records in data.items():
        stats = {}
        for policy in POLICIES:
            times = []
            for i in range(repeats+1):
                start = perf_counter()
                scores = None if policy=="keywords" else model_run(records)
                run(records,policy,scores)
                if i:
                    times.append(round((perf_counter()-start)*1000,2))
            stats[policy] = dict(samples=times,ms=median(times))
        elapsed[key] = stats
    return elapsed


def build(live=False):
    data = inputs()
    recordings = {"audit":scaled.recording(),"challenge":read(SCORES)}
    timings = read(BENCH)
    predicted = {}
    for key,d in data.items():
        predictions = {p:run(d,p,recordings[key]) for p in POLICIES}
        if live:
            scores = model_run(d)
            for policy in POLICIES:
                if run(d,policy,scores)!=predictions[policy]:
                    raise ValueError("Live output differs from replay on "+key+" / "+policy)
        predicted[key] = predictions
    # The prediction pass is over. Only the scorer can see expected outcomes.
    rubric = read(HERE/"rubric.json")
    sets = {}
    for key,d in data.items():
        answers = read(HERE/(key+".labels.json"))
        scores = {p:grade(d,preds,answers,rubric) for p,preds in predicted[key].items()}
        picks = signal_spans.inspect(d)
        records = {r["id"]:dict(account=r["account_id"],source=r["source"],body=r["body"],
                                  gold=answers[r["id"]],selection=picks[r["id"]].kind,
                                  excerpt=picks[r["id"]].quote,deal=r["opportunity_id"])
                   for r in d["feedback"]}
        sets[key] = dict(results=scores,records=records,timing=timings[key],
                         accounts=len({r["account"] for r in records.values()}))
    report = dict(freeze=FROZEN,model=scaled.MODEL_KEY,scope=signature(data["audit"]),
                  methods=POLICIES,rubric=rubric,sets=sets)
    return dict(version=1,digest=signature(report),report=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="Compare installed MiniLM to recorded predictions")
    parser.add_argument("--time",action="store_true",help="Time five new runs without changing the archive")
    parser.add_argument("--csv",action="store_true",help="Output a metric summary")
    args = parser.parse_args()
    packet = build(args.live)
    if packet!=read(OUTPUT):
        raise SystemExit("Quality report drift. Inspect differences before replacing a recorded artifact.")
    if args.time:
        print(json.dumps(time_runs(inputs()),indent=2))
        return
    writer = csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(["dataset","method","pair_precision","pair_recall","pair_f1","false_joins",
                     "missed_pairs","account_f1","grouped","groups","potential_misroutes","median_ms"])
    for key,d in packet["report"]["sets"].items():
        for name,g in d["results"].items():
            p = g["pairs"]
            writer.writerow([key,name,p["precision"],p["recall"],p["f1"],p["fp"],p["fn"],
                             g["accounts"]["f1"],g["grouped"],len(g["candidates"]),g["misroute"],
                             d["timing"][name]["ms"]])


if __name__=="__main__":
    main()
