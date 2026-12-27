# Lesson 6 · Which requests still need a person?

**Business decision** — Can we reduce the manual queue without losing valid requests or inflating demand? The 12 cases are from an evaluation set. They are separate from the five visible January 15 customer requests, which already had clear decisions.

## Follow a decision in ten minutes

1. Start `./scripts/api.sh` from the repository if needed. Open [the lesson](http://127.0.0.1:8012/reasoning). Select **Original 24** and **Cautious**. The cards summarize the 12 deferred cases. The table below covers all 24.
2. Select **B14**. The customer already imports expenses and asks to export an audit report. Both directions appear, so Lesson 5 paused. MiniLM scored 0.576. Its similarity score tells us why the message was retrieved. The new model identifies which part is a current request.
3. Expand **What did the model receive?** The system instructions define six intents. Python serializes one source message as JSON. Qwen receives no evaluation key, grade, account metadata, dollar amount or previous reasoning. The model has no tools. Its answer has just two fields.

```json
{
  "intent": "export",
  "quote": "We already import expenses from Excel but we also need to export the audit report to Excel."
}
```

4. [reasoning.py](../productsignal/reasoning.py) supplies a JSON schema, a contract defining allowed fields and types. Pydantic checks the returned object. The code rejects extra or duplicate keys and checks whether the quote actually appears in the input. Qwen can propose export, inbound, other, support, feedback or uncertain. Python checks the evidence for that category before mapping it to include, exclude or review. An invalid object, timeout or inadequate evidence leaves a review open. The displayed reason is a policy explanation.
5. Select **B07** and switch to **Standard**. The model quotes the sentence correctly but misses that PDF is required. Now choose **Cautious**. [caution.py](../productsignal/caution.py) holds cases with a competing file format or a quote that omits part of the short message. Compare B23 to see the cost. The buyer explicitly says XLSX, not PDF. Mentioning both sends even this positive case to review.
6. Choose **Final test 24** and inspect **A02**. A workbook used to populate a vendor register is inbound. The model calls it export and the wording passes both checks. The result explains why the second pass remains experimental. A validated quote alone cannot prove the interpretation.
7. Under **Try a fictional request**, click **Analyze locally**. The prefilled message went from review to include in the recorded run. Replace it with “Please export the report as an Excel workbook.” The direct request should bypass Qwen. The live preview can take several seconds because the runtime starts on demand.

## What we built

[second_pass.py](../productsignal/second_pass.py) calls [hybrid.py](../productsignal/hybrid.py) first. Only an unresolved request can start [Qwen](../productsignal/qwen.py). A private Unix socket carries JSON between two local processes without a listening network port for the model. One process serves the batch, then exits. The API fails back to review if the model is busy. The evaluation compares both policies on identical completions.

`POST /api/signals/excel-export/reasoning` runs a read-only experiment on authorized snapshot records. The server selects the viewer. SQL counts included opportunities once. The live preview has no database access. [Saved evaluation](http://127.0.0.1:8012/api/evaluations/reasoning) displays synthetic cases and post-run grades only. Neither inference path reads those grades.

```bash
curl -fsS -X POST 'http://127.0.0.1:8012/api/signals/excel-export/reasoning?as_of=2027-01-15' | python3 -m json.tool
.venv/bin/python -m pytest -q tests/test_reasoning.py
```

Expect 32,000,000 open cents before and after and zero Qwen calls for the PM. [Evaluation notes](evaluation.md#lesson-6--structured-local-reasoning) explain the saved numbers. See [reproduction](../evaluation/reasoning/README.md).

**Enterprise practice** — Keep the model in observation mode. Capture reviewer outcomes by evidence version, audit a sample of bypassed items and measure handling time. An operator should approve policy promotion after independent validation. Record why a case was deferred. Source text is untrusted, and simple input checks cannot block every misleading instruction.

**Exercise** — Compare B14 with N12 under Challenge 24. They both combine an existing upload with a request for a download. Explain the different decisions. Draft a new example and label it before testing. Which is more costly to the product team, a missed buyer or an unnecessary review?

**Interview answer** — “I routed only uncertain requests to a local LLM, required a typed answer and checked the source quote in Python. I measured review volume separately from incorrect automation. My cautious policy halved the original queue, then made one error among seven decisions on a new test. I kept the weekly workflow unchanged.”
