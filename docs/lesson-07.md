# Lesson 7 · Embed once, search again

**One-minute version** — Open [stored search](http://127.0.0.1:8012/vectors), select **Excel export** and **Jan 15**, then **Run both searches**. Python encodes five requests. PostgreSQL encodes zero at search time. Both find the same three customers. Switch to **Security document**. A different request comes first because the question changed, even though the stored customer vectors stayed the same.

## 1. Separate the work

Imagine a seller enters a new note on an opportunity. You could ask an analyst to reread every note each time you change your question. Instead, MiniLM turns the wording into a list of 384 numbers once. The original words remain available for inspection. Each search compares the numbers for a question with the numbers for the requests. Qwen can later interpret ambiguous candidates.

| Responsibility | Earlier path | Stored path |
|---|---|---|
| Build customer vectors | Each comparison | During refresh, only when missing |
| Remember the representation | In process for the request | PostgreSQL across restarts |
| Rank the requests | Python dot product on normalized vectors | Exact cosine search with pgvector |
| Compute open exposure | SQL distinct opportunities | Same SQL |
| Decide whether a customer needs the feature | Rules and optional Qwen | Same logic |

## 2. Replay the two Fridays

On January 8 the PM sees three requests, so we save three embeddings. Two are about Excel and one is about a greeting. January 15 has five requests. Three are unchanged, including R-220 with a timestamp refresh. Only two new texts need encoding. We finish with **five customer vectors and three topic vectors**. Repeating the refresh adds zero. [Recorded run](../evaluation/vectors/first-run.json)

The [migration](../migrations/versions/0002_vectors.py) adds a PostgreSQL type called `vector(384)`. A new row is identified by account, model version and the fingerprint of the exact text. Two dates can point to the same representation. Two independent records are still separate mentions. Changing the account, the text or the model requires a different entry.

## 3. Read the SQL

The [complete query](../sql/vector_search.sql) scopes records to one permitted viewer and one Friday before matching stored representations. This is the most important expression.

```sql
1 - (v.embedding <=> q.embedding) AS similarity
```

Read it inside out. A request is `v`. The chosen question is `q`. The [pgvector cosine distance operator](https://github.com/pgvector/pgvector#distances) measures how far apart they point. Harborline's distance from the Excel topic is about 0.465060. Subtract that from one to get 0.534940. Descending order puts the closest requests first. The app compares the score rounded to six decimals with the cutoff. It retains every row for inspection and the hybrid rule.

## 4. Test what changed

- **Excel export** at 0.42 matches three customers and $320,000 associated open pipeline. At 0.55 Harborline drops out of this semantic view. Its source still exists. Hybrid retrieval can recover it through the phrase rule.
- **Security document** at 0.42 finds R-101 and its $500,000 opportunity. A request for an existing document may need seller enablement. Similarity cannot prove a product gap.
- **Custom greeting** finds R-220 without an opportunity. The request counts even when the associated amount is zero.

The [API](http://127.0.0.1:8012/api/vectors/search?topic=excel&compare=true) exposes IDs, evidence, both scores, timings and totals. The default stored search runs without inference. Choosing to compare explicitly runs the original model too. A new arbitrary topic would require encoding a new question. This lesson uses three prepared questions.

## 5. Verify it independently

With the API running, execute this in Terminal. The command prints the two methods and their measurements.

```bash
curl -fsS 'http://127.0.0.1:8012/api/vectors/search?topic=excel&compare=true' | python3 -c '
import json, sys
d = json.load(sys.stdin)
for method in ("python", "pgvector"):
    x = d[method]
    print(method, x["ids"], x["encoded"], x["elapsed_ms"])
'
```

[Tests](../tests/test_vectors.py) cover refresh retries, a changed message, model separation, revoked access, duplicate amounts, rollback and agreement across two dates and three topics. Run `./scripts/test-postgres.sh tests/test_vectors.py`. See [evaluation](evaluation.md#lesson-7--stored-search) for timing scope.

**Exercise** — On Security document, select Jan 8. Before switching to Jan 15, predict whether the first week should find a match. Open the relevant row on Jan 15 and identify the new record. Explain why a new opportunity amount alone would change the total without requiring a new embedding.

**Interview practice** — “I persisted 384-dimensional request embeddings in PostgreSQL with pgvector. I reused them by account, exact text and model version. I scoped search before scoring and compared results against the existing Python implementation. I kept exact search for a small dataset and measured ranking separately from ingestion and intent validation.”
