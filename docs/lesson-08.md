# Lesson 8 · Discover recurring customer needs

**Business question** — What would I miss if I only searched for features already on my radar?

Open [Signal discovery](http://127.0.0.1:8012/discovery). Choose **Original week** at **0.36**. Five visible requests yield one recurring theme, Excel export. Choose **Expanded demo**. The extra fictional examples let you test many themes on the same date. Changing the dataset simulates a different inbox. It cannot establish a weekly trend.

## Follow a request through the system

1. **Scope the data.** The server selects the viewer. The SQL view joins records to account grants before scoring. The PM sees 5 weekly requests plus 16 practice records. Another user's records cannot influence a group, its representative quote or its amounts.
2. **Reuse the embeddings.** MiniLM represents each request with 384 numbers. Lesson 7 compared a stored query vector with each request. Lesson 8 compares each request with every other request once. The 21 possible starting points each have 20 neighbors. Divide by two to avoid counting both directions. That makes 210 distinct pairs.
3. **Measure relatedness.** PostgreSQL computes cosine similarity using `1 - (a.embedding <=> b.embedding)`. The operator gives distance. Subtracting from one makes higher scores mean more similar wording. D01 mentions “no cell signal” and D05 mentions “areas without coverage.” They score 0.744. This number is a geometric comparison, never a probability.
4. **Build groups.** Start with one group per record. For any two groups, find the weakest pair across them. Merge the groups with the best weakest score. Repeat until that score falls below 0.36. This is called *complete-link hierarchical clustering*. A vague request that resembles two unrelated issues cannot connect them unless every cross-pair passes. Ties use record IDs. The number of groups emerges from the data.
5. **Read the evidence.** Open the offline work-order quote, then **Inspect 6 pairs**. D01 and D05 pair up. So do D09 and D13. The weakest cross-pair, D05 and D13, still scores 0.653. The quote comes from D01, the member with the highest average similarity to its peers. This representative is called a *medoid*. A single quote may omit details from other requests.
6. **Check independent demand.** Require three distinct account IDs. SQL deduplicates opportunities by dated identity. The two $120,000 deals below are different opportunities. A sum of distinct dollar amounts would wrongly drop one.

| Source | Account | Deal | Contribution to open pipeline |
|---|---|---|---:|
| D01 | Northlake University | O-103 | $120,000 |
| D05 | Springfield Transit Authority | O-102 | $120,000 |
| D09 | Harborline Foods | O-105 | $80,000 |
| D13 | Harborline Foods | O-105 | Already counted |
| **4 mentions** | **3 accounts** | **3 deals** | **$320,000** |

The three dark-mode requests come from one buyer, even with $500,000 associated. They remain visible below the account minimum. A PM can still investigate a serious single-customer issue separately.

## What changed for a product manager?

| Method | Question answered | Limitation |
|---|---|---|
| Saved pgvector search | Who mentioned something like this known topic? | Someone must first specify the topic. |
| Semantic clustering | Which requests in this batch sound alike? | Related requests can have opposite intent. |
| Existing Excel intent check | Is this request for outbound delivery? | The rules apply specifically to workbook exports. |

At 0.36, three groups fall entirely outside the existing searches. Slow dashboards have $620,000 open and $90,000 closed lost associated. Offline work orders have $320,000 open. Entra sign-on has $200,000 open. Do not add these values across themes. One opportunity can appear in several. Check approved documentation before calling anything a missing feature. Investigate performance reports with support before diagnosing a defect.

**Inspect a mistake.** Open the Excel group. D15 asks to import inventory. It scores 0.510 against R-201, higher than the 0.369 between two genuine export requests. The existing intent policy flags D15. We preserve the raw grouping for evaluation. The original weekly recommendation stays separate.

**Two-minute exercise.** Predict what happens to the Excel group at 0.50. Try it. Find R-301 and D15 under ungrouped requests and the two remaining buyers below the minimum. Explain why a stricter score also misses legitimate demand. Return to 0.36.

## Verify independently

From the project directory, choose one server command. SQLite mode uses recorded pair scores and recomputes the groups. The live path uses the local model and PostgreSQL during refresh.

```bash
./scripts/api.sh
# Or, with the first server stopped
./scripts/api.sh --fixture
```

In a second terminal run the following commands.

```bash
curl -fsS 'http://127.0.0.1:8012/api/discovery?expanded=true&floor=0.36&minimum=3' | .venv/bin/python -m json.tool
.venv/bin/python -m evaluation.discovery.run
.venv/bin/python -m pytest -q tests/test_discovery.py
./scripts/test-postgres.sh tests/test_discovery.py
```

Read the API output in order. Check the 210 comparisons, four candidates, one smaller group and four ungrouped records. The evaluator checks frozen inputs before grading predicted pairs. At 0.36, clustering finds all 18 labeled related pairs and adds three incorrect pairs. A pair means two records judged to describe the same need. This small, author-labeled exercise measures coverage. It cannot establish performance on independent customer data.

**Interview answer** — “I reused stored embeddings to surface recurring problems without a topic list. I required every pair to clear a threshold, counted independent accounts and exposed the original quotes. I measured incorrect merges and missed pairs separately. The Excel import example showed why we still need intent checks before acting.”

**Engineering boundary.** The demo caps a batch at 100 requests. Pair storage grows quadratically and this simple merge implementation can take cubic time. For larger batches, first evaluate scoped nearest-neighbor retrieval against the exact reference. Track missed neighbors and changes in cluster membership before replacing it. No new service, LLM call or automatic CRM action runs here.
