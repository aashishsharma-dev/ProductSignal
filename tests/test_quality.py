"""Validate the scorer independently of the discovery implementation."""
import asyncio
from collections import Counter
from copy import deepcopy
from itertools import combinations
import json
import httpx
import pytest

from evaluation.dashboard.demo import build as demo
from evaluation.quality import build, grade, predict
from productsignal import quality, review_queue, scaled
from productsignal.api import create_app
from productsignal.fixtures import ROOT,read


@pytest.fixture(scope="module")
def data():
    return build.inputs()


@pytest.fixture(scope="module")
def packet(data):
    return quality.load(data["audit"])


def test_frozen_reproduction_without_encoder(packet,monkeypatch):
    monkeypatch.setattr(scaled,"record",lambda *a,**k:pytest.fail("Offline evaluation called the encoder"))
    assert build.build()==packet


def test_labels_separate_and_unseen(data,packet):
    raw = read(build.HERE/"challenge.json")
    assert all(set(r)=={"id","account_id","source","body"} for r in raw)
    assert len({r["body"] for r in raw})==len(raw)==120
    assert len({r["account_id"] for r in raw})==96
    assert set(Counter(r["source"] for r in raw).values())=={20}
    assert not {r["body"] for r in raw} & {r["body"] for r in data["audit"]["feedback"]}
    keys = set(read(build.SCORES)["keys"])
    assert not keys & set(scaled.recording()["keys"])
    assert set(packet["report"]["sets"])=={"audit","challenge"}
    for d in data.values():
        assert all("gold" not in x and "topic" not in x for x in d["feedback"])


@pytest.mark.parametrize("split",["challenge","audit"])
def test_brute_force_all_cross_account_pairs(split,packet):
    d=packet["report"]["sets"][split]
    rows=d["records"]
    for method,r in d["results"].items():
        assigned={k:i for i,c in enumerate(r["candidates"]) for k in c["members"]}
        counts=Counter()
        for a,b in combinations(rows,2):
            if rows[a]["account"]==rows[b]["account"]:
                continue
            expected = rows[a]["gold"]!="none" and rows[a]["gold"]==rows[b]["gold"]
            actual = a in assigned and assigned.get(b)==assigned[a]
            if actual:
                counts["tp" if expected else "fp"]+=1
            elif expected:
                counts["split" if a in assigned and b in assigned else "omitted"]+=1
        assert all(r["pairs"][k]==counts[k] for k in ("tp","fp","split","omitted"))
        assert r["pairs"]["fn"]==counts["split"]+counts["omitted"]
        assert sum(c["wrong_pairs"] for c in r["candidates"])==counts["fp"]
        assert len(assigned)==r["grouped"]
        assert sum(t["recovered"] for t in r["topics"])==counts["tp"]
        assert r["misroute"]==sum(rows[k]["gold"] not in packet["report"]["rubric"]["investigate"]
                                   for k in assigned)


def test_assignment_credits_evidence_once():
    # A greedy match for the first cluster would forfeit three valid accounts.
    owners={str(i):str(i) for i in range(8)}
    topics={"alpha":set("012345"),"beta":set("67")}
    assert grade.align([set("01267"),set("345")],topics,owners)==["beta","alpha"]
    assert grade.align([set("01"),set("2")],topics,owners)==["alpha",None]
    assert grade.pair_count(["a","b","c"],{"a":"1","b":"1","c":"2"})==2
    assert grade.measures(0,0,0)["recall"] is None


def test_different_strengths_and_weaknesses(packet):
    report=packet["report"]["sets"]
    new=report["challenge"]["results"]
    for policy,counts in {"standard":(139,40,196),"keywords":(153,44,182),"strict":(63,10,272)}.items():
        p=new[policy]["pairs"]
        assert (p["tp"],p["fp"],p["fn"])==counts
    assert any({"V027","V062"}<=set(g["members"]) for g in new["standard"]["candidates"])
    def topic(group,name):
        return next(t for t in group["topics"] if t["topic"]==name)
    assert topic(new["keywords"],"webhook")["credited"]==0
    assert topic(new["standard"],"webhook")["credited"]==8
    large=report["audit"]["results"]["standard"]
    assert topic(large,"price")["accounts"]==46 and topic(large,"price")["credited"]==0
    assert topic(large,"federation")["fragments"]==2
    assert large["pipeline"]==dict(cents=2713750000,deals=107)
    assert large["accounts"]["tp"]==293
    assert large["pairs"]["fp"]==0 and large["pairs"]["fn"]==13766


def test_bad_references_invalid_links_and_duplicate_rows(data):
    labels=read(build.HERE/"audit.labels.json")
    rubric=read(build.HERE/"rubric.json")
    d=data["audit"]
    pred=predict.run(d,"keywords")
    with pytest.raises(ValueError):
        grade.grade(d,pred+pred[:1],labels,rubric)
    with pytest.raises(ValueError):
        grade.grade(d,pred,dict(labels,extra="none"),rubric)
    pred[0]["open_cents"]+=1
    with pytest.raises(ValueError):
        grade.grade(d,pred,labels,rubric)


def test_fail_closed_on_changed_source_or_report(data,packet,monkeypatch,tmp_path):
    scoped=deepcopy(data["audit"])
    scoped["accounts"].pop()
    with pytest.raises(PermissionError):
        quality.load(scoped)
    corrupt=deepcopy(packet)
    corrupt["report"]["sets"]["challenge"]["accounts"]=0
    fn=tmp_path/"bad.json"
    fn.write_text(json.dumps(corrupt))
    monkeypatch.setattr(quality,"PATH",fn)
    with pytest.raises(ValueError):
        quality.load(data["audit"])


def test_quality_route_scope_and_read_only(tmp_path,packet):
    def client(viewer):
        app=create_app(viewer,review_database=lambda write:review_queue.local_queue(tmp_path/"queue.db",write))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://testserver")
    async def run():
        url="/api/evaluation/quality"
        async with client("seller-2") as web:
            assert (await web.get(url)).status_code==403
        async with client("pm-1") as web:
            page=(await web.get("/evaluation/quality")).text
            assert 'data-start="quality"' in page and "const qualityDemo = null;" in page
            result=await web.get(url)
            assert result.status_code==200 and result.headers["cache-control"]=="no-store"
            assert result.json()==packet
            assert not any(s in result.text for s in ("MS-097","MS-098","MS-099","MS-100","Violet Breakwater"))
            assert (await web.get(url+"?viewer=pm-1")).status_code==422
            assert (await web.post(url)).status_code==405
            current=(await web.get("/api/enterprise/discovery")).text
            assert '"gold"' not in current and "V062" not in current
    asyncio.run(run())


def test_portable_dashboard_rebuild(packet):
    page=demo(quality=True)
    assert packet["digest"] in page and "Violet Breakwater" not in page
    assert page.replace('data-start="quality"','data-start="overview"')==(ROOT/"docs/dashboard/index.html").read_text()
