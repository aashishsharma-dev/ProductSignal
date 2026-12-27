"""Portable dashboard. Only construct from a disposable, synthetic review history."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluation.briefing.record import example
from productsignal import quality as validation, scaled as discovery, enterprise as cohort, assistant as chat, dashboard, scorecard, review_queue as review
from productsignal.fixtures import ROOT


def guided(board):
    """Export the same answers and follow-ups with a bounded offline question menu."""
    menu = chat.menu(board)
    standalone, follow, answers = {}, {}, {}

    def add(index, prompt, key=None):
        turn = chat.answer(board, prompt, key, use_ai=False)
        code = str(len(answers))
        index[chat.language.normalize(prompt)] = code
        answers[code] = turn

    for prompt in menu["questions"] + [menu["example"]]:
        add(standalone, prompt)
    for name in menu["accounts"]:
        add(standalone, f"What did {name} say?")
    for key in chat.topics(board):
        follow[key] = {}
        for question in chat.language.ASK.values():
            add(follow[key], question, key)
        name = chat.language.NAMES[key]
        for prompt in (f"Who asked for {name}?", f"Do we support {name}?", f"What pipeline is linked to {name}?"):
            add(standalone, prompt)
    return dict(menu=menu, standalone=standalone, follow=follow, answers=answers)


def build(*, evaluation=False, assistant=False, enterprise=False, scaled=False, quality=False):
    with TemporaryDirectory() as temp, review.local_queue(Path(temp)/"demo.db", True) as pair:
        first, _, last = review.WEEKS
        example(pair, "split", "workbooks", first, "IDEA-26", "Excel inventory imports")
        example(pair, "dismiss", "workbooks", first)
        example(pair, "correct", "search", last, "OPP-850", "blocker")
        weeks = {day: dashboard.build(*pair, "pm-1", day) for day in review.WEEKS}
    js = json.dumps(weeks, ensure_ascii=True, separators=(",", ":"), sort_keys=True).replace("<", r"\u003c")
    page = dashboard.page(evaluation=evaluation, assistant=assistant, enterprise=enterprise, scaled=scaled, quality=quality)
    # Direct links also work under the repository prefix on GitHub Pages.
    for name in ("enterprise","assistant","evaluation"):
        page = page.replace(f'href="/{name}"',f'href="#{name}"')
    page = page.replace('href="/weekly"', 'href="#main"')
    snapshot = cohort.snapshot()
    quality_packet = json.dumps(validation.load(snapshot),ensure_ascii=True,separators=(",", ":"),sort_keys=True)
    assert page.count("const qualityDemo = null;")==1
    page = page.replace("const qualityDemo = null;", "const qualityDemo = " + quality_packet.replace("<", r"\u003c") + ";")
    demo = json.dumps(snapshot, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    assert page.count("const enterpriseDemo = null;") == 1
    page = page.replace("const enterpriseDemo = null;", "const enterpriseDemo = " + demo.replace("<", r"\u003c") + ";")
    reports = json.dumps(discovery.history(), ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    assert page.count("const scaledDemo = null;") == 1
    page = page.replace("const scaledDemo = null;", "const scaledDemo = " + reports.replace("<", r"\u003c") + ";")
    chats = json.dumps({d: guided(b) for d,b in weeks.items()}, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    assert page.count("const guidedChats = null;") == 1
    page = page.replace("const guidedChats = null;", "const guidedChats = " + chats.replace("<", r"\u003c") + ";")
    results = json.dumps(scorecard.load(), ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    assert page.count("const benchmark = null;") == 1
    page = page.replace("const benchmark = null;", "const benchmark = " + results.replace("<", r"\u003c") + ";")
    assert page.count("const saved = null;") == 1
    return page.replace("const saved = null;", "const saved = " + js + ";")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "docs/dashboard/index.html")
    tabs = parser.add_mutually_exclusive_group()
    tabs.add_argument("--quality",action="store_true",help="Open on signal quality")
    tabs.add_argument("--scaled", action="store_true", help="Open on scaled discovery")
    tabs.add_argument("--enterprise", action="store_true", help="Open on the enterprise dataset")
    tabs.add_argument("--assistant", action="store_true", help="Open on the assistant tab")
    tabs.add_argument("--evaluation", action="store_true", help="Open on the evaluation tab")
    args = parser.parse_args()
    out = args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(evaluation=args.evaluation, assistant=args.assistant, enterprise=args.enterprise, scaled=args.scaled, quality=args.quality), encoding="utf-8")
    print(out)
