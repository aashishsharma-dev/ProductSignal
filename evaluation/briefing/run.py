"""Replay the dev example in isolation and report validation coverage, not model accuracy."""
from .record import examples
from productsignal import briefing_ai as ai


def run():
    topics, agendas = {}, {}
    for stage, weeks in examples():
        for data in weeks:
            report = ai.compose(data)
            assert report["totals"] == data["totals"]
            args, subjects = ai.agenda_args(report)
            if args:
                agendas[ai.replay_key(args)] = [bool(s.get("agenda_line")) for s, _ in subjects.values()]
            for s in report["signals"]:
                choices = ai.prepare(s)
                if choices:
                    topics[ai.replay_key(ai.inputs(choices))] = bool(s["draft"])
                sources = {r["id"] for r in s["evidence"]}
                if s.get("draft"):
                    assert s["draft"]["citation"] in sources
                if s.get("agenda_line"):
                    assert s["agenda_citation"] in sources
            if stage == "reviewed":
                t = report["totals"]
                print(report["as_of"], t["agenda"], "on agenda,", t["reopened"], "reopened,",
                      t["accounts"], "accounts,", t["mentions"], "mentions,", t["open_cents"], "USD cents")
                for s in report["signals"]:
                    print(" ",s["title"], s["change"],s["accounts"],"·",s.get("agenda_line",s["recommendation"]))
    lines = [ok for checks in agendas.values() for ok in checks]
    print("Distinct saved topic drafts passing checks",sum(topics.values()),"/",len(topics))
    print("Accepted agenda lines",sum(lines),"/",len(lines),"across",len(agendas),"distinct agendas")
    return topics, agendas


if __name__ == "__main__":
    run()
