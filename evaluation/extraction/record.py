"""Rebuild the model replay from scoped synthetic inputs, without reading answer keys."""
from contextlib import closing
from datetime import date
import json
import sys

from productsignal import feedback, extraction as ex
from productsignal.second_pass import on_demand


def record():
    responses = {}
    with closing(feedback.fixture()) as db, on_demand() as complete:
        for viewer, day in (("pm-1", ex.TUESDAY), ("pm-1", feedback.FRIDAY), ("seller-2", ex.TUESDAY)):
            for item in feedback.inbox(db, viewer, day)["items"]:
                text = item["body"]
                key = ex.cache_key(text, ex.split(text))
                if key not in responses:
                    result = ex.predict(text, complete)
                    if result:
                        responses[key] = result
                        print(item["native_id"], result, file=sys.stderr, flush=True)
    return responses


if __name__ == "__main__":
    print(json.dumps(record(), indent=2, sort_keys=True))
