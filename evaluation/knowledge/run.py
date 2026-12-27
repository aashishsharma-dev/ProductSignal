"""Compare retrieval, then grade source selection. Only read labels after all predictions."""
import argparse
from contextlib import closing
import json
from pathlib import Path

from productsignal import knowledge as kb, knowledge_ai as ai
from productsignal.fixtures import offline, read

HERE=Path(__file__).parent


def predict(live=False):
    scores={} if live else read(HERE/"scores.json")
    predictions={}
    with closing(offline()) as db:
        for case,day,question in read(HERE/"questions.json"):
            packet=kb.retrieve(db,day,question,saved={} if live else scores)
            rows=kb.passages(db,day)
            if live and packet["engine"]!="blocked":
                if packet["engine"]!="minilm":
                    raise RuntimeError("Install local MiniLM for a fresh comparison")
                sims,_=kb.semantic(db,question,rows,saved={})
                for r,value in zip(rows,sims,strict=True):
                    scores[kb.score_key(question,kb.content(r))]=value
            if not live and packet["engine"] not in ("blocked","replay"):
                raise ValueError("Missing recorded evaluation scores")
            lexical=sorted(rows,key=lambda r:(-kb.lexical(question,r),r["ref"]))
            reply=ai.compose(packet)
            predictions[case]=dict(lexical=lexical[0]["ref"],hybrid=[r["ref"] for r in packet["hits"]],
                                   selected=reply["source"],mode=reply["mode"])
    return predictions,scores


def run(live=False):
    predictions,scores=predict(live)
    if live:
        out=Path(".runtime/knowledge-eval.json")
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(scores,indent=2,sort_keys=True)+"\n")
    labels=read(HERE/"labels.json")
    assert labels.keys()==predictions.keys()
    for prefix in ("D","R"):
        cases=[key for key in labels if key.startswith(prefix)]
        answerable=[key for key in cases if labels[key]]
        unknown=[key for key in cases if not labels[key]]
        print(prefix,"answerable",len(answerable),
              "lexical top 1",sum(predictions[k]["lexical"]==labels[k] for k in answerable),
              "hybrid top 1",sum(predictions[k]["hybrid"][:1]==[labels[k]] for k in answerable),
              "hybrid top 3",sum(labels[k] in predictions[k]["hybrid"] for k in answerable))
        print("correct citations",sum(predictions[k]["selected"]==labels[k] for k in answerable),
              "abstentions on unknowns",sum(not predictions[k]["selected"] for k in unknown),"/",len(unknown))
        for k in cases:
            if predictions[k]["selected"]!=labels[k]:
                print("Mismatch",k,labels[k],predictions[k])
    return predictions


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true",help="Recompute embeddings on the local CPU")
    run(parser.parse_args().live)
