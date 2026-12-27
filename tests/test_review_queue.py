"""Human review and dated replay. No mutation of the user's local queue."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
import json
import os
from uuid import uuid4

import httpx
import pytest

from productsignal import review_queue as rq, feedback
from productsignal.api import create_app
from productsignal.fixtures import DATA, SQL, query
from productsignal.ingest import connect_local, sync

FIRST, SAME, NEW = rq.WEEKS
PM = "pm-1"


@pytest.fixture
def session(tmp_path):
    if os.getenv("PS_TEST_SOCKET"):
        with connect_local(os.environ["PS_TEST_SOCKET"], user="fixture") as db:
            with db.transaction(force_rollback=True):
                sync(db)
                feedback.ingest(db)
                feedback.followup(db)
                feedback.followup(db, DATA / "review/weeks.json")
                feedback.followup(db, DATA / "review/weeks.json")
                yield db, db
    else:
        with rq.local_queue(tmp_path / "test.db", True) as pair:
            yield pair


def card(report, name="workbooks"):
    return next(c for c in report["cards"] if c["id"] == name)


def load(pair, name="workbooks", week=FIRST):
    return card(rq.queue(*pair, PM, week), name)


def cmd(c, action, week=FIRST, **kw):
    return rq.Command(as_of=week, signal=c["id"], version=c["version"], action=action,
                      request_id=uuid4(), reason="Validated with PM", **kw)


def submit(pair, c, action, week=FIRST, **kw):
    return rq.queue(*pair, PM, week, cmd(c, action, week, **kw))


def row(c, native):
    return next(r for r in c["evidence"] if r["native_id"] == native)


def test_split_dismiss_refresh_and_reopen(session):
    initial = load(session)
    assert initial["mixed"] and initial["accounts"] == 3
    with pytest.raises(rq.Conflict):
        submit(session, initial, "accept")
    key = row(initial, "IDEA-26")["key"]
    result = submit(session, initial, "split", value="Inventory imports", evidence=key)
    child = card(result, "split-"+key)
    assert child["accounts"] == 1 and child["evidence"][0]["separated"]
    c = card(result)
    assert not c["mixed"] and c["accounts"] == 2
    dismissed = card(submit(session, c, "dismiss"))
    assert dismissed["status"] == "dismissed"
    assert dismissed["history"][0]["recommendation"] == c["recommendation"]
    assert dismissed["history"][1]["recommendation"] == initial["recommendation"]
    stable = load(session, week=SAME)
    assert stable["status"] == "dismissed"
    assert row(stable,"CASE-26")["updated_at"] != row(dismissed,"CASE-26")["updated_at"]
    assert stable["history"] == dismissed["history"]
    added = load(session, week=NEW)
    assert added["status"] == "reopened" and added["accounts"] == 3
    assert [r["native_id"] for r in added["evidence"] if r["new"]] == ["CALL-09"]
    assert load(session,"split-"+key,NEW)["accounts"] == 1
    assert load(session,week=NEW) == added
    closed = card(submit(session, added, "accept", NEW))
    assert closed["status"] == "accepted" and len(closed["history"]) == 3
    assert closed["history"][-1]["evidence"][0]["quote"] == row(initial,"IDEA-26")["quote"]
    prior = load(session, week=SAME)
    assert prior["locked"] and prior["status"] == "dismissed" and len(prior["history"]) == 2
    with pytest.raises(rq.Conflict):
        submit(session, prior, "reopen", SAME)


def test_return_split_and_undo_exclusion(session):
    original = load(session)
    key = row(original,"IDEA-26")["key"]
    family = submit(session, original, "split", value="Imports", evidence=key)
    restored = submit(session, card(family, "split-"+key), "restore", evidence=key)
    assert len(restored["cards"]) == 3 and card(restored)["mixed"]
    excluded = card(submit(session, card(restored), "exclude", evidence=key))
    assert excluded["accounts"] == 2 and not excluded["mixed"]
    assert row(excluded,"IDEA-26")["excluded"]
    assert load(session,week=NEW)["accounts"] == 3
    assert card(submit(session, excluded, "restore", evidence=key))["mixed"]


def test_correct_preserves_source_and_assignment(session):
    source, _ = session
    before = feedback.inbox(source,PM,date.fromisoformat(FIRST))
    c = load(session,"search")
    key = row(c,"OPP-850")["key"]
    def change(c, action, **kw):
        return card(submit(session,c,action,**kw), "search")
    assert c["mentions"]==5 and c["accounts"]==4
    c = change(c,"correct",evidence=key,value="blocker")
    assert row(c,"OPP-850")["original"]=="request"
    assert row(c,"OPP-850")["kind"]=="blocker"
    c = change(c,"edit",value="Interview the buyer.")
    c = change(c,"assign",value="Product discovery")
    assert c["status"] == "assigned"
    c = load(session,"search",SAME)
    assert c["owner"] == "Product discovery" and c["recommendation"]=="Interview the buyer."
    assert row(c,"OPP-850")["kind"]=="blocker"
    assert feedback.inbox(source,PM,date.fromisoformat(FIRST))==before
    updated = load(session,"search",NEW)
    assert updated["status"]=="reopened" and updated["owner"]=="Product discovery"
    assert updated["history"][0]["recommendation"] == "Interview the buyer."
    reopened = card(submit(session,c,"reopen", SAME),"search")
    assert reopened["status"] == "pending"


def test_changed_intent_reduces_counts_without_rewriting_model(session):
    c=load(session,"retention")
    key=c["evidence"][0]["key"]
    changed=card(submit(session,c,"correct",value="context",evidence=key),"retention")
    assert changed["mentions"]==2
    restored=card(submit(session,changed,"restore",evidence=key),"retention")
    assert restored["mentions"]==3 and restored["evidence"][0]["kind"]=="question"


def test_idempotency_stale_view_and_wrong_excerpt(session):
    c = load(session)
    wrong = load(session,"search")["evidence"][0]["key"]
    with pytest.raises(rq.Conflict):
        submit(session,c,"exclude",evidence=wrong)
    action = cmd(c,"dismiss")
    first = rq.queue(*session, PM, FIRST, action)
    assert rq.queue(*session, PM, FIRST, action)==first
    assert len(card(first)["history"])==1
    with pytest.raises(rq.Conflict):
        rq.queue(*session,PM,FIRST,action.model_copy(update={"reason":"different"}))
    with pytest.raises(rq.Conflict):
        submit(session,c,"assign",value="Support")
    with pytest.raises(rq.Conflict):
        submit(session,c,"dismiss",NEW)
    assert len(load(session)["history"])==1


def test_current_grants_filter_decisions_and_all_sources(session):
    source, store = session
    initial = load(session)
    submit(session,initial,"dismiss")
    if source is not store:
        source.execute("PRAGMA query_only = OFF")
    query(source,"DELETE FROM account_grants WHERE account_id=? AND viewer_id=?",("A-106",PM))
    current = rq.queue(*session,PM,FIRST)
    raw = json.dumps(current)
    for value in ("IDEA-26","Validated with PM","Alder County","CASE-88","private payroll"):
        assert value not in raw
    assert all(not c["history"] for c in current["cards"])
    with pytest.raises(rq.Conflict):
        submit(session,initial,"dismiss")
    with pytest.raises(PermissionError):
        rq.queue(*session,"seller-1",FIRST)


def test_materiality_is_not_just_a_timestamp():
    row1=dict(included=True, account_id="A", quote="Please export.",kind="request",opportunity_id=None)
    assert rq.basis([row1])==rq.basis([row1, dict(row1,quote="please   EXPORT.",updated_at="later")])
    for change in [dict(quote="Do not export"),dict(kind="problem"),dict(account_id="B"),dict(included=False)]:
        assert rq.basis([row1])!=rq.basis([dict(row1,**change)])


def test_two_simultaneous_writes_only_commit_once(tmp_path):
    path = tmp_path/"concurrent.db"
    with rq.local_queue(path,False) as pair:
        c = load(pair)
    def worker(i):
        with rq.local_queue(path,True) as pair:
            try:
                submit(pair,c,"dismiss")
                return "ok"
            except rq.Conflict:
                return "conflict"
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(worker,range(2))) == ["conflict","ok"]
    with rq.local_queue(path,False) as reopened:
        assert len(load(reopened)["history"]) == 1


def test_api_local_identity_retry_and_restart(tmp_path):
    path=tmp_path/"persist.db"
    def client(viewer=PM):
        app=create_app(viewer,review_database=lambda write:rq.local_queue(path,write))
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://testserver")
    async def exercise():
        url="/api/review"
        headers={"X-ProductSignal-Review":"1","Origin":"http://testserver"}
        async with client() as api:
            assert (await api.get("/review")).status_code==200
            r=await api.get(url)
            assert r.headers["cache-control"]=="no-store" and r.status_code==200
            assert (await api.get(url+"?viewer=other")).status_code==422
            assert (await api.get(url+"?as_of=2027-01-27")).status_code==422
            body=cmd(card(r.json()),"dismiss").model_dump(mode="json")
            assert (await api.post(url,json=body)).status_code==403
            assert (await api.post(url,json=body,headers=dict(headers,Origin="http://other"))).status_code==403
            for bad in [dict(reason=" "),dict(quote="fake"),dict(reviewer="other"),dict(action="assign",value="Unknown"),dict(action="split")]:
                assert (await api.post(url,json=body|bad,headers=headers)).status_code==422
            assert (await api.post(url,json=body,headers=headers)).status_code==200
            assert (await api.post(url,json=body,headers=headers)).status_code==200
            assert (await api.post(url,json=dict(body,request_id=str(uuid4())),headers=headers)).status_code==409
        async with client() as other:
            c=card((await other.get(url+"?as_of="+SAME)).json())
            assert c["status"]=="dismissed" and len(c["history"])==1
        async with client("seller-1") as api:
            assert (await api.get(url)).status_code==403
            assert (await api.post(url,headers=headers,json=body)).status_code==403
    asyncio.run(exercise())
