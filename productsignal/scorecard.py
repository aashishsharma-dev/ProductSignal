"""Read a pregraded, versioned artifact. No evaluation inputs or labels in the app."""
from .fixtures import ROOT, query, read
from .review_queue import signature

PATH = ROOT / "productsignal/scorecard.json"


def load():
    packet = read(PATH)
    if packet["version"] != 1 or signature(packet["report"]) != packet["digest"]:
        raise ValueError("Invalid evaluation artifact")
    return packet


def permitted(source, viewer):
    # A frozen comparison cannot be partitioned after grading. Fail closed on grant drift.
    rows = query(source, "SELECT account_id FROM account_grants WHERE viewer_id=? ORDER BY account_id",
                 (viewer,)).fetchall()
    packet = load()
    if viewer != "pm-1" or signature([r["account_id"] for r in rows]) != packet["report"]["scope"]:
        raise PermissionError("This comparison requires the original synthetic PM scope.")
    return packet
