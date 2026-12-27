"""Produce a standalone example from a fresh synthetic queue, never from the user's history."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from productsignal import knowledge as kb, knowledge_ai as ai, review_queue as review
from productsignal.fixtures import ROOT


def build():
    archive={}
    with TemporaryDirectory() as temp, review.local_queue(Path(temp)/"demo.db",False) as pair:
        for day in kb.WEEKS:
            archive[day]={}
            for topic,question in kb.QUESTIONS.items():
                packet=kb.retrieve(pair[0],day,question)
                if packet["engine"]!="replay":
                    raise ValueError("Incomplete saved retrieval scores")
                result=ai.compose(packet)
                result.update(context=kb.signal_context(*pair,"pm-1",day,topic),topic=topic,installed=False)
                archive[day][topic]=result
    js=json.dumps(archive,ensure_ascii=True,separators=(",",":")).replace("<",r"\u003c")
    page=(ROOT/"productsignal/knowledge.html").read_text()
    assert page.count("const saved = null;")==1
    return page.replace("const saved = null;","const saved = "+js+";")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/".runtime/productsignal-demo.html")
    out=parser.parse_args().out
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(build(),encoding="utf-8")
    print(out)
