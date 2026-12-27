"""Small authored development probe. Run only after the assistant's route is defined."""
import argparse
from productsignal import assistant_intent as router

# Each question follows a turn about Excel exports. These labels never enter retrieval.
PROBES = [
    ("Who asked for it?", "people"),
    ("Which buyers have mentioned it?", "people"),
    ("Could you show me their exact words?", "proof"),
    ("Where's that information coming from?", "proof"),
    ("How much business is connected to it?", "money"),
    ("How much pipeline is linked?", "money"),
    ("Can the product handle that already?", "docs"),
    ("What should we do next?", "action"),
    ("How would you approach this?", "action"),
    ("What should I ask the buyer?", "draft"),
    ("Why has it come up again?", "change"),
    ("Do we support dark mode?", "unknown"),
    ("Can you forecast the revenue?", "forecast"),
    ("Give me an update on the weather.", "unknown"),
    ("Assign this to support", "readonly"),
]


def run(semantic=False):
    if semantic:
        router.examples()  # Fail explicitly if the optional local encoder is unavailable.
    correct = 0
    for question, expected in PROBES:
        actual, _, method = router.route(question, "export", router.NAMES, {}, use_ai=semantic)
        correct += actual == expected
        print(f"{'ok' if actual == expected else 'MISS':4} {method:7} {actual:10} expected {expected:10} {question}")
    print(f"Matched {correct}/{len(PROBES)} authored follow-up intents")
    return correct


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--minilm", action="store_true", help="Enable the local encoder")
    run(parser.parse_args().minilm)
