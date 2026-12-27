# Lesson 5 · Is this an active request?

A seller forwards an email that mentions Excel. The product manager wants to know if a buyer needs an outbound workbook. A highly similar inbound request could inflate the case for building an export. Spend ten minutes tracing the distinction.

## 1. Walk through the app

Start `./scripts/api.sh` from the project directory if stopped. Open [Hybrid retrieval](http://127.0.0.1:8012/hybrid). The practice box and dated customer records are separate. The examples work with saved synthetic scores if the model is absent. Only the live model accepts new fictional text.

| Try | What happens | Why |
|---|---|---|
| Import | 0.538, exclude | “Import” sends a file into the product. |
| Paraphrase | 0.604, include | The original rule misses “saved directly”. The embedding recovers the text. “Wants”, “saved” and “xlsx” provide request, direction and format. |
| Withdrawn | 0.594, exclude | “No longer” changes the meaning of the request. |
| Mixed formats | 0.734, review | PDF is also acceptable. Ask whether native Excel is essential. |
| Unrelated | 0.109, skip | Neither search selects the alert. |

The highest score here goes to a request we hold for review. Raising a similarity threshold cannot separate these five by intent.

## 2. Follow one source through the code

1. [excel.py](../productsignal/excel.py) selects visible requests for a date. [semantic.py](../productsignal/semantic.py) evaluates the existing rule and MiniLM on the same text. No opportunity amounts or account IDs go to the encoder.
2. [intent.py](../productsignal/intent.py) checks `rule or semantic`. This is a union, meaning a row selected by either method appears once. A miss from both stops here. Each candidate gets a reason, words that triggered the check and one disposition. The validator uses explicit English phrase patterns. It can miss paraphrases or misread negation.
3. [hybrid.py](../productsignal/hybrid.py) sends two lists of record IDs through [exposure.sql](../sql/exposure.sql). One contains all candidates. The other contains only included requests. SQL rechecks grants and counts distinct opportunities before summing open USD cents. An ambiguous record never adds a new deal to the validated total. Another valid record for the same deal can still count it.
4. [api.py](../productsignal/api.py) returns the [report](http://127.0.0.1:8012/api/signals/excel-export/hybrid). Open Harborline Foods on January 15. R-501 belongs to thread T-50, buyer A-105 and deal O-105. Both searches find it. Its $80,000 appears once. The January 8 total is $240,000 and January 15 is $320,000. These amounts measure association only.

## 3. Prove the difference

Use this experiment in Terminal from the project directory.

```bash
curl -fsS 'http://127.0.0.1:8012/api/signals/excel-export/hybrid?threshold=0.55' | python3 -c '
import json, sys
data = json.load(sys.stdin)
for method, totals in data["metrics"].items():
    print(method, totals["accounts"], totals["open_cents"] // 100)
for r in data["requests"]:
    if r["rule"] != r["semantic"]:
        print(r["record_id"], r["score"], r["decision"], r["cues"])
'
```

The embedding drops R-501 at 0.55. The rule still retrieves it. The union and validated sets retain the full $320,000. The benchmark always uses 0.42.

**Exercise** — Type “Could we receive the weekly report as an Excel workbook?” Select **Check intent**. Change “receive” to “import” and predict which stage changes. Next, try an indirect refusal. Record one case where the policy fails and the exact evidence a reviewer would need.

**Enterprise design** — Keep uncertain items pending, attach the source version and reason, recheck permissions before review and record any override. This experiment displays the review state only. It leaves the active recommendation untouched. Measure review workload alongside precision and recall before rollout.

**Interview practice** — “I combined two ways to find requests, then checked whether each customer actually wanted the feature. On 24 new examples the check reduced ten false positives to zero, but it deferred twelve cases and missed four real requests at that stage. Three more never reached validation. That split tells me where to improve retrieval and where to improve interpretation.”

Run `.venv/bin/python -m pytest -q tests/test_hybrid.py` and see [evaluation](evaluation.md#hybrid-retrieval-and-intent) for the failure analysis.
