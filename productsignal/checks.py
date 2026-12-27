"""Narrow checks for selected evidence. No automatic discovery or text classification."""
from .fixtures import SQL, query


def visible(db, viewer, week, account=None, thread=None):
    statement = """SELECT * FROM visible_records WHERE viewer_id = ? AND as_of = ?"""
    values = [viewer, week]
    if account is not None:
        statement += " AND account_id = ?"
        values.append(account)
    if thread is not None:
        statement += " AND thread_id = ?"
        values.append(thread)
    statement += " ORDER BY occurred_on, record_id"
    return [dict(row) for row in query(db, statement, values)]


def documents(db, week):
    # Both approved documents are public to all fixture users.
    rows = query(db, """SELECT document_id, title, body FROM documents
                        WHERE status = 'approved' AND published_on <= ?
                        ORDER BY document_id""", (week,))
    return [dict(row) for row in rows]


def exposure(db, viewer, week, ids, *, discovery=False):
    statement = (SQL / "exposure.sql").read_text()
    if discovery:
        statement = statement.replace("FROM visible_records", "FROM visible_discovery")
    slots = ", ".join("?" for _ in ids) or "NULL"
    row = query(db, statement.replace("/*ids*/", slots), (viewer, week, *ids)).fetchone()
    return {k: int(row[k]) for k in row.keys()}


def incident(db, viewer, week, account, thread):
    """Replay explicit source events for one thread. Never infer status from prose."""
    rows = visible(db, viewer, week, account, thread)
    tasks = []
    events = {}
    for row in rows:
        kind = row["event_type"]
        if kind == "admin_open":
            tasks.append(row["record_id"])
        elif kind != "comment":
            events.setdefault(row["occurred_on"], set()).add(kind)
    if not events:
        return None

    state = "unknown"
    for kinds in events.values():
        if len(kinds) > 1:
            state = "conflict"  # Day precision cannot establish order.
        elif "confirmed_restored" in kinds:
            state = "resolved"
        elif "seller_resolved" in kinds:
            state = "unverified" if state == "unknown" else "conflict"
        elif state in ("unverified", "conflict"):
            state = "conflict"
        elif state in ("resolved", "reopened"):
            state = "reopened"
        else:
            state = "open"
    return {"state": state, "customer_follow_up": state in ("open", "reopened"),
            "internal_tasks": tasks, "citations": [r["record_id"] for r in rows]}


def latest_review(db, viewer, week, account, thread):
    """Require a current grant even for a historical decision."""
    return query(db, """
        SELECT p.as_of, p.decision, p.review_id
        FROM prior_reviews AS p
        JOIN visible_records AS r
          ON r.as_of = p.as_of AND r.record_id = p.record_id
         AND r.viewer_id = p.reviewer_id
        WHERE r.viewer_id = ? AND p.as_of < ? AND r.account_id = ? AND r.thread_id = ?
        ORDER BY p.as_of DESC, p.review_id DESC LIMIT 1
    """, (viewer, week, account, thread)).fetchone()


def unchanged_dismissal(db, viewer, week, account, thread):
    """A timestamp-only refresh should not generate another recommendation."""
    last = latest_review(db, viewer, week, account, thread)
    if not last or last["decision"] != "dismiss":
        return False

    def material(day):
        rows = visible(db, viewer, day, account, thread)
        return [{k: v for k, v in r.items() if k not in ("as_of", "updated_on")} for r in rows]

    return material(last["as_of"]) == material(week)
