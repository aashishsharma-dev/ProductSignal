"""Read the expanded source cohort without writing to or training on the pilot."""
from collections import Counter
from contextlib import closing
import json
import sqlite3

from . import feedback, knowledge
from .fixtures import DATA, SQL, query, read
from .meridian import ROOT, WEEKS


def batch(db, statement, rows):
    if isinstance(db, sqlite3.Connection):
        db.executemany(statement, rows)
    else:
        with db.cursor() as cur:
            cur.executemany(statement.replace("?", "%s"), rows)


def normalized(source, raw, identities, links):
    if source == "sales_note":
        if set(raw) != {"Id","AccountId","CreatedDate","Body","OpportunityId"}:
            raise ValueError("Invalid CRM note")
        return dict(native_id=feedback.key(raw["Id"]), source=source,
                    account_id=identities["salesforce"][raw["AccountId"]],
                    occurred_at=feedback.utc(raw["CreatedDate"]), body=feedback.text(raw["Body"]),
                    opportunity_id=raw["OpportunityId"])
    row = feedback.normalize(source,raw,identities)
    if row["native_id"] in links:
        if source not in ("support","sales_call","portal","success"):
            raise ValueError("Conflicting native opportunity field")
        row["opportunity_id"] = feedback.key(links[row["native_id"]])
    return row


def activity(root, identities):
    files = {s:a.filename for s,a in feedback.ADAPTERS.items() if s!="salesforce"}
    files["sales_note"] = "sales_notes.jsonl"
    links = read(root/"deal_links.json")
    originals = {}
    counts = Counter()
    for source, filename in files.items():
        for raw in feedback.exports(root/filename):
            row = normalized(source,raw,identities,links)
            key = row["native_id"]
            if key in originals:
                raise ValueError("Duplicate primary record")
            originals[key] = row, raw
    if links.keys() - originals.keys():
        raise ValueError("Unknown record in link table")
    for retry in feedback.exports(root/"redeliveries.jsonl"):
        row = normalized(retry["source"],retry["raw"],identities,links)
        key = row["native_id"]
        if originals.get(key) != (row,retry["raw"]):
            raise ValueError("Conflicting redelivery")
        counts[key] += 1
    for key, (r, raw) in originals.items():
        yield (key,r["source"],r["account_id"],r["opportunity_id"],r["occurred_at"][:10],
               r["body"],json.dumps(raw["turns"]) if "turns" in raw else None,1+counts[key])


def load(db, root=ROOT):
    """Load a fresh connection. Temporary tables disappear when the connection closes."""
    schema = (SQL/"enterprise.sql").read_text()
    if isinstance(db,sqlite3.Connection):
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(schema)
    else:
        db.execute(schema)
    catalog = read(root/"accounts.json")
    identities = read(root/"identities.json")
    batch(db, "INSERT INTO ms_accounts VALUES (?,?,?,?,?,?)", [
        (a["account_id"],a["name"],a["region"],a["industry"],a["plan"],a["seats"])
        for a in catalog["accounts"]])
    batch(db, "INSERT INTO ms_grants VALUES (?,?)",
          [(v,i) for v,ids in catalog["grants"].items() for i in ids])
    changes = {}
    for change in feedback.exports(root/"deal_events.jsonl"):
        if change["id"] in changes or change["date"] not in WEEKS:
            raise ValueError("Invalid closing event")
        changes[change["id"]] = change
    crm = []
    for raw in feedback.exports(root/"opportunities.csv"):
        r = feedback.normalize("salesforce",raw,identities)
        if r["stage"]!="open":
            raise ValueError("Expected an opening snapshot")
        event = changes.pop(r["native_id"],{})
        crm.append((r["native_id"],r["account_id"],r["occurred_at"][:10],r["body"],
                    r["amount_cents"],event.get("date"),event.get("stage"),event.get("reason")))
    if changes:
        raise ValueError("Missing CRM record")
    batch(db, "INSERT INTO ms_opportunities VALUES (?,?,?,?,?,?,?,?)",crm)
    batch(db, "INSERT INTO ms_feedback VALUES (?,?,?,?,?,?,?,?)",list(activity(root,identities)))
    states = {}
    events = []
    for r in feedback.exports(root/"case_events.jsonl"):
        previous = states.get(r["id"],"open")
        if r["date"] not in WEEKS or (previous=="resolved") != (r["state"]=="reopened"):
            raise ValueError("Invalid case transition")
        states[r["id"]] = r["state"]
        events.append((r["id"],r["date"],r["state"]))
    batch(db,"INSERT INTO ms_case_events VALUES (?,?,?)",events)
    usage = []
    for r in feedback.exports(root/"usage.csv"):
        if r["week"] not in WEEKS:
            raise ValueError("Unexpected usage week")
        usage.append((r["account_id"],r["week"],*(int(r[k]) if r[k] else None
                      for k in ("active_users","searches","reports"))))
    batch(db,"INSERT INTO ms_usage VALUES (?,?,?,?,?)",usage)
    checks = [
        "SELECT 1 FROM ms_usage u JOIN ms_accounts a USING(account_id) WHERE u.active_users > a.seats",
        "SELECT 1 FROM ms_accounts a LEFT JOIN ms_usage u USING(account_id) GROUP BY a.account_id HAVING count(u.week) <> 12",
        "SELECT 1 FROM ms_case_events e JOIN ms_feedback f USING(id) WHERE f.source<>'support' OR e.changed < f.occurred",
        "SELECT 1 FROM ms_feedback f JOIN ms_opportunities o ON f.opportunity_id=o.id WHERE f.occurred < o.opened",
        "SELECT 1 FROM ms_feedback WHERE occurred < '2027-01-04' OR occurred > '2027-03-26'",
    ]
    for check in checks:
        if db.execute(check).fetchone():
            raise ValueError("Inconsistent enterprise history")
    return read(root/"library.json")


def report(db, library, viewer, day=WEEKS[-1]):
    if day not in WEEKS:
        raise ValueError("Unknown week")
    weeks = [w for w in WEEKS if w<=day]
    def scoped(sql, *params):
        return [dict(r) for r in query(db, sql, (viewer,*params)).fetchall()]

    accounts = scoped("""SELECT a.* FROM ms_accounts a JOIN ms_grants g USING(account_id)
                         WHERE g.viewer=? ORDER BY account_id""")
    deals = scoped("""WITH grants AS (SELECT account_id FROM ms_grants WHERE viewer=?)
                      SELECT o.id,o.account_id,o.opened,o.description,o.cents,
                          CASE WHEN o.closed<=? THEN o.closed END AS closed,
                          CASE WHEN o.closed<=? THEN o.outcome ELSE 'open' END AS stage,
                          CASE WHEN o.closed<=? THEN o.reason END AS reason
                      FROM ms_opportunities o JOIN grants g USING(account_id)
                      WHERE o.opened<=? ORDER BY o.id""",day,day,day,day)
    rows = scoped("""SELECT f.* FROM ms_feedback f JOIN ms_grants g USING(account_id)
                     WHERE g.viewer=? AND f.occurred<=? ORDER BY occurred DESC, id""",day)
    for row in rows:
        if row["turns"]:
            row["turns"] = json.loads(row["turns"])
    cases = scoped("""SELECT e.* FROM ms_case_events e JOIN ms_feedback f USING(id)
                      JOIN ms_grants g USING(account_id) WHERE g.viewer=? AND e.changed<=?
                      ORDER BY changed,id""",day)
    usage = scoped("""SELECT u.* FROM ms_usage u JOIN ms_grants g USING(account_id)
                      WHERE g.viewer=? AND u.week<=? ORDER BY u.week,account_id""",day)
    docs = []
    if accounts:
        for doc in library:
            active = [w for w in weeks if knowledge.eligible(doc,w)]
            if active:
                docs.append(dict(id=doc["id"], title=doc["title"], version=doc["version"],
                                 effective=doc["effective"], weeks=active,
                                 passages=[s["text"] for s in doc["sections"]]))
    amount = query(db,(SQL/"enterprise_exposure.sql").read_text(),(viewer,day,day,day)).fetchone()
    return dict(weeks=weeks, accounts=accounts, deals=deals, feedback=rows, cases=cases,
                usage=usage, documents=docs, linked_deals=amount["deals"], open_cents=int(amount["open_cents"]))


def snapshot(viewer="pm-1",day=WEEKS[-1]):
    with closing(sqlite3.connect(":memory:")) as db:
        library = load(db)
        return report(db,library,viewer,day)


def permitted(source,viewer,day):
    # Independent, fixed demo roles. A changed pilot scope requires a new mapping.
    granted = query(source,"SELECT account_id FROM account_grants WHERE viewer_id=? ORDER BY account_id",
                    (viewer,)).fetchall()
    if viewer != "pm-1" or [g["account_id"] for g in granted] != sorted(read(DATA/"catalog.json")["grants"]["pm-1"]):
        raise PermissionError("The enterprise cohort requires the original pilot role")
    return snapshot(viewer,day)


def weekly_summary():
    """One row per cutoff for the synthetic PM, with cumulative feedback and point-in-time CRM."""
    with closing(sqlite3.connect(":memory:")) as db:
        library = load(db)
        previous = 0
        for day in WEEKS:
            data = report(db, library, "pm-1", day)
            feedback_count = len(data["feedback"])
            users = [u["active_users"] for u in data["usage"]
                     if u["week"] == day and u["active_users"] is not None]
            yield dict(as_of=day, authorized_accounts=len(data["accounts"]),
                       weekly_feedback=feedback_count-previous, cumulative_feedback=feedback_count,
                       linked_open_deals=data["linked_deals"], linked_open_usd_cents=data["open_cents"],
                       reporting_accounts=len(users), weekly_active_users=sum(users))
            previous = feedback_count


if __name__ == "__main__":
    import csv
    import sys

    rows = list(weekly_summary())
    writer = csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
