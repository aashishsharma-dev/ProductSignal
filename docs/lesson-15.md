# Lesson 15 · How much review can we safely automate?

A product manager sees four signals on a weekly dashboard. An engineering lead wants evidence that the system counted the right requests. This dashboard helps both people inspect a decision before expanding automation.

## 1. Start with one decision

Open [AI evaluation](http://127.0.0.1:8012/evaluation) or choose **AI evaluation** in the [downloadable synthetic demo](dashboard/index.html). Select **Review decisions**, **Final test** and **Cautious Qwen**.

The trial asks whether a buyer actively wants the product to deliver an Excel report. “Import my Excel data” and “Is Excel included in my plan?” mention the same format but express different needs. The 24 messages are a separate benchmark. They are unrelated to the number of mentions in a weekly dashboard.

## 2. Read the bars

The first pass combines a keyword rule and MiniLM semantic similarity at 0.42, then checks intent. It decided 10 cases and deferred 14. Only those 14 went to the local Qwen model. Both second-pass policies used the same recorded structured responses.

| Policy on those 14 | Correct new decisions | Wrong new decisions | Still for review |
|---|---:|---:|---:|
| Before Qwen | 0 | 0 | 14 |
| Standard | 7 | 2 | 5 |
| Cautious | 6 | 1 | 7 |

The cautious approach reduced the queue by (14 − 7) / 14 = 50%. Nobody timed the PMs here. A smaller queue could contain the hardest cases.

## 3. Inspect mistakes and deferrals

- **A02** asks to populate a vendor register from a workbook. The similarity score of 0.430 was just above the cutoff. Both model policies counted it as an export. A correct quotation can still support a mistaken interpretation.
- **A01** is a genuine request that the first pass excluded. The second pass only sees deferred cases, so it never had a chance to repair this error.
- **A15** is a genuine request still waiting for review. It lowers automatic recall and stays outside decided accuracy.

Select **Compare 2 cases where policies differ**. Cautious Qwen holds cases with competing formats or incomplete quotes. In **A06**, returning a CSV-only request to the queue avoids one false hit. In **A20**, the extra review delays a correct rejection of a tutorial request. Decide whether this is a good exchange for your team.

## 4. Check the denominators

| Question | Final test under the cautious policy |
|---|---|
| How many of the included messages were genuine? | Precision = 10 / 11 = 90.9% |
| How many of the 12 genuine requests did we include? | Recall = 10 / 12 = 83.3% |
| How do precision and recall balance? | F1 = 2 × 10 / (2 × 10 + 1 + 2) = 87.0% |
| How often were automatic decisions right? | Decided accuracy = 15 / 17 = 88.2% |
| How often was the second pass right when it decided? | 6 / 7 = 85.7% |

MiniLM alone found all 12 genuine requests and also produced 11 false hits. The first pass achieved perfect precision on just five automatic inclusions. Either number alone could make a weak approach sound strong. Use the same messages across methods and always check the review count.

## 5. Locate the other failures

**Retrieval.** The reserved set contains six answerable questions and four with no approved answer. Lexical search ranked five correct passages first. Hybrid search ranked all six first. The final policy cited five correctly and withheld all four unsupported answers. For R08, the query says “every week.” The correct PDF guide ranked first, but the scope rules missed that wording. This tests passage selection, not the factual accuracy of generated prose.

**Classification.** Compare labels on 14 fixed excerpts from eight challenge messages. Rules and the model before output checks each got 11 right. After checks the model path got 12. H4/S1 shows where the rule won. The buyer cannot purchase without offline approvals. The model called it a problem and missed the buying condition. All methods share a safety check that diverted one message to review.

**Clustering.** A pair is two source records that should describe the same need. Move the threshold from 0.36 to 0.50. False links fall from three to zero, while two real links disappear. The test contains 21 requests and 18 related pairs. The original five requests helped choose the threshold. This is development evidence.

**Runtime.** On the final test, the local model took a median 1.49 seconds per attempted call and a 95th percentile of 2.67 seconds. With 14 calls, the nearest-rank 95th percentile is the slowest call. API fees were zero. Startup, human time and hardware costs are separate. The vector search figures cover a different warm ranking experiment on only five requests.

## 6. How the engineering works

```mermaid
flowchart LR
    A[Fixed synthetic inputs] --> C[Replay recorded predictions]
    B[Saved model outputs] --> C
    C --> D[Apply decision policies]
    D --> E[Python grader]
    L[Separate expected labels] --> E
    E --> F[Versioned graded report]
    F --> G[PM permission check and API]
    F --> H[Offline portfolio demo]
```

- The grader in `evaluation/scorecard/build.py` verifies existing frozen inputs, replays recorded responses, checks case IDs, then grades outputs. It cross-checks all three policy comparisons against the original grader.
- The graded JSON includes text and expected labels for inspection after prediction. It has a content fingerprint for reproducibility. The model never receives the answer key. The application reads the derived report without opening evaluator labels or starting Qwen.
- `productsignal/scorecard.py` checks the fingerprint and PM account scope. If grants change, the server withholds this fixed comparison. A partially filtered score would describe a different experiment.
- `productsignal/evaluation.js` displays the results and case traces. **Export results** downloads all graded splits as JSON. The standalone demonstration contains only fictional material and does not connect to the live server.

In an enterprise deployment, run the grader in an isolated build job. Version the dataset, model and policy. Require independent labels, fresh test cases and explicit error limits before promoting a change. Add monitored production sampling with protected reviewer access. The current project simulates identity and does not automate releases.

## 7. Verify it

From the project folder, run the following. The first command compares a fresh regrade against the saved report. It does not rerun inference or overwrite anything.

```bash
.venv/bin/python -m evaluation.scorecard.build
.venv/bin/python -m pytest -q tests/test_scorecard.py
.venv/bin/python -m evaluation.dashboard.demo --evaluation --out .runtime/evaluation.html
open .runtime/evaluation.html
```

A deliberate refresh uses `--write` on the grader and then `.venv/bin/python -m evaluation.dashboard.demo`. Preserve the old report and freeze a new test set before changing any model or policy. The current cases have already been inspected.

## Interview answer

“I compared two policies on exactly the same recorded model responses. The cautious policy halved the review queue in a small synthetic test. I traced one new false positive to import versus export intent, and separated it from a miss that never reached the model. I would measure reviewer time and test with independent labels before expanding automation.”

## Exercise

Choose **Challenge**, then switch between **Standard Qwen** and **Cautious Qwen**. Which policy would you prefer if missing a real product request costs more than reviewing an extra case? Open N12 to explain what both policies missed. Write down the numerator and denominator behind your recommendation.
