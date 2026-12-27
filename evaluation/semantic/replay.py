"""Build the fixture replay from released synthetic data only. Never load labels."""
from hashlib import sha256
from pathlib import Path
import json

from productsignal.embeddings import local_encoder
from productsignal.fixtures import ROOT, offline
from productsignal.excel import request_rows


def build():
    # Only aggregate results cross into the app. The grading records stay here.
    run = json.loads(Path(__file__).with_name("first-run.json").read_text())
    target = ROOT / "productsignal" / "semantic_reference.json"
    from productsignal.embeddings import AMBIGUOUS_EXAMPLE, PRACTICE
    db = offline()
    texts = {*PRACTICE, AMBIGUOUS_EXAMPLE}
    for viewer in ["pm-1", "seller-2"]:
        for day in ["2027-01-08", "2027-01-15"]:
            texts.update(row["body"] for row in request_rows(db, viewer, day))
    db.close()
    texts = sorted(texts)
    scores = local_encoder().scores(texts)
    replay = {sha256(t.encode()).hexdigest(): score for t, score in zip(texts, scores, strict=True)}
    target.write_text(json.dumps({"summary": run["summary"], "scores": replay}, indent=2)+"\n")


if __name__ == "__main__":
    build()
