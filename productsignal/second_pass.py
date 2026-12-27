"""Apply Lesson 6 to scoped records or ephemeral practice text. No production writes."""
from contextlib import contextmanager
from threading import Lock

from .caution import cautious
from .checks import exposure
from .hybrid import hybrid, preview
from .qwen import session, Unavailable
from .reasoning import assess

_BUSY = Lock()


@contextmanager
def on_demand():
    """Lazy startup, one model process at most, released at the end of this request."""
    from contextlib import ExitStack

    with ExitStack() as cleanup:
        complete = None
        tried = False

        def generate(messages, schema):
            nonlocal tried, complete
            if not tried:
                tried = True
                if not _BUSY.acquire(blocking=False):
                    raise Unavailable("Busy")
                cleanup.callback(_BUSY.release)
                complete = cleanup.enter_context(session())
            if not complete:
                raise Unavailable("Not ready")
            return complete(messages, schema)

        yield generate


def interpret(row, complete):
    result = assess(row["text"], row["decision"], complete)
    result.pop("raw")  # Invalid raw model output stays out of the UI.
    if result["answer"] and result["answer"]["quote"] not in row["text"]:
        result["answer"] = None
    guarded = cautious(row["text"], result)
    return dict(result, cautious=guarded["after"], cautious_reason=guarded["reason"])


def trial(text):
    initial = preview(text)["result"]
    with on_demand() as complete:
        return {"baseline": initial, "result": interpret(initial, complete)}


def snapshot(db, viewer, day=None, **kwargs):
    initial = hybrid(db, viewer, day=day, **kwargs)
    if initial is None:
        return None
    with on_demand() as complete:
        rows = [dict(**r, result=interpret(r, complete)) for r in initial["requests"]]
    ids = [r["record_id"] for r in rows if r["result"]["cautious"] == "include"]
    return dict(as_of=initial["as_of"], source=initial["source"], requests=rows,
                before=initial["metrics"]["validated"],
                after=exposure(db, viewer, initial["as_of"], ids))
