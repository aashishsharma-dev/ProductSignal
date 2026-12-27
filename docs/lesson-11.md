# Lesson 11 · Human review and persistent agent memory

**The PM decision** — Should we investigate demand for Excel exports? Three accounts mention workbooks, but one needs to upload inventory. If you correct that mistake today, do you have to do it again next week?

## Try it in three minutes

Open the [Product review queue](http://127.0.0.1:8012/review). Use fictional notes only. Saving changes the local PM queue. For a disposable demonstration, use the rehearsal below.

1. **26 Jan · First review.** Open **Excel workbook workflows**. Springfield Transit Authority wants to download reports. City of Springfield, IL wants to export them. Alder County Libraries wants to import workbooks. The warning blocks acceptance while both directions are present.
2. Under the library quote, **IDEA-26 · S2**, select **Split out**. Enter *Excel inventory imports* and the reason *The library wants to upload inventory*. Save. The original group now has two export accounts. The new group has one import account with its own decision. Use **Exclude** only to set a quote aside.
3. In **Excel report exports**, choose **Dismiss**. Try *Two export buyers so far. Revisit if another account asks.* Open **Decided** and expand **Evidence at decision time**. Two entries share the same topic history. Each retains the proposed step, the reason and the relevant citations.
4. **2 Feb · Refresh.** Check **Decided**. CASE-26 has a newer timestamp and the same wording. The dismissal holds. Reloading the page returns to January 26. Select February 2 again to see the saved result.
5. **9 Feb · New evidence.** Open **Reopened**. In CALL-09, Northlake University asks, “Can we download our reports as Excel workbooks?” There are now three distinct export buyers. The library stays separate. The PM can accept a discovery step without promising delivery.

The reason is for people to read. The app does not interpret “another account” as a custom trigger. Any change to the included facts described below can prompt reconsideration, even below the demo's three-account discovery threshold.

## How it works

| Step | What runs | Why it matters |
|---|---|---|
| 1. Retrieve | Python selects the latest feedback revision allowed by the PM's account access and the selected date. | No future or hidden evidence should influence a count. |
| 2. Suggest | Replay recorded Qwen labels and MiniLM similarity scores from local synthetic data. Rebuild the Lesson 10 groups. | Related wording can hide different business needs. The PM can inspect every candidate excerpt. |
| 3. Remember | Look up the most recent saved state for this reviewer, visible accounts, topic and cutoff. Apply corrections to matching excerpts. | Original predictions and source quotes remain available for comparison. |
| 4. Compare | Build a set of distinct facts from account, normalized quote, effective intent and linked opportunity. Compare it with the set saved at the last decision. | A timestamp or exact repeat from the same buyer on the same deal stays quiet. An added or removed fact reopens a previously decided card. |
| 5. Decide | FastAPI checks the selected card and excerpt again. A valid save appends one event in PostgreSQL. | Retries with the same request ID are safe. A stale tab must refresh. |

**Why use a database?** A Salesforce team can review an opportunity’s field history even after the seller closes their browser. Here, the lasting record is a history of PM decisions. The model does not learn new weights. Python uses that history each time it rebuilds the queue. A reopened status is calculated when reading. Seeing it twice creates zero extra decisions.

**Actions.** Accept records agreement with the next step. Assign records an internal team label. Dismiss removes the item from active review. Edit next step and Return to queue put it back in review. Correct intent changes how a quote counts. Exclude and split can be reversed. Once a later decision is saved, earlier weeks for that topic are read-only.

## Follow the code

From the repository root, open `productsignal/review_queue.py`. Follow `candidates()` → `project()` → `basis()`. Then find `apply()` and the insert into `signal_review_events` in `queue()`. The new table is defined in `sql/review_schema.sql`.

The browser reads [GET /api/review](http://127.0.0.1:8012/api/review?as_of=2027-02-09). Saving sends a JSON command to `POST /api/review` with the current version, a unique request ID and a reason. The server takes the quote from the authorized source. Each save includes the state after the change and the evidence the reviewer saw before it.

## Verify without changing your queue

```bash
.venv/bin/python -m evaluation.review.rehearsal
.venv/bin/python -m pytest -q tests/test_review_queue.py
./scripts/test-postgres.sh tests/test_review_queue.py
```

The rehearsal uses a temporary SQLite file, closes it and opens it again. Expect **dismissed · 2**, **dismissed · 2**, **reopened · 3** and two saved decisions throughout. The PostgreSQL script runs against a disposable server. To restart the live app if it is stopped, run `./scripts/api.sh` and leave Terminal open. Fixture mode uses `./scripts/api.sh --fixture` and a separate local decision history.

## What to try next

**Exercise** — Open **Search across Microsoft 365 tenants** on January 26. Inspect OPP-850. Is this a general request or a condition of purchase? Correct the intent, assign a team and predict what will happen to the owner on February 9. Look for CASE-09 and check the saved history.

**Interview answer** — “A clustering error inflated demand by combining imports with exports. I gave reviewers a way to split the evidence and saved their decision with its sources. I replayed three weeks and verified that a timestamp refresh stayed quiet while a new buyer reopened the decision.”

**Pilot limits** — One simulated PM and three curated topic identifiers. A split follows that particular excerpt. Future import quotes still need inspection. Rewording can cause unnecessary reviews. A topic that disappears from grouping needs a separate history search in a future release. The display uses synthetic dates and does not schedule jobs, send assignments, update a CRM or retrain a model. Production would need authenticated reviewers, team permissions, a retention policy and tested handling of changing groups.
