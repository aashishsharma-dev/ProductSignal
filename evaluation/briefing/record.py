"""Collect local Qwen drafts on synthetic input only. Does not access the user's database."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from time import perf_counter
from uuid import uuid4

from productsignal import briefing, briefing_ai as ai, review_queue as review
from productsignal.second_pass import on_demand


def example(pair, action, signal, day, native=None, value=None):
    board = review.queue(*pair, "pm-1", day)
    card = next(c for c in board["cards"] if c["id"] == signal)
    key = next((r["key"] for r in card["evidence"] if r["native_id"] == native), None)
    cmd = review.Command(signal=signal, as_of=day, version=card["version"], action=action,
                         evidence=key, value=value, reason="Synthetic briefing exercise", request_id=uuid4())
    review.queue(*pair, "pm-1", day, cmd)


def examples():
    with TemporaryDirectory() as tmp, review.local_queue(Path(tmp)/"demo.db", True) as pair:
        first, _, last = review.WEEKS
        for stage in ("original", "split", "dismissed", "reviewed"):
            if stage == "split":
                example(pair, "split", "workbooks", first, "IDEA-26", "Excel inventory imports")
            if stage == "dismissed":
                example(pair, "dismiss", "workbooks", first)
            if stage == "reviewed":
                example(pair, "correct", "search", last, "OPP-850", "blocker")
            yield stage, [briefing.facts(*pair,"pm-1",day) for day in review.WEEKS]


def record():
    outputs = {}
    with on_demand() as generate:
        for stage, weeks in examples():
            for week in weeks:
                args, subjects = ai.agenda_args(week)
                if args and ai.replay_key(args) not in outputs:
                    raw, tokens = generate(*args)
                    outputs[ai.replay_key(args)] = raw
                    try:
                        lines = ai.validate_agenda(raw, subjects)
                        verdict = f"{len(lines)}/{len(subjects)} lines accepted"
                    except ValueError as exc:
                        verdict = str(exc)
                    print(stage, week["as_of"], "summary", tokens, raw, verdict, flush=True)
                for s in week["signals"]:
                    choices = ai.prepare(s)
                    if not choices:
                        continue
                    args = ai.inputs(choices)
                    key = ai.replay_key(args)
                    if key in outputs:
                        continue
                    start = perf_counter()
                    raw, tokens = generate(*args)
                    outputs[key] = raw
                    try:
                        ai.validate(raw, choices)
                        verdict = "ok"
                    except ValueError as exc:
                        verdict = str(exc)
                    print(stage, week["as_of"], s["title"], tokens, round(perf_counter()-start,1),
                          raw, verdict, flush=True)
    return outputs


if __name__ == "__main__":
    results = record()
    out = Path(".runtime/briefing-drafts.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, sort_keys=True, indent=2)+"\n")
