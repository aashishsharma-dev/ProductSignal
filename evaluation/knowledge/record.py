"""Record only public synthetic questions and eligible text. No grading data or PM history."""
from contextlib import closing
import json
from pathlib import Path

from productsignal import knowledge as kb, knowledge_ai as ai
from productsignal.fixtures import offline
from productsignal.second_pass import on_demand


def record():
    scores,drafts = {},{}
    with closing(offline()) as db, on_demand() as generate:
        for day in kb.WEEKS:
            rows = kb.passages(db,day)
            for topic,question in kb.QUESTIONS.items():
                sims,engine = kb.semantic(db,question,rows,saved={})
                if engine != "minilm":
                    raise RuntimeError("Install MiniLM before recording")
                for r,score in zip(rows,sims,strict=True):
                    scores[kb.score_key(question,kb.content(r))] = score
                data = kb.retrieve(db,day,question,saved=scores)
                if not data["source"]:
                    continue
                args = ai.prompt(data)
                key = ai.key(args)
                if key not in drafts:
                    raw,tokens = generate(*args)
                    drafts[key] = raw.strip()
                    print(day,topic,tokens,raw,ai.compose(data,saved=drafts)["mode"],flush=True)
    return dict(scores=scores,drafts=drafts)


if __name__=="__main__":
    out = Path(".runtime/knowledge-candidate.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(record(),indent=2,sort_keys=True)+"\n")
