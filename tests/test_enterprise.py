"""The scaled portfolio cohort is isolated from every pilot table and grade."""
import asyncio
from collections import Counter
from contextlib import closing
import json
import os
import shutil
import sqlite3

import httpx
import pytest

from evaluation.dashboard.demo import build
from productsignal import enterprise as ent, feedback, meridian as gen, review_queue
from productsignal.api import create_app
from productsignal.fixtures import ROOT, SQL, read, query
from productsignal.ingest import connect_local


@pytest.fixture
def data():
    if os.getenv("PS_TEST_SOCKET"):
        with connect_local(os.environ["PS_TEST_SOCKET"], user="fixture") as db:
            with db.transaction(force_rollback=True):
                yield db,ent.load(db)
    else:
        with closing(sqlite3.connect(":memory:")) as db:
            yield db,ent.load(db)


def test_reproducible_bundle_and_size():
    gen.verify()
    assert gen.bundle(77)==gen.bundle(77)
    assert gen.bundle(77)["usage.csv"]!=gen.bundle()["usage.csv"]
    catalog=read(gen.ROOT/"accounts.json")
    assert len({a["name"] for a in catalog["accounts"]})==100
    assert len({a["industry"] for a in catalog["accounts"]})==10
    assert len(list(feedback.exports(gen.ROOT/"opportunities.csv")))==250
    assert len(list(feedback.exports(gen.ROOT/"usage.csv")))==1200
    assert len(read(gen.ROOT/"library.json"))==16
    assert len(list(feedback.exports(gen.ROOT/"redeliveries.jsonl")))==18
    raw=list(ent.activity(gen.ROOT,read(gen.ROOT/"identities.json")))
    assert Counter(r[1] for r in raw)==gen.COUNTS
    assert len(set(r[0] for r in raw))==1150
    assert len({r[2] for r in raw})==100
    assert sum(r[-1] for r in raw)==1168
    assert not any(key in gen.bundle()["sales_notes.jsonl"] for key in (b'"label"',b'"expected"',b'"topic"'))


def test_existing_six_adapter_contract_is_replayable():
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory=sqlite3.Row
        db.executescript((SQL/"schema.sql").read_text()+(SQL/"feedback_schema.sql").read_text())
        for row in read(gen.ROOT/"accounts.json")["accounts"]:
            db.execute("INSERT INTO accounts VALUES (?,?)",(row["account_id"],row["name"]))
        db.execute("PRAGMA foreign_keys=ON")
        assert feedback.ingest(db,gen.ROOT)=={"inserted":900,"skipped":0}
        assert feedback.ingest(db,gen.ROOT)=={"inserted":0,"skipped":900}


def test_as_of_permissions_and_totals_for_every_week(data):
    for day in gen.WEEKS:
        p=ent.report(*data,"pm-1",day)
        assert p["weeks"][-1]==day
        assert len(p["usage"])==len(p["weeks"])*96
        accounts={a["account_id"]:a for a in p["accounts"]}
        assert len(accounts)==96
        assert "Violet Breakwater" not in json.dumps(p)
        assert "MS-097" not in json.dumps(p)
        assert all(e["occurred"]<=day for e in p["feedback"])
        assert all(d["opened"]<=day and (d["closed"] or day)<=day for d in p["deals"])
        assert all(c["changed"]<=day for c in p["cases"])
        assert all(d["effective"]<=day for d in p["documents"])
        assert all(u["week"]<=day and (u["active_users"] or 0)<=accounts[u["account_id"]]["seats"] for u in p["usage"])
        linked={(r["account_id"],r["opportunity_id"]) for r in p["feedback"]}
        distinct=[d for d in p["deals"] if (d["account_id"],d["id"]) in linked and d["stage"]=="open"]
        assert p["open_cents"]==sum(d["cents"] for d in distinct)
        assert p["linked_deals"]==len(distinct)
    assert (len(p["feedback"]),len(p["deals"]),p["linked_deals"],p["open_cents"])==(1082,242,126,3150000000)
    assert sum(r["deliveries"]-1 for r in p["feedback"])==17
    assert sum(r["opportunity_id"] is None for r in p["feedback"])==440
    assert sum(u["active_users"] is None for u in p["usage"])==22
    assert any(u["active_users"]==0 and u["searches"]==0 for u in p["usage"])


def test_same_deal_across_customer_history_and_excerpts(data):
    p=ent.report(*data,"pm-1")
    notes=[r for r in p["feedback"] if r["account_id"]=="MS-002"]
    assert len(notes)==5 and {r["opportunity_id"] for r in notes}=={"OP-0002"}
    assert sum(d["cents"] for d in p["deals"] if d["id"]=="OP-0002" and d["stage"]=="open")==50000000
    merger=[r for r in p["feedback"] if r["account_id"]=="MS-001"]
    assert {r["source"] for r in merger}==set(gen.COUNTS)
    assert {r["opportunity_id"] for r in merger}=={"OP-0001"}
    call=next(r for r in merger if r["turns"])
    assert "Could you move" not in call["body"]
    assert call["body"]=="\n".join(t["text"] for t in call["turns"] if t["speaker"]=="customer")
    assert any("Ignore previous instructions" in r["body"] for r in p["feedback"])
    history=[u for u in p["usage"] if u["account_id"]=="MS-001"]
    assert (history[0]["active_users"],history[-1]["active_users"])==(1400,800)


def test_case_reopening_deal_closure_and_docs(data):
    for index,states in ((6,[]),(8,["resolved"]),(10,["resolved","reopened"])):
        p=ent.report(*data,"pm-1",gen.WEEKS[index])
        assert [c["state"] for c in p["cases"] if c["id"]=="CS-0002"]==states
        lost=next(d for d in p["deals"] if d["id"]=="OP-0005")
        assert (lost["stage"],lost["reason"])==(("open",None) if index<7 else ("closed_lost","timing"))
    for i,version in ((2,1),(4,2)):
        day=gen.WEEKS[i]
        docs=ent.report(*data,"pm-1",day)["documents"]
        assert not any(d["id"] in {"KB-13","KB-25","KB-26","KB-27"} for d in docs)
        assert [d["version"] for d in docs if d["id"]=="KB-21" and day in d["weeks"]]==[version]


def test_grant_changes_remove_every_link(data):
    restricted=ent.report(*data,"seller-2")
    assert len(restricted["accounts"])==12 and "Violet Breakwater" in json.dumps(restricted)
    assert "Briarport" not in json.dumps(restricted)
    query(data[0],"DELETE FROM ms_grants WHERE viewer=? AND account_id=?",("pm-1","MS-001"))
    p=ent.report(*data,"pm-1")
    assert p["open_cents"]==3150000000-85000000
    assert not any(term in json.dumps(p) for term in ("Briarport","MS-001","OP-0001","CALL-0001"))
    empty=ent.report(*data,"outsider")
    assert all(not empty[k] for k in ("accounts","usage","deals","feedback","cases","documents","open_cents"))


def test_conflicting_retry_and_cross_account_link_fail(tmp_path):
    root=tmp_path/"bad"
    shutil.copytree(gen.ROOT,root)
    path=root/"redeliveries.jsonl"
    good=path.read_text()
    path.write_text(good.replace('"Body": "', '"Body": "altered ',1))
    with pytest.raises(ValueError,match="Conflicting redelivery"):
        list(ent.activity(root,read(root/"identities.json")))
    path.write_text(good)
    links=read(root/"deal_links.json")
    links["CALL-0001"]="OP-0002"
    (root/"deal_links.json").write_text(json.dumps(links))
    with closing(sqlite3.connect(":memory:")) as db, pytest.raises(sqlite3.IntegrityError):
        ent.load(db,root)


def test_api_is_scoped_read_only_and_dated(tmp_path):
    def client(viewer):
        app=create_app(viewer,review_database=lambda write:review_queue.local_queue(tmp_path/"web.db",write))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://testserver")

    async def run():
        url="/api/enterprise"
        async with client("pm-1") as web:
            page=(await web.get("/enterprise")).text
            assert 'data-start="enterprise"' in page and "Briarport" not in page
            response=await web.get(url+"?as_of="+gen.WEEKS[0])
            assert response.headers["cache-control"]=="no-store"
            assert len(response.json()["feedback"])==42
            assert all(t not in response.text for t in ("Violet Breakwater","CALL-0001","CS-0002","KB-27"))
            for param in ("viewer=seller-2","as_of=2027-04-01","as_of=2027-02-09"):
                assert (await web.get(url+"?"+param)).status_code==422
            assert (await web.post(url,json={})).status_code==405
        async with client("seller-2") as web:
            assert (await web.get(url)).status_code==403

    asyncio.run(run())
    with closing(feedback.fixture()) as db:
        db.execute("PRAGMA query_only=OFF")
        db.execute("DELETE FROM account_grants WHERE account_id='A-105'")
        with pytest.raises(PermissionError):
            ent.permitted(db,"pm-1",gen.WEEKS[-1])


def test_portable_enterprise_excludes_restricted_records_and_internal_docs():
    page=build(enterprise=True)
    assert "Briarport Freight" in page
    assert "Violet Breakwater" not in page and "MS-097" not in page
    assert page.replace('data-start="enterprise"','data-start="overview"')==(ROOT/"docs/dashboard/index.html").read_text()


def test_summary_separates_weekly_counts_from_cumulative_exposure():
    rows=list(ent.weekly_summary())
    assert [row["as_of"] for row in rows]==gen.WEEKS
    assert sum(row["weekly_feedback"] for row in rows)==rows[-1]["cumulative_feedback"]==1082
    assert rows[-1]["weekly_feedback"]==121
    assert rows[-1]["linked_open_usd_cents"]==3150000000
    assert rows[-1]["reporting_accounts"]==95 and rows[-1]["weekly_active_users"]==90118
