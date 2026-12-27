"""Compare the two latest stored snapshots under one viewer's current grants."""
import argparse

from .checks import incident, visible
from .fixtures import query


def deals(db, viewer, day):
    rows = query(db, """
        SELECT o.opportunity_id, o.account_id, o.stage, o.amount_cents
        FROM opportunities AS o
        JOIN account_grants AS g ON g.account_id = o.account_id
        WHERE g.viewer_id = ? AND o.as_of = ?
        ORDER BY o.opportunity_id
    """, (viewer, day))
    return {r["opportunity_id"]: dict(r) for r in rows}


def changed_fields(before, after):
    return {k for k in after if k != "as_of" and before[k] != after[k]}


def weekly_changes(db, viewer):
    dates = [str(r["as_of"]) for r in db.execute(
        "SELECT as_of FROM snapshots ORDER BY as_of DESC LIMIT 2")]
    if len(dates) != 2:
        raise ValueError("Two stored snapshots are required for a comparison.")
    current, prior = dates

    def records(day):
        return {r["record_id"]: r for r in visible(db, viewer, day)}

    before, after = records(prior), records(current)
    fresh = sorted(after.keys() - before.keys())
    edited, refreshed = [], []
    for key in sorted(before.keys() & after.keys()):
        changes = changed_fields(before[key], after[key])
        if changes == {"updated_on"}:
            refreshed.append(key)
        elif changes:
            edited.append(key)

    transitions = []
    touched = {(after[k]["account_id"], after[k]["thread_id"]) for k in fresh + edited}
    for account, thread in sorted(touched):
        old = incident(db, viewer, prior, account, thread)
        new = incident(db, viewer, current, account, thread)
        prior_state = old["state"] if old else "unseen"
        if new and prior_state != new["state"]:
            transitions.append({"account": account, "thread": thread, "before": prior_state,
                                **new})

    old_deals, new_deals = deals(db, viewer, prior), deals(db, viewer, current)
    deal_changes = [{"id": key, "before": old_deals.get(key), "after": new_deals.get(key)}
                    for key in sorted(old_deals.keys() | new_deals.keys())
                    if old_deals.get(key) != new_deals.get(key)]
    return {"prior": prior, "current": current, "new": fresh, "edited": edited,
            "refresh_only": refreshed, "missing": sorted(before.keys() - after.keys()),
            "incidents": transitions, "deals": deal_changes}


def describe_deal(row):
    if not row:
        return "absent from snapshot"
    dollars, cents = divmod(row["amount_cents"], 100)
    return f"{row['account_id']} {row['stage'].replace('_', ' ')} ${dollars:,}.{cents:02d}"


def display(report, viewer):
    lines = [f"Meridian Systems   |   {viewer}   |   {report['prior']} → {report['current']}"]
    for key, label in [("new", "New records"), ("edited", "Material edits"),
                       ("refresh_only", "Timestamp only"), ("missing", "Missing from latest")]:
        ids = report[key]
        lines.append(f"{label:<21} {len(ids):2}   {', '.join(ids)}".rstrip())
    for item in report["incidents"]:
        lines.append(f"{item['account']} / {item['thread']}   {item['before']} → {item['state']}"
                     f"   [{', '.join(item['citations'])}]")
        if item["internal_tasks"]:
            lines.append("  Internal cleanup still open   " + ", ".join(item["internal_tasks"]))
    for item in report["deals"]:
        lines.append(f"{item['id']}   {describe_deal(item['before'])} → {describe_deal(item['after'])}")
    if report["deals"]:
        lines.append("Deal changes alone do not establish a cause.")
    return "\n".join(lines)


def main():
    from .ingest import connect_local, sync

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", help=argparse.SUPPRESS)
    parser.add_argument("--viewer", choices=["pm-1", "seller-1", "seller-2"], default="pm-1")
    args = parser.parse_args()
    try:
        with connect_local(args.socket) as db:
            status = sync(db)
            report = weekly_changes(db, args.viewer)
    except ValueError as error:
        parser.error(str(error))
    print(f"Snapshot imports   {sum(status.values())} loaded, {len(status) - sum(status.values())} unchanged")
    print(display(report, args.viewer))


if __name__ == "__main__":
    main()
