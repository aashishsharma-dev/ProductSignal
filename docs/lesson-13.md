# Lesson 13 · Can a seller safely say yes?

Four fictional Meridian customers are asking how long the assistant keeps search logs. A product manager needs to decide whether to escalate a feature request, equip a seller with an existing answer or ask a specialist for clarification.

**Two kinds of evidence matter.** The customer quote establishes what someone asked. The approved product document establishes what Meridian can say. Keep the two separate even when they sound similar.

## Three minutes in the application

1. Open the [February 9 briefing](http://127.0.0.1:8012/briefing?as_of=2027-02-09). Under search log retention, choose **Check product guidance**. Or open [Product knowledge](http://127.0.0.1:8012/knowledge). The account link takes you back to the review queue.
2. Choose **Log retention** and **26 Jan**. Read the highlighted sentence from KB-21 v1, section 1. Meridian's fictional policy says 30 days. Version 2 was published on January 25 but only takes effect February 1.
3. Choose **9 Feb**. The answer changes to 60 days and the reference becomes KB-21 v2, section 1. Nobody retrained the model. The eligible source changed.
4. Open **Inspect retrieval**. Compare the three ranked passages. A document about administrator audit logs is related, but it cannot establish the assistant search retention period. Click a row to inspect the text without changing the cited answer.
5. Try **Cross-tenant search**. KB-22 describes one Microsoft 365 tenant. A seller cannot infer whether multiple tenants work. The page labels the passage as context and withholds the answer. A product specialist needs to verify the scope.
6. Compare **Excel export** with **Scheduled reports**. KB-12 explicitly rules out native Excel in the documented release. KB-24 explains weekly PDF delivery. The first warrants product discovery if the limitation matters. The second is a candidate for seller enablement.

The live app accepts a custom question. Use fictional information only. **Find answer** searches the library. **Run local Qwen** is available for supported questions when the model is installed. The [standalone example](demo/index.html) supports the five preset questions across all three dates with recorded results.

## How retrieval-augmented generation works

Think of an open-book product exam. The application first finds a small set of relevant passages. It then gives the model the question and those passages to work from. The model has to point to the sentence behind its answer.

| Stage | What ProductSignal does | Why |
|---|---|---|
| Prepare | Divide authored documents into small sections, also called chunks. Keep the title, product, field, document version and effective dates. | Access rules and retention periods can live in the same policy. A precise reference helps a seller verify the answer. |
| Authorize | Require approved, published, customer-facing guidance that is effective on the date. Apply account grants separately to the feedback shown in the UI. | An upcoming release, private note or draft must not become a customer commitment. |
| Retrieve | MiniLM produces a 384-number representation for each passage and the question. pgvector compares their directions using cosine similarity. Python also measures shared words. | Semantic search can recognize paraphrases. Exact terms help with product names and file types. |
| Check scope | Keep the top three passages. Require a single active source matching the requested subject and field, with sufficient relevance. | Related documents can address different products or different questions. |
| Augment | Pass the question and up to three approved sections to Qwen as a small reference set. Leave reviewer notes and account context out. | The answer can use current information beyond the model's training data. |
| Generate | Qwen returns a source key, a complete quoted sentence and an optional seller follow-up. | A short structured response makes verification practical. |
| Validate | Check the source key, exact statement and optional question. Recheck the request after generation. | A wrong number or mismatched source cannot replace a verified answer. |

## One concrete calculation

For the multi-tenant question, the closest single-tenant passage scores about 0.641 for meaning and 0.500 for shared words. The combined score is approximately **0.599** from `0.70 × 0.641 + 0.30 × 0.500`. These weights are a pilot choice. The result is a ranking score, never a probability of support. The document covers one tenant and the question asks about several. This scope check stops generation.

## Trace the code

- `data/knowledge/library.json` contains fictional, dated sections. The original approved documents KB-11 and KB-12 are read from the unchanged catalog-backed database.
- `productsignal/knowledge.py` filters, embeds and ranks passages. Read `eligible()`, `scope()` and `retrieve()` in that order. The small English scope rules are intentionally conservative.
- `productsignal/knowledge_ai.py` builds the prompt and checks Qwen's response. If generation fails, a verified statement can still be shown as a **Direct excerpt**. If the library lacks sufficient evidence, the application withholds the answer.
- `productsignal/api.py` serves the [example API](http://127.0.0.1:8012/api/knowledge?topic=retention&as_of=2027-02-09). A custom question uses POST, keeping its text out of the URL.
- `productsignal/knowledge.html` displays claims, sources, a link to customer evidence and the ranking scores.

**Where the simpler approach wins** — For a single precise policy statement the direct excerpt already answers the question. The additional model step can help frame a buyer follow-up, but it takes time and may repeat the question. Record those misses separately from retrieval quality.

## Verify it yourself

```bash
.venv/bin/python -m evaluation.knowledge.run
.venv/bin/python -m pytest -q tests/test_knowledge.py
./scripts/test-postgres.sh tests/test_knowledge.py
```

The first command uses saved MiniLM scores. Add `--live` to recompute embeddings with the installed local encoder. PostgreSQL tests create a disposable database. If the web app is stopped, run `./scripts/api.sh` in its own Terminal window. For a new checkout follow the README.

**Exercise** — Predict the passage for *Who can view assistant search logs?* Try it in the live page. Then ask *How long are administrator audit logs kept?* Check the document ID, section and applicable product before accepting either answer. What could go wrong if a seller selected whichever sentence contained a number?

**Interview answer** — “I treated customer demand and product truth as separate sources. I combined word overlap with vector search over eligible product documentation. The model returned a cited extract. I tested whether the search found the right passage and whether the answer policy allowed the correct response. One paraphrase exposed a case where retrieval succeeded but the rule declined to answer.”

**Limits** — Synthetic English data, one simulated PM, three weekly cutoffs and curated subject tags. A correct quote can still be unhelpful for a complex question. There is no production identity provider, contract-specific entitlement check, automatic document connector or outbound communication.
