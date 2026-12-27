# Lesson 4 · Which requests belong together?

**Goal** — Trace a possible customer need from several accounts back to the exact records. Decide which matches to trust and which to review. Allow 15 minutes.

## 1. Follow the thread

Run `./scripts/api.sh` from the project directory if the server is stopped. Open [the comparison](http://127.0.0.1:8012/compare) and select January 15.

A request belongs to one customer conversation. A product signal can connect several conversations. These IDs serve different purposes.

| Account | Original thread | Evidence | Opportunity | Similarity to the reference |
|---|---|---|---|---:|
| Springfield Transit Authority | T-20 | R-201 | O-102 | 0.597 |
| Northlake University | T-30 | R-301 | O-103 | 0.690 |
| Harborline Foods | T-50 | R-501 | O-105 | 0.535 |

Each row is traceable to one source. The common need is a native Excel report. These rows do not prove that all buyers have the same motivation. Discovery should ask what the existing CSV export fails to preserve for each customer.

## 2. Compare meaning

Open [embeddings.py](../productsignal/embeddings.py). A tokenizer breaks text into small units the model understands. MiniLM produces one list of numbers per unit. We average the vectors for real tokens, excluding padding, and scale each sentence vector to length one. Each sentence now has 384 coordinates.

Imagine a two-dimensional example with unit vectors (0.8, 0.6) and (1, 0). Multiplying matching coordinates and adding gives 0.8. With normalized vectors this dot product equals cosine similarity. The model uses 384 coordinates in the same calculation. Similar words about an import and an export can point in similar directions. A score of 0.8 is not 80% confidence.

The reference sentence is “Download or receive a report as a native Microsoft Excel workbook (.xlsx), with separate worksheets.” This is matching against a known need. Discovering previously unknown topics through clustering is a separate problem.

## 3. Change a single parameter

At 0.42, both methods identify three accounts and $320,000 associated open pipeline. Click **Try 0.55**. The semantic list loses R-501 and $80,000 because its score is about 0.535. The rule result stays fixed. Select January 8. Why does changing between those two cutoffs make no difference that week?

Try **Paraphrase**, **Import** and **Negation** at 0.42. Decide for yourself whether the buyer is asking for the feature. Then compare the predictions. Practice cases have no associated money.

## 4. Inspect the implementation

```bash
curl -fsS 'http://127.0.0.1:8012/api/signals/excel-export/compare?as_of=2027-01-15&threshold=0.55' | python3 -m json.tool
```

[excel.py](../productsignal/excel.py) filters by viewer and date. [semantic.py](../productsignal/semantic.py) sends only the request text to the encoder and applies the threshold. Both approaches pass their own selected IDs through the same [SQL](../sql/exposure.sql). The experiment never creates a ticket, persists a recommendation or updates the original signal. Each comparison is computed on demand.

## 5. Check whether this is better

```bash
.venv/bin/python -m evaluation.semantic.run
.venv/bin/python -m pytest -q tests/test_semantic.py
```

The first command needs the local model. It verifies the frozen examples, chooses a cutoff from the development set and reruns the comparison. See [evaluation](evaluation.md) for numbers and limits.

**Exercise** — Inventory the additional candidates at the original cutoff. Among the 12 positive held-out examples the rules found six and the model found ten. Some rule hits were missed by the model. Why would a PM want to see disagreements before adding a buyer's pipeline to a briefing?

**Interview practice** — “I linked different customer conversations to one proposed feature using a local encoder. I compared it against a fixed rule on the same text, applying access controls before inference and calculating distinct deal exposure in SQL. The embedding approach found more paraphrases and generated more false alarms, so I exposed it for candidate review.”
