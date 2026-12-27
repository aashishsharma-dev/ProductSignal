"""Read the synthetic evaluation as a whole. No labels or graders in discovery."""
from .fixtures import ROOT, read
from .review_queue import signature

PATH = ROOT / "productsignal/quality_report.json"
DIGEST = "7fe2f197f5d5c7b492bb458274db292851e78ddac7431fa4813877d0add127e4"


def load(snapshot):
    packet = read(PATH)
    report = packet["report"]
    if packet["version"]!=1 or packet["digest"]!=DIGEST or signature(report)!=DIGEST:
        raise ValueError("Invalid discovery evaluation")
    # Aggregated scores cannot be filtered safely after grading.
    if signature(snapshot)!=report["scope"]:
        raise PermissionError("Discovery report requires the frozen PM snapshot")
    return packet
