"""A temporary queue for demonstrating the Excel split. No access to the PM database."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from productsignal.review_queue import Command, WEEKS, local_queue, queue


def excel(board):
    return next(c for c in board["cards"] if c["id"] == "workbooks")


def rehearsal():
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "exercise.db"
        week = WEEKS[0]
        with local_queue(path, True) as pair:
            group = excel(queue(*pair, "pm-1", week))
            request = next(r for r in group["evidence"] if r["native_id"] == "IDEA-26")
            split = Command(signal=group["id"], as_of=week, version=group["version"],
                            action="split", evidence=request["key"], request_id=uuid4(),
                            value="Excel inventory imports",
                            reason="The library needs to bring files into inventory. The other buyers need exports.")
            revised = excel(queue(*pair, "pm-1", week, split))
            dismiss = Command(signal=group["id"], as_of=week, version=revised["version"],
                              action="dismiss", request_id=uuid4(),
                              reason="Two buyers want exports. Revisit when an independent buyer adds evidence.")
            queue(*pair, "pm-1", week, dismiss)
        with local_queue(path, False) as pair:
            return {week:queue(*pair,"pm-1",week) for week in WEEKS}


if __name__ == "__main__":
    for day, board in rehearsal().items():
        group = excel(board)
        print(day, group["status"], group["accounts"], "export accounts /",
              len(group["history"]), "saved decisions")
