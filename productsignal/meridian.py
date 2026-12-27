"""Build or verify the separate Meridian portfolio cohort. No database or model required."""
import argparse
import csv
from datetime import date, timedelta
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from random import Random

from .feedback import ADAPTERS
from .fixtures import DATA, read
from .meridian_text import LEADS, PLACES, SECTORS, NEEDS, STORIES, narrative

ROOT = DATA / "enterprise"
SEED = 20270326
WEEKS = [(date(2027, 1, 8) + timedelta(weeks=w)).isoformat() for w in range(12)]
COUNTS = dict(sales_note=500, support=300, portal=100, sales_call=50, email=120, success=80)
PREFIX = dict(sales_note="NOTE", support="CS", portal="FR", sales_call="CALL", email="MAIL", success="QBR")
ALIASES = dict(salesforce="001-X", support="org", portal="tenant", sales_call="room", email="contact", success="site")
FEATURED = [
    ("Briarport Freight", 6, "federation"), ("Juniper Bay Transit", 0, "xlsx"),
    ("Kestrel Ridge University", 2, "login"), ("Linden Quay Markets", 3, "pdf"),
    ("Sparrow Point Advisory", 9, "unclear"), ("Bellstone Credit Union", 7, "access"),
    ("Redwood Inlet Advisory", 9, "federation"), ("Skyreach Manufacturing", 1, "xlsx"),
    ("Lakeshore Fabrication", 1, "upload"), ("Brightfall Water Authority", 4, "mobile"),
    ("Hollowbend Health Network", 5, "federation"), ("Tidebourne Freight", 6, "federation"),
    ("Sandbar Power Cooperative", 8, "xlsx"),
]


def account(i):
    return f"MS-{i:03d}"


def opportunity(i):
    return f"OP-{i:04d}"


def timestamp(week, weekday=0, hour=10):
    day = date.fromisoformat(WEEKS[week]) - timedelta(days=4-weekday)
    return f"{day}T{hour:02d}:00:00Z"


def catalog(rng):
    names = [(a, b) for a in LEADS for b in PLACES]
    rng.shuffle(names)
    rows, profiles = [], {}
    for i in range(1,101):
        if i <= len(FEATURED):
            name, sector, need = FEATURED[i-1]
        else:
            sector = rng.randrange(len(SECTORS))
            name = " ".join((*names.pop(), SECTORS[sector][1]))
            need = SECTORS[sector][-1]
        size = rng.choice([120,180,250,350,500,750,1250,2000,4000,8000])
        if i == 1:
            size = 2000
        rows.append(dict(account_id=account(i), name=name, industry=SECTORS[sector][0],
                         region=rng.choice(["West","Central","Northeast","Southeast"]),
                         plan="Enterprise" if size >= 1000 else rng.choice(["Business","Enterprise"]),
                         seats=size))
        profiles[i] = sector, need, rng.choice(["price","training","access","latency","pdf","retention"])
    # Distinct source keys resolve to one canonical account, even for similar names.
    rows[93]["name"], rows[94]["name"] = "Foxglove Valley Transit", "Foxglove Valley Transit Authority"
    identities = {channel: {f"{prefix}-{i:04d}":account(i) for i in profiles}
                  for channel,prefix in ALIASES.items()}
    grants = {"pm-1":[account(i) for i in range(1,97)],
              "seller-1":[account(i) for i in range(1,13)],
              "seller-2":[account(i) for i in range(89,101)]}
    return dict(accounts=rows, grants=grants), identities, profiles


def deals(rng, profiles, customers):
    rows, closes, available = [], [], {i:[] for i in profiles}
    kinds = ["Expansion","Renewal","New division","Services"]
    for j in range(1,251):
        i = (j-1)%100+1
        _, need, extra = profiles[i]
        primary = j <= 100
        start = 0 if primary else rng.randrange(1,10)
        ref = opportunity(j)
        title, description = NEEDS[need if primary else extra][:2]
        if j == 1:
            description = "Cross-tenant enterprise search is required before expanding to the acquired division."
        seats = customers[i-1]["seats"]
        amount = max(15000, round(seats*rng.uniform(65,360)/5000)*5000)
        if not primary:
            amount = max(7500, amount//2)
        amount = {1:850000,2:500000,5:165000}.get(j,amount)
        when = timestamp(start,0,8)
        # Opening inventory already existed when observation started. Supply
        # distinct business dates in the preceding quarter, independently of feedback.
        if primary:
            prior = date(2027,1,4) - timedelta(days=1+(j*31)%91)
            prior -= timedelta(days=max(0,prior.weekday()-4))
            when = f"{prior}T{9+j%8:02d}:00:00Z"
        rows.append(dict(Id=ref,AccountId=f"001-X-{i:04d}",CreatedDate=when,LastModifiedDate=when,
                         Stage="open",Amount=f"{amount}.00",CurrencyIsoCode="USD",
                         Description=f"{kinds[0] if primary else rng.choice(kinds[1:])} · {title}. {description}"))
        closed = None
        if j == 5 or (j > 13 and rng.random() < .43):
            stage = "closed_lost" if j == 5 or rng.random() < .48 else "closed_won"
            closed = 7 if j == 5 else rng.randint(start+2,11)
            reason = (rng.choice([None, "timing", "budget freeze", "procurement deferred",
                                 "incumbent renewed", "pricing"]) if stage == "closed_lost" else None)
            closes.append(dict(id=ref, date=WEEKS[closed], stage=stage, reason="timing" if j==5 else reason))
        available[i].append((ref,start,closed))
    return rows, closes, available


def raw_event(channel, i, native, stamp, content, ref):
    if channel == "sales_note":
        return dict(Id=native,AccountId=f"001-X-{i:04d}",OpportunityId=ref,CreatedDate=stamp,Body=content)
    spec = ADAPTERS[channel]
    external = f"{ALIASES[channel]}-{i:04d}"
    if channel == "portal":
        external = {"tenant":external}
    if channel == "sales_call":
        content = [dict(speaker=role,text=line) for role,line in content]
    event = {spec.identity:native, spec.customer:external, spec.event:stamp, spec.updated:stamp,
             spec.content:content}
    if channel == "email":
        event["crm_opportunity"] = ref
    return event


def observations(rng, profiles, available):
    exports, links, retries, status = {}, {}, [], []
    candidates = list(range(14,101))
    # A few large rollouts generate a disproportionate number of tickets.
    weights = [5 if i%11 == 0 else 2 if i%3 == 0 else 1 for i in candidates]
    for channel, count in COUNTS.items():
        batch = []
        for n in range(1,count+1):
            native = PREFIX[channel] + f"-{n:04d}"
            if n <= len(STORIES[channel]):
                i, week, body = STORIES[channel][n-1]
                ref = opportunity(i)
            else:
                i = (n if channel == "sales_note" and 14 <= n <= 100
                     else rng.choices(candidates, weights)[0])
                sector, main, secondary = profiles[i]
                week = rng.choices(range(12),[4,5,6,6,7,7,8,8,10,11,11,12])[0]
                options = [main,secondary,"xlsx","federation","retention","pdf","training","login",
                           "mobile","price","unclear","positive"]
                odds = [24,12,6,3+week,5,5,4,4,3,5,6,8]
                if channel in ("portal","support"):
                    odds[-3:] = [0,0,0]
                    if channel == "support":
                        odds[7] = 12
                key = rng.choices(options, odds)[0]
                body = narrative(rng,channel,key,sector,week)
                if channel == "sales_call" and n % 3 == 0:
                    body[-1:] = [
                        ("seller","Who else should we involve in the follow-up?"),
                        ("customer",f"Invite the {SECTORS[sector][2]} lead. They coordinate {SECTORS[sector][3]}."),
                        ("seller","I'll send a summary for you to check before the next session.")]
                eligible = [d for d,start,end in available[i] if start <= week and (end is None or week < end)]
                rate = dict(sales_note=.88,email=.72,support=.22,portal=.31,success=.46,sales_call=.8)
                ref = rng.choice(eligible) if eligible and rng.random()<rate[channel] else None
            when = timestamp(week,rng.randrange(5),rng.randrange(9,18))
            if channel in ("success","portal","sales_call","support") and ref:
                links[native] = ref
            raw = raw_event(channel,i,native,when,body,ref)
            if channel in ("sales_call","success"):
                raw[ADAPTERS[channel].updated] = when[:11]+f"{int(when[11:13])+1:02d}:30:00Z"
            batch.append(raw)
            if channel == "support":
                if n == 2:
                    status.extend([dict(id=native, date=WEEKS[8], state="resolved"),
                                   dict(id=native, date=WEEKS[10], state="reopened")])
                elif n == 3:
                    status.append(dict(id=native,date=WEEKS[8],state="resolved"))
                elif n > 6 and week < 11 and rng.random() < .71:
                    status.append(dict(id=native,date=WEEKS[min(week+rng.randint(1,3),11)],state="resolved"))
        # Exact transport redeliveries are separate from unique business records.
        retries.extend(dict(source=channel,raw=row) for row in batch[-3:])
        exports["sales_notes.jsonl" if channel=="sales_note" else ADAPTERS[channel].filename] = (
            {"ideas":batch} if channel=="portal" else batch)
    return dict(exports, **{"deal_links.json":links, "redeliveries.jsonl":retries, "case_events.jsonl":status})


def telemetry(rng, customers):
    usage = []
    for i, row in enumerate(customers,1):
        base = rng.uniform(.25,.83)
        growth = rng.uniform(-.012,.024)
        for week, day in enumerate(WEEKS):
            rate = min(.98,max(.03,base + week*growth + rng.uniform(-.045,.045)))
            if i == 1:
                rate = [.70,.71,.73,.72,.64,.58,.54,.50,.47,.43,.41,.40][week]
            if i == 3 and week in (4,5,6,7,10):
                rate *= .42
            active = round(rate * row["seats"])
            if i == 22 and week == 3:
                active = 0
            missing = (i*13+week)%53 == 0 and i>3
            usage.append(dict(account_id=row["account_id"],week=day,
                              active_users="" if missing else active,
                              searches="" if missing else active*rng.randint(3,31),
                              reports="" if missing else round(active*rng.uniform(.05,2.8))))
    return usage


def documents():
    library = read(DATA/"knowledge/library.json")
    for item in read(DATA/"catalog.json")["documents"]:
        library.append(dict(id=item["document_id"], version=1, title=item["title"],
                            status=item["status"], audience="customer", published=item["published_on"],
                            effective=item["published_on"], until=None, sections=[dict(section="Overview",text=item["body"])]))
    for code, name, body in [
        ("31","Workspace onboarding","Administrators can invite team members under Settings → Members. New members receive a link that expires after seven days."),
        ("32","Sign-in troubleshooting","Check the user assignment and configured identity provider. If the browser loops, record the time and contact support."),
        ("33","Mobile availability","Reading saved runbooks requires a network connection. Mobile users can bookmark a runbook for quick access."),
        ("34","Inventory onboarding","The onboarding wizard accepts the supplied UTF-8 CSV template. Keep the header row and use one row per item."),
        ("35","Search diagnostics","Workspace administrators can review query times in the activity panel. Report the workspace and approximate time of a delayed search."),
    ]:
        library.append(dict(id="KB-"+code, version=1,title="Meridian · "+name,status="approved",
                            audience="customer",published="2027-01-04",effective="2027-01-04",
                            until=None, sections=[dict(section=name,text=body)]))
    return library


def serialize(path, rows):
    if path.endswith(".csv"):
        buf = StringIO(newline="")
        writer = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue().encode()
    if path.endswith(".jsonl"):
        return "".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows).encode()
    return (json.dumps(rows,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()


def bundle(seed=SEED):
    rng = Random(seed)
    customers, ids, profiles = catalog(rng)
    crm, changes, available = deals(rng,profiles,customers["accounts"])
    files = observations(rng,profiles,available)
    files.update({"accounts.json":customers,"identities.json":ids,"opportunities.csv":crm,
                  "deal_events.jsonl":changes,"usage.csv":telemetry(rng,customers["accounts"]),
                  "library.json":documents()})
    result = {name:serialize(name, rows) for name,rows in files.items()}
    manifest = dict(version=1, seed=seed, weeks=WEEKS,
                    files={name:sha256(raw).hexdigest() for name,raw in result.items()})
    result["manifest.json"] = serialize("manifest.json",manifest)
    return result


def verify(root=ROOT, seed=SEED):
    for name, payload in bundle(seed).items():
        if (root/name).read_bytes() != payload:
            raise ValueError(f"Regeneration mismatch in {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="Write to a new or empty directory")
    parser.add_argument("--seed",type=int,default=SEED)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
        if any(args.out.iterdir()):
            parser.error("Use an empty output directory. Existing fixtures are preserved.")
        for name, payload in bundle(args.seed).items():
            (args.out/name).write_bytes(payload)
    verify(args.out or ROOT,args.seed)
    print(f"Verified 12 weeks of Meridian exports, seed {args.seed}")


if __name__ == "__main__":
    main()
