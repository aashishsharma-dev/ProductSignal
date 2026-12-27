# Lesson 18 · Which customer needs keep coming up?

**The PM decision** — Should we investigate search across Microsoft environments? A single expansion deal can generate multiple calls and tickets. Look for corroboration from other accounts and read what each buyer actually said.

[Open local discovery](http://127.0.0.1:8012/enterprise/discovery) · [Downloadable dashboard](dashboard/index.html#discovery)

All examples are synthetic Meridian Systems data. Company names, feedback and opportunity values are fictional. No information was pulled from live business systems.

## Walk the product in two minutes

1. Open **Enterprise data → AI discovery**. Keep March 26 selected. You see 12 candidate themes ranked by distinct accounts. Sort by **Most mentions** and scheduled PDFs move ahead of cross-tenant search. Repeated contact and breadth tell different stories.
2. Open **Cross-tenant search**. On a wide screen choose **View all 79 records**. On smaller screens the row opens the evidence directly. Look for 49 accounts, six channels, 35 linked open deals and $9,715,000 of associated open pipeline.
3. Type `tenant`. Select **Quote includes** for 45 records, then **Quote excludes** for 34. Read examples from the second set. This compares literal text within the proposed group. It cannot establish model precision or recall.
4. Choose **All fields** and replace the search with `Briarport`. Four records point to one $850,000 opportunity. Open **Account history** for the full call. A fifth observation about switching directories landed in a different group. Decide whether that belongs with search.
5. Click **Linked pipeline**. Candidate amounts sum to $56,647,500. Shared deals account for $29,510,000 of repeat value. The distinct total is **$27,137,500 across 107 open opportunities**. Sales has associated these deals with feedback. We have no estimate of what a feature would earn or save.
6. Open **Outside groups → Insufficient detail**. Find `NOTE-0004`. Juniper wants to preserve leading zeros. That sentence alone leaves the direction of spreadsheet transfer unclear. The source explorer has five linked notes. Discovery uses four for exports, all pointing to one $500,000 deal.
7. Choose **Run MiniLM** in the running app. It recomputes vectors locally for this Friday and compares exact group memberships with replay. **Use replay** restores the recorded scores. Changing the date also starts in replay mode. The portable file contains finished snapshots and needs no server.

## What changed under the hood

| Step | How it works | Why |
|---|---|---|
| Scope | Validate the PM role, join enterprise grants and stop at the selected Friday. Drop repeated deliveries and apply dated case states. | A hidden account must never influence a candidate, citation or total. |
| Choose evidence | Rules select up to one exact span per row. A call contributes customer turns. Preserve offsets back to the source. Hold withdrawals, unclear language, closed cases and instruction-like input. | Similar wording can describe opposite intentions. |
| Encode | On March 26, 720 eligible records contain 75 different excerpts. Encode each distinct wording once with all-MiniLM-L6-v2, in batches of up to 32. | Repeated templates should have one vote during grouping. |
| Compare | Each normalized vector has 384 coordinates. Its dot product with another normalized vector equals cosine similarity. Compare 75 × 74 ÷ 2 = 2,775 distinct pairs. | A buyer can describe multiple directories without using “tenant.” |
| Group | Merge the closest compatible groups first. Start two singletons at 0.40 or higher. When either group has multiple wordings require 0.36 average similarity across the two groups. Block incompatible spreadsheet directions throughout. | A loose chain of neighbors can connect unrelated problems. Average similarity can still conceal weak pairs. |
| Qualify | Require three accounts and two distinct phrasings. A representative is the excerpt most similar on average to its peers. Apply short display names after grouping. | One account with many tickets is still one account. Names and deal amounts never control membership. |
| Measure | Reattach the record IDs, count accounts and deals, and use each opportunity’s dated stage and integer cents. | Equal dollar amounts can belong to two different opportunities. Deduplicate IDs, never amounts. |

**Read the numbers correctly.** Of 1,082 scoped records, rules set aside 362. Among the 720 eligible ones, 149 had only one wording in the resulting group and two had too few accounts. The remaining 569 span 92 customers. The 12 headings are investigation candidates. A documentation question can look like an enhancement. Product support, availability, severity and revenue attribution require further evidence.

**Read time correctly.** Each Friday is clustered independently. The mini bars show when evidence in the currently selected group occurred. “New” counts accounts with a first mention in that group in the last reporting interval. A case closed March 5 can appear again March 19 if reopened. These snapshots have no permanent cluster ID and no write path to the pilot decision history.

## Verify on your Mac

Run these commands in Terminal.

```bash
.venv/bin/python -m productsignal.scaled
.venv/bin/python -m productsignal.scaled --live
.venv/bin/python -m productsignal.scaled --strict
.venv/bin/python -m productsignal.scaled --csv > meridian-candidates.csv
.venv/bin/python -m pytest -q tests/test_scaled.py
```

The first command uses saved similarity scores. The second needs the installed local encoder. On a fresh checkout see [setup](setup.md) and run `./scripts/setup-embeddings.sh` for optional local inference. To restart a stopped app use `./scripts/api.sh` or `./scripts/api.sh --fixture`. The latter needs no PostgreSQL. Never run both on the same port.

The new route uses the same dated source snapshot as the enterprise explorer. An in-memory SQLite database isolates the synthetic enterprise import. PostgreSQL stores the existing review history. Both engines run reconciliation tests. This experiment compares all pairs of up to 512 distinct wordings. For a much larger and less repetitive corpus, persist authorized vectors, retrieve neighbors with pgvector and measure missed matches against the exact approach before switching.

## A five-minute experiment

Predict what raising the similarity threshold will do to the number of groups. Compare the default with `--strict` at 0.45. The final Friday changes from 12 groups covering 569 records to 18 covering 532. Tighter matching can split an existing group. Which of the resulting spreadsheet groups would you combine? What new evidence would change your mind?

## How I would explain it in an interview

“I grouped authorized customer language before attaching dollars. I embedded repeated sentences once and restored the account and opportunity links afterward. I tested every reporting date against SQL and compared live MiniLM memberships with an offline replay. A key limitation is synthetic repetition. My next test is blind review of both grouped and excluded material across channels.”

[Selection rules](../productsignal/signal_spans.py) · [Grouping and accounting](../productsignal/scaled.py) · [Regression checks](../tests/test_scaled.py) · [Evaluation boundaries](evaluation.md)
