"""Exact discovery on scoped synthetic excerpts. Inference is optional at replay time."""
from collections import Counter, defaultdict
from hashlib import sha256
from heapq import heappop, heappush
from itertools import combinations
import json
from pathlib import Path

from . import enterprise, signal_spans as spans
from .embeddings import local_encoder
from .vectors import MODEL_KEY, Incomplete

RECORDING = Path(__file__).with_name("scale_scores.json")
SCALE = 10000
FLOOR = 3600
SEED_FLOOR = 4000
MIN_ACCOUNTS = 3
MAX_PHRASES = 512


def digest(text):
    return sha256(text.encode()).hexdigest()


def scope(data):
    return digest("\n".join(sorted(r["account_id"] for r in data["accounts"])))


def record(data, encoder=local_encoder, *, historical=True):
    # A historical Friday may include a case that later closed. Only cache
    # independent sentence similarities, never clusters or account rollups.
    excerpts = ((spans.select(r["body"]) for r in data["feedback"]) if historical
                else spans.inspect(data).values())
    phrases = sorted({p.quote for p in excerpts if p.eligible})
    if len(phrases) > MAX_PHRASES:
        raise Incomplete("Excerpt set exceeds the local exact comparison limit")
    model = encoder()
    scores = []
    if phrases:
        import numpy as np
        vectors = np.vstack([model.encode(phrases[i:i+32]) for i in range(0,len(phrases),32)])
        if vectors.shape != (len(phrases),384) or not np.allclose(np.linalg.norm(vectors,axis=1),1):
            raise ValueError("Expected 384-dimensional unit vectors")
        cosines = np.rint(np.clip(vectors @ vectors.T, -1, 1)*SCALE).astype(int)
        scores = [cosines[i,i+1:].tolist() for i in range(len(phrases))]
    return dict(model=MODEL_KEY, scope=scope(data), keys=list(map(digest,phrases)), upper=scores)


def matrix(data, phrases, saved):
    keys, upper = saved["keys"], saved["upper"]
    if (saved["model"] != MODEL_KEY or saved["scope"] != scope(data)
            or len(keys)>MAX_PHRASES or len(set(keys))!=len(keys) or len(upper)!=len(keys)
            or any(len(row)!=len(keys)-i-1 or any(type(s)!=int or abs(s)>SCALE for s in row)
                   for i,row in enumerate(upper))):
        raise Incomplete("Recording is incompatible with this view")
    index = {key:i for i,key in enumerate(keys)}
    if any(digest(p) not in index for p in phrases):
        raise Incomplete("New feedback requires a fresh model run")
    positions = [index[digest(p)] for p in phrases]
    def get(i,j):
        if i==j:
            return SCALE
        a,b = sorted((i,j))
        return upper[a][b-a-1]
    return [[get(i,j) for j in positions] for i in positions]


def cluster(scores, directions, floor=FLOOR):
    """Average linkage. Each distinct wording has one vote, even if it occurs 30 times."""
    groups = {i:(i,) for i in range(len(scores))}
    ways = dict(enumerate(directions))
    heap, totals = [], {}

    def consider(i,j,total):
        totals[i,j] = total
        n = len(groups[i])*len(groups[j])
        threshold = max(SEED_FLOOR,floor) if n==1 else floor
        if total >= threshold*n and not (ways[i] and ways[j] and ways[i]!=ways[j]):
            heappush(heap,(-total/n,i,j))

    for i,j in combinations(groups,2):
        consider(i,j,scores[i][j])
    k = len(groups)
    while heap:
        _,a,b = heappop(heap)
        if a not in groups or b not in groups:
            continue
        members = groups.pop(a) + groups.pop(b)
        groups[k] = members
        ways[k] = ways[a] or ways[b]
        for i in groups:
            if i!=k:
                consider(i,k,totals[tuple(sorted((i,a)))] + totals[tuple(sorted((i,b)))])
        k += 1
    return list(groups.values())


def partition(data, saved, floor=FLOOR):
    picks = spans.inspect(data)
    phrases = sorted({p.quote for p in picks.values() if p.eligible})
    scores = matrix(data, phrases, saved)
    rows = defaultdict(list)
    for r in data["feedback"]:
        p = picks[r["id"]]
        if p.eligible:
            rows[p.quote].append(r)
    groups = cluster(scores,[spans.direction(p) for p in phrases],floor)
    return picks, phrases, scores, rows, groups

# A checksum guards against partial copies and accidentally edited scores.
CHECKSUM = "6945910884c6accbb079f2240856a02e6cb140bd8a232d93fde2d6c9bf988c19"


def recording():
    try:
        raw = RECORDING.read_bytes()
    except OSError as exc:
        raise Incomplete("Missing MiniLM recording") from exc
    if sha256(raw).hexdigest() != CHECKSUM:
        raise Incomplete("Unexpected MiniLM recording")
    return json.loads(raw)


def caption(texts, center):
    """Presentation only. An unknown theme uses an actual representative excerpt."""
    text = " ".join(texts).lower()
    def has(*tokens):
        return any(token in text for token in tokens)

    if has("pdf"):
        return "Scheduled PDF delivery"
    if has("excel","xlsx","workbook","spreadsheet"):
        if any(spans.direction(t)=="in" for t in texts):
            return "Spreadsheet imports"
        return "Excel report exports"
    if has("log retention","retention policy","queries expire","deletion schedule","search logs"):
        return "Search history retention"
    if has("permissions","access by role","which files","removes their access"):
        return "Search permissions"
    if has("sharepoint","tenant","365 directories","microsoft environment"):
        return "Cross-tenant search"
    if has("login","sign-on","sso","identity provider","redirect loop"):
        return "Sign-in failures"
    if has("workspace"):
        return "Workspace invitations"
    if has("onboarding"):
        return "Team onboarding"
    if has("coverage","offline","no signal"):
        return "Offline access to procedures"
    if has("time out","delay","slow","nearly a minute"):
        return "Search performance"
    if has("switch accounts","switch between"):
        return "Switching between directories"
    return center


def exposure(records, deals):
    accounts = {r["account_id"] for r in records}
    linked = {r["opportunity_id"] for r in records if r["opportunity_id"]}
    for r in records:
        op = r["opportunity_id"]
        if op and (op not in deals or deals[op]["account_id"]!=r["account_id"]):
            raise Incomplete("Check account and opportunity links")
    def amount(stage):
        subset = [deals[k]["cents"] for k in linked if deals[k]["stage"]==stage]
        return len(subset),sum(subset)

    opened, pipeline = amount("open")
    lost, past = amount("closed_lost")
    return dict(mentions=len(records), accounts=len(accounts), opportunities=len(linked),
                open_deals=opened,open_cents=pipeline,lost_deals=lost,lost_cents=past)


def discover(data, saved=None, *, floor=FLOOR):
    """Use the already scoped, as-of enterprise report. No public source or score overrides."""
    picks, texts, scores, rows, groups = partition(data, recording() if saved is None else saved, floor)
    weeks = data["weeks"]
    deals = {d["id"]:d for d in data["deals"]}
    reasons = dict(spans.HOLD, single="Only one distinct wording", narrow="Fewer than three accounts")
    held = defaultdict(list)
    for key,p in picks.items():
        if not p.eligible:
            held[p.kind].append(key)
    signals, included = [], []
    for group in groups:
        members = [texts[i] for i in group]
        records = sorted((r for t in members for r in rows[t]),key=lambda r:(r["occurred"],r["id"]),reverse=True)
        stats = exposure(records, deals)
        if len(group)<2 or stats["accounts"]<MIN_ACCOUNTS:
            held["single" if len(group)<2 else "narrow"].extend(r["id"] for r in records)
            continue
        included.extend(records)
        center = max(group,key=lambda i:(sum(scores[i][j] for j in group),-i))
        similarity = {texts[j]:scores[center][j]/SCALE for j in group}
        evidence = []
        for r in records:
            p = picks[r["id"]]
            evidence.append([r["id"],p.start,len(p.quote),p.kind,similarity[p.quote]])
        weekly = Counter(next(w for w in weeks if r["occurred"]<=w) for r in records)
        previous = {r["account_id"] for r in records if len(weeks)>1 and r["occurred"]<=weeks[-2]}
        pairs = [scores[i][j] for i,j in combinations(group,2)]
        signals.append(dict(**stats,title=caption(members,texts[center]),wordings=len(group),
                            representative=rows[texts[center]][0]["id"], evidence=evidence,
                            weekly=[weekly[w] for w in weeks],first_this_week=stats["accounts"]-len(previous),
                            channels=len({r["source"] for r in records}),
                            mean=round(sum(pairs)/len(pairs)/SCALE,4), weakest=min(pairs)/SCALE))
    # A broad display name can cover two distinct groups at a stricter cutoff.
    counts = Counter(g["title"] for g in signals)
    for g in signals:
        if counts[g["title"]] > 1:
            g["title"] += " · " + g["representative"]
    signals.sort(key=lambda g:(-g["accounts"],-g["mentions"],g["title"]))
    n = len(texts)
    return dict(as_of=weeks[-1],model=MODEL_KEY, floor=floor/SCALE, seed=max(SEED_FLOOR,floor)/SCALE,
                min_accounts=MIN_ACCOUNTS, processed=len(picks), eligible=sum(p.eligible for p in picks.values()),
                wordings=n, pairs=n*(n-1)//2,totals=exposure(included,deals), signals=signals,
                held=[dict(reason=reasons[code],code=code,ids=sorted(ids)) for code,ids in sorted(held.items())])


def membership(report):
    return {frozenset(r[0] for r in s["evidence"]) for s in report["signals"]}


def live(data):
    from time import perf_counter
    start = perf_counter()
    scores = record(data,historical=False)
    report = discover(data,scores)
    elapsed = round((perf_counter()-start)*1000)
    try:
        same = membership(report)==membership(discover(data))
    except Incomplete:
        same = None
    return dict(report,live_ms=elapsed,matches_replay=same)


def history(saved=None, floor=FLOOR):
    """Rebuild each Friday independently from visible records, states and CRM stages."""
    import sqlite3
    from contextlib import closing
    scores = recording() if saved is None else saved
    with closing(sqlite3.connect(":memory:")) as db:
        library = enterprise.load(db)
        return {day:discover(enterprise.report(db,library,"pm-1",day),scores,floor=floor)
                for day in enterprise.WEEKS}


def main():
    import argparse
    from time import perf_counter
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="Run the installed MiniLM on the local PM corpus")
    parser.add_argument("--csv",action="store_true",help="Export candidate metrics for each Friday")
    parser.add_argument("--strict",action="store_true",help="Try a higher 0.45 merge threshold")
    args = parser.parse_args()
    start = perf_counter()
    source = record(enterprise.snapshot()) if args.live else recording()
    floor = 4500 if args.strict else FLOOR
    reports = history(source,floor)
    if args.csv:
        import csv
        import sys
        writer = csv.writer(sys.stdout,lineterminator="\n")
        fields = "accounts mentions wordings first_this_week channels opportunities open_deals open_cents lost_deals lost_cents".split()
        writer.writerow(["as_of","candidate",*fields])
        for day,report in reports.items():
            for s in report["signals"]:
                title = s["title"]
                writer.writerow([day,"'"+title if title.startswith(("=","+","-","@")) else title,*(s[k] for k in fields)])
        return
    print(f"{'Live' if args.live else 'Recorded'} MiniLM · {len(source['keys'])} cached wordings · {len(reports)} cutoffs · {perf_counter()-start:.2f}s")
    if args.live:
        replay = history(floor=floor)
        if any(membership(reports[w])!=membership(replay[w]) for w in reports):
            raise SystemExit("Live memberships differ from the saved run. Inspect before updating.")
        print("Live and replay memberships match on all Fridays.")
    for day,r in reports.items():
        print(day,r["processed"],"scoped →",r["eligible"],"eligible →",r["totals"]["mentions"],"grouped ·",
              len(r["signals"]),"candidates")
    print(r["totals"])
    for s in r["signals"]:
        print(f"{s['title']:36} {s['accounts']:2} accounts {s['mentions']:3} records {s['wordings']:2} wordings  "
              f"${s['open_cents']/100:,.0f} linked")


if __name__=="__main__":
    main()
