"""Hybrid workbook retrieval reuses the scoped comparison and existing SQL totals."""
from .checks import exposure
from .embeddings import AMBIGUOUS_EXAMPLE, local_encoder
from .fixtures import ROOT, read
from .intent import validate
from .semantic import DEFAULT_CUT, ModelUnavailable, classify, compare

REFERENCE = read(ROOT / "productsignal" / "hybrid_reference.json")


def explain(prediction):
    return {**prediction, **validate(prediction["text"], prediction["rule"], prediction["semantic"])}


def preview(text, encoder=local_encoder):
    source, _, rows = classify([text], DEFAULT_CUT, encoder)
    if source != "local":
        raise ModelUnavailable
    return {"source": source, "threshold": DEFAULT_CUT, "result": explain(rows[0])}


def hybrid(db, viewer, day=None, threshold=DEFAULT_CUT, encoder=local_encoder):
    data = compare(db, viewer, day, threshold, encoder)
    if data is None:
        return None
    rows = [explain(row) for row in data["requests"]]
    # Union once at the source-record level. A second SQL deduplication is by deal ID.
    metrics = data["metrics"]
    for key, ids in (
        ("union", [r["record_id"] for r in rows if r["candidate"]]),
        ("validated", [r["record_id"] for r in rows if r["decision"] == "include"]),
    ):
        metrics[key] = exposure(db, viewer, data["as_of"], ids)
    _, _, extra = classify([AMBIGUOUS_EXAMPLE], threshold, encoder)
    return dict(as_of=data["as_of"], threshold=threshold, source=data["source"],
                requests=rows, metrics=metrics, benchmark=REFERENCE,
                practice=[explain(p) for p in data["practice"] + extra])
