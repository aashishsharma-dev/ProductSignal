"""Model-only run. No access to challenge answers."""
import json
from pathlib import Path

from productsignal.extraction import extract
from productsignal.second_pass import on_demand


if __name__ == "__main__":
    inputs = json.loads(Path(__file__).with_name("challenge.json").read_text())
    with on_demand() as complete:
        results = {key: extract(text, complete=complete) for key, text in inputs}
    print(json.dumps(results, indent=2))
