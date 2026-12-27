# Lesson 10 · One call, several signals

**The PM decision** — A buyer likes the assistant, reports a search problem, asks about data retention and mentions a renewal. Which parts should we compare with other accounts? Which should go to the account team?

## Three minutes in the app

1. Open [Signal extraction](http://127.0.0.1:8012/extraction) and choose **Most excerpts** on Tuesday, January 26. CALL-26 is a fictional Northlake University conversation. The seller asks about an analytics dashboard. Only the customer turns appear in the analysis. This avoids counting a seller's suggestion as customer demand.
2. Click **S2** and then **S3**. The highlighted text changes. Under **View structured evidence**, check the source ID, version time and character positions. These point into the normalized customer text. S2 reports a search difficulty. S3 asks about retention and could warrant a documentation response. Investigate them separately.
3. Compare **Whole records** with **Extracted excerpts** at the bottom. Follow the CALL-26 links. One record now contributes to the search group and the retention group. The March renewal provides commercial context. It does not establish a deadline for a product change.
4. Choose **Refusal**. In MSG-26, Qwen labeled the Excel refusal a request. The explicit negative wording overrides that label. The retention question still counts. Select **Purchase condition** to see a different failure. The rules detected procurement language in OPP-850. Qwen returned a generic request. Ask the seller to verify the condition.
5. Try **Run Qwen locally**. The app runs the selected record on this machine and compares the raw labels with the saved run. This is a temporary preview. Groups and evaluation results stay on the saved version for reproducibility.

## Under the hood

| Step | What happens | Why |
|---|---|---|
| Select evidence | PostgreSQL or the SQLite fixture applies account grants and the chosen UTC cutoff. | Older reviews should use the appropriate revision. |
| Split | Python assigns IDs and character positions to sentences and some clauses. | A customer can express several intentions in a single call. |
| Classify | A local Qwen model receives numbered excerpts from one record. A JSON schema lists the required keys and permitted labels. | The model interprets meaning within a fixed set of choices. |
| Verify | Code checks keys, rejects malformed output, applies refusal and uncertainty checks and copies quotes from the source. | The model cannot fabricate a quote. Its interpretation can still be wrong. |
| Compare | MiniLM compares eligible text using cosine similarity. Complete-link groups use the same 0.36 floor as Lesson 8. | A long conversation can match different themes. |
| Review | Count distinct accounts and flag mixed Excel directions. | A repeated topic merits investigation. It does not establish a missing feature. |

For CALL-26 the saved model output is just four labels.

```json
{"S1":"praise","S2":"problem","S3":"question","S4":"milestone"}
```

The program builds each evidence record from the actual excerpt. It keeps every label for inspection. Only requests, reported problems, purchase conditions and information questions enter similarity grouping. A question about retention warrants checking approved documentation before proposing a feature. Account IDs, financial values and expected answers stay outside the model prompt.

## Did extraction help?

We defined 19 related record pairs across 11 synthetic Tuesday records before scoring them. A pair is two different records with at least one common annotated need. The same customer can have multiple records. Count each pair once and count customer accounts separately.

| Inputs to the same clustering algorithm | Correct pairs | Incorrect pairs | Missed pairs |
|---|---:|---:|---:|
| Full records | 6 | 4 | 13 |
| Rule-selected excerpts | 10 | 2 | 9 |
| Qwen-selected excerpts with checks | 14 | 2 | 5 |

The first improvement comes from splitting and filtering. The second reflects which excerpts survived classification and how that changed the groups. Qwen with checks and rules each classified 21 of 22 excerpts correctly. Their errors differed. Grouping can change when just one excerpt enters or leaves a cluster. Exact quote checks verify copying only. See [the detailed results](../evaluation/extraction/first-run.json).

**Two errors to inspect** — IDEA-26 requests an import. CASE-26 and QBR-26 request exports. MiniLM grouped all three because the topics are similar. An audit warning keeps the mixed directions visible. Never tell engineering three customers requested exports based on that group.

## Verify independently

From the project directory, use the following commands. The evaluator replays saved predictions without starting either model.

```bash
.venv/bin/python -m evaluation.extraction.run
.venv/bin/python -m pytest -q tests/test_extraction.py
./scripts/test-postgres.sh tests/test_extraction.py
```

If the API is stopped, start it with `./scripts/api.sh` or use `./scripts/api.sh --fixture` for SQLite. Open the [read API](http://127.0.0.1:8012/api/extraction?as_of=2027-01-26). With local Qwen installed, run one record in a second terminal.

```bash
curl -fsS http://127.0.0.1:8012/api/extraction/live \
  -H 'Content-Type: application/json' \
  -d '{"source":"sales_call","native_id":"CALL-26","as_of":"2027-01-26"}' \
  | .venv/bin/python -m json.tool
```

**Exercise** — In QBR-26, identify which excerpt belongs with the Excel request and which belongs with search. Compare the two group views. If the buyer asked for both in one sentence with no punctuation, where would this implementation struggle?

**Interview answer** — “I tested whether breaking customer conversations into source-linked excerpts improved discovery. Python preserved the source and offsets, Qwen classified intent and MiniLM grouped related wording. I benchmarked against both whole records and deterministic rules, and exposed model errors and mixed-direction groups to the reviewer.”

**Current limits** — The local demo handles short English records up to eight excerpts and 1,200 UTF-8 bytes for model inference. It assigns one label per excerpt. Fixed punctuation rules can miss combined needs, split abbreviations or remove context. Suspicious strings trigger a conservative input check, which cannot catch every instruction. Malformed output, missing replays and unavailable inference route to review. Continue to [Lesson 11](lesson-11.md) to save human decisions. Long transcripts and automated recommendation generation remain open.
