"""Benchmark the PM's authorized fixture. No answers or inferred labels are used."""
import json
import math
from statistics import median
import sys
from time import perf_counter

from productsignal.embeddings import local_encoder
from productsignal.ingest import connect_local,sync
from productsignal.vectors import TOPICS, prepare, search, lookup, python_search, timed


def run(db, repeats=21):
    viewer="pm-1"
    day="2027-01-15"
    start=perf_counter()
    engine=local_encoder()
    startup=round((perf_counter()-start)*1000,3)
    refresh=prepare(db,viewer)
    reuse=prepare(db,viewer,lambda: (_ for _ in ()).throw(AssertionError("Repeated work")))
    checks=[]
    for date in ("2027-01-08",day):
        for topic in TOPICS:
            d=search(db,viewer,date,topic,.42,True)
            assert d["comparison"]=="measured"
            assert d["pgvector"]["ids"]==d["python"]["ids"]
            assert d["pgvector"]["metrics"]==d["python"]["metrics"]
            delta=max(abs(r["score"]-r["python_score"]) for r in d["requests"])
            assert delta < .000002
            checks.append(dict(day=date,topic=topic,rows=len(d["requests"]),
                               matched=d["pgvector"]["ids"],max_score_delta=delta))
    times={"pgvector":[], "python":[]}
    methods={"pgvector":(lookup,db,viewer,day,"excel"),
             "python":(python_search,db,viewer,day,engine.target)}
    for i in range(repeats):
        for name in (list(methods) if i%2 else list(reversed(methods))):
            rows,ms=timed(*methods[name])
            times[name].append(ms)
            assert len(rows)==5
    results={name: dict(median_ms=median(t),p95_ms=sorted(t)[math.ceil(.95*len(t))-1],
                        samples_ms=t) for name,t in times.items()}
    version=db.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()["extversion"]
    return dict(version=version,model_startup_ms=startup,refresh=refresh,repeat_refresh=reuse,
                parity=checks,day=day,topic="excel",repeats=repeats,rank_ms=results)


if __name__=="__main__":
    with connect_local(sys.argv[1]) as db:
        sync(db)
        with db.transaction():
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            print(json.dumps(run(db),indent=2))
