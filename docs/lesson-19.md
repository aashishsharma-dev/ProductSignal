# Lesson 19 · How much should a PM trust a discovered signal?

**The decision** — Use discovery to find leads for the weekly review. Check the quotes before opening a product investigation. A clean-looking group can still miss many accounts.

[Open Signal quality](http://127.0.0.1:8012/evaluation/quality) · [Offline demo](dashboard/index.html#quality)

## Try it in three minutes

1. In **AI evaluation → Signal quality**, start with **New wording** and **MiniLM**. Choose **Compare this pair**. V027 asks for Excel output. V062 wants an XLSX file as input. Both the keyword dictionary and standard MiniLM connected them. The direction rule did not recognize “as the input” here. The strict run separated them by leaving them outside the qualifying groups.
2. Open **Customer needs → Approval webhooks**. MiniLM grouped all eight requests, recovering 28 of 28 cross-account pairs. Select **Keyword rules**. The dictionary lacked this topic. It linked none of the eight. The simpler method still had the highest overall pair F1.
3. Choose **Pair explorer**. Compare incorrect links, splits and pairs where at least one record was omitted. The last category accounts for 146 of standard MiniLM’s 196 missed links. This points to the importance of extraction and group eligibility alongside embedding quality.
4. Choose **March 26 audit** and **MiniLM**. Look at **Candidate groups**. All 12 have zero wrong links under these reference definitions. Now choose **Customer needs**. Two groups refer to cross-organization search. No pricing group appeared despite 85 relevant records from 46 accounts.
5. Open **Occasional user pricing** and search for `fixed budget`. A rule treated “fixed” as resolution and suppressed 23 examples. The other 62 did not make a qualifying group. This is a documented failure. The scored rules are frozen.
6. Select **PM impact** to inspect likely misroutes and the opportunity calculation. The March reference links to 118 open deals, while the default groups cover 107. Closed and unlinked opportunities contribute nothing to this comparison. These figures describe CRM coverage.

## Why two tests?

| Dataset | Purpose | Important limit |
|---|---|---|
| 1,082 March records | Audit the actual expanded PM snapshot, including every exclusion | The development corpus informed the dictionary and thresholds. Labels reflect authored scenario meanings and case status. Repeated templates make it easier. |
| 120 new messages | Compare unfamiliar wording, near misses, refusals and a new topic | Synthetic messages and labels were written by the same author. These are now regression cases. There was no independent human annotation. |

The second set has 20 records per channel, 96 simulated account IDs, 12 needs with eight examples each and 24 controls. It is a separate set of short messages with no CRM links. The cases share the authorized ID pool. This is a wording test, not a new-customer test.

## How the score works

1. **Freeze the comparison.** The March snapshot, keyword rules, discovery implementation, rubric and case files have recorded hashes. Keep the expected topics in separate files.
2. **Make predictions.** Each method sees the same records, uses the same excerpt checks and requires three accounts and two wordings. A topic dictionary competes against the original MiniLM groups and the stricter 0.45 version. The grouping model never receives the answer key.
3. **Connect pairs.** For every pair of records from different accounts, decide whether their reference labels indicate the same active need. Compare that with their actual group. Two excluded records never constitute a match. Each record has one primary label. Repeated evidence still gives frequent needs more weight.
4. **Grade the connections.** On new messages MiniLM proposed 179 links. Of those, 139 were correct. Precision is 139 / 179 = 77.7%. Of 335 expected links, it found 139. Recall is 41.5%. F1 uses both, calculated as 2 × correct / (proposed + expected) = 54.1%. Ordinary accuracy would be dominated by unrelated pairs.
5. **Credit customers fairly.** A topic can split across groups. Match groups and reference topics one-to-one to maximize correctly supported account and topic combinations, breaking ties by matching records. A candidate earns an account only through a correct record. MiniLM got 52 of 95 reference assignments, with 15 extra assignments. Account F1 is 64.2%.
6. **Test business risk.** Inspect which records would receive the wrong initial treatment if every grouped mention went straight to feature discovery. Pricing, documentation, permissions, training, incidents and inactive messages need other checks. This is a hypothetical routing test. A real product-gap error rate requires verified product availability and actual gap decisions.

| New wording | Pair precision | Pair recall | Pair F1 | Account F1 | Warm median |
|---|---:|---:|---:|---:|---:|
| Keyword rules | 77.7% | 45.7% | 57.5% | 73.3% | 12.1 ms |
| MiniLM | 77.7% | 41.5% | 54.1% | 64.2% | 437.6 ms |
| MiniLM strict | 86.3% | 18.8% | 30.9% | 47.7% | 378.9 ms |

Median of five warm runs on one local CPU after a warm-up for each condition. Includes selection, grouping, and encoding for MiniLM. Excludes loading, grading, network and rendering. Differences in individual timing runs vary with machine load. No hosted inference.

## Verify and explain

```bash
.venv/bin/python -m evaluation.quality.build
.venv/bin/python -m evaluation.quality.build --live
.venv/bin/python -m evaluation.quality.build --time
.venv/bin/python -m pytest -q tests/test_quality.py
```

The first command recomputes metrics from recorded similarities. The second compares fresh local model groups with the saved predictions. The third remeasures timing without overwriting archived samples. The dashboard serves a checked, pregraded report. **Export results** saves that report as JSON.

**Interview answer** — “I tested the risk of combining different requests and the risk of missing related buyers. Keywords did better overall on my synthetic challenge. Embeddings found an unfamiliar webhook theme. I kept the source quotes visible because the model also merged an import and an export.”

**Exercise** — Select the strict method. It makes 30 fewer false links but misses 76 additional true links compared with standard MiniLM. Which trade-off would you choose for an exploratory PM meeting? How would the decision change before sending a seller a product commitment?

[Reference rubric](../evaluation/quality/rubric.json) · [Prediction](../evaluation/quality/predict.py) · [Grading](../evaluation/quality/grade.py) · [Checks](../tests/test_quality.py)
