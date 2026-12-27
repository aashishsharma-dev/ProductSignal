# Lesson 14 · Run the weekly product review

**The PM's decision** is where to spend the next meeting. Which issue needs discovery, which seller needs guidance, and which claim still needs verification? Six feedback channels can describe the same issue and two issues can refer to one deal.

## Follow one example

Use the [portable dashboard](dashboard/index.html) after downloading it, or the [local app](http://127.0.0.1:8012/dashboard). The portable example always begins with a simulated split, dismissal and seller-intent correction. The app follows your own saved decisions. A new local setup starts with a mixed Excel group.

1. **Choose February 2.** Three signals are visible, but there are no new agenda items. The PM already separated inventory imports from report exports and dismissed exports on January 26. A refreshed timestamp alone does not reopen a decision.
2. **Switch to February 9 and open Mentions.** Nine visible excerpts become fourteen. Three were added. Two older ones returned with the Excel group. An intent correction on the existing Salesforce excerpt changes what it means without creating a new mention.
3. **Open Excel exports reopened.** In the supporting evidence, Northlake University asks, “Can we download our reports as Excel workbooks?” Look for CALL-09. The third account brings the group back to review. KB-12 confirms a format limitation. A sensible next step is to clarify the required columns before proposing engineering work. The separate inventory import remains a different request.
4. **Open Linked pipeline.** Harborline Foods appears in the Salesforce opportunity and two emails. Cross-tenant search and log retention both refer to OPP-850. One open opportunity contributes $850,000. You cannot infer that shipping either capability will win the deal.
5. **Check Product knowledge.** The dated policy answers the retention question with 60 days. A guide for a single tenant cannot answer the multi-tenant question. Ask the product owner to verify coverage. Lack of a matching document leaves support unknown.
6. **Open Weekly brief.** Examine the proposed agenda, then select a signal. The app links to the dated review queue for approval, edits or assignment. Saving there appends a decision. Return via Dashboard to see the result. The portable file is read-only.

## How it works

A **read model** is the shape of the data that one screen needs. The dashboard asks FastAPI for that shape in one request. The browser does not combine separate responses that might come from different moments during a meeting.

```mermaid
flowchart LR
    A[Review date and simulated PM] --> B[Visible records and PM decisions]
    B --> C[Current and previous briefing facts]
    C --> D[Distinct accounts and open deals]
    C --> E[Approved product question]
    F[Effective documentation] --> E
    C --> G[Checked recorded suggestions]
    D --> H[Dashboard response]
    E --> H
    G --> H
    H --> I[Inspect evidence or open review]
```

- **Read.** The server determines the viewer. PostgreSQL uses one consistent read for both weeks, so a concurrent save cannot mix two versions of the meeting. Both use current permissions. SQLite provides a local rehearsal.
- **Compare.** The prior dashboard includes the signals visible on that date. A bar compares one group's accounts with its earlier membership, even if that group was temporarily dismissed. The two comparisons answer different questions.
- **Calculate.** The finance calculation uses authorized open Salesforce rows and integer cents. A dictionary indexed by opportunity ID stores the amount once. Summing the signal rows would give $1.7 million in this example. Deduplicating on dollar value would also be wrong if two distinct opportunities happened to have the same value.
- **Interpret.** Recorded model results identify excerpts and group requests. Only selected topics have a mapped product question. Retrieval checks allowed product documents. The dashboard uses checked recorded AI suggestions or a deterministic fallback. It never starts a live Qwen generation.
- **Display.** JavaScript draws the charts, filters the table and opens details from that one response. Filtering the table leaves the weekly totals intact. Text from customers and reviewers is inserted as plain text. Only the review workflow can write decisions.

## Read the code in order

| File | Look for |
|---|---|
| `productsignal/api.py` | `dashboard_view` and `pm_session` bind identity, date and read access. |
| `productsignal/briefing.py` | `facts` builds the agenda. `exposure` collapses duplicate deals. |
| `productsignal/dashboard.py` | `build` assembles the view. `movement` reconciles excerpts. `guidance` attaches effective citations. |
| `productsignal/dashboard.js` | `render`, `signal`, `pipeline` and `brief` present those facts. |
| `evaluation/dashboard/demo.py` | A temporary SQLite queue generates a portable example without reading your saved review history. |

## Verify it yourself

With the server running, open [the JSON response](http://127.0.0.1:8012/api/dashboard?as_of=2027-02-09). Search for `movement`, `deals` and `OPP-850`. In the repository, run the isolated tests.

```bash
.venv/bin/python -m pytest -q tests/test_dashboard.py
.venv/bin/python -m evaluation.dashboard.demo
open docs/dashboard/index.html
```

## Interview answer

“I built a weekly review that traces an aggregate back to a permission-checked customer quote and a dated product document. One deal appeared under two signals. I counted by opportunity ID and kept both links for the PM to inspect. A replay test verifies that a returning signal can increase the visible count without every excerpt being new.”

## Five-minute exercise

Select February 9 and search the table for **Harborline**. Predict the number of rows, accounts and deals before opening **Linked pipeline**. Clear the search and choose **Reopened**. Explain why the financial total at the top stays the same.

<details><summary>Check your reasoning</summary>

The two Harborline matches point to one account and one open deal. The reopened export row has no linked deal. Only the table is filtered. The overview continues to cover five distinct accounts and one linked deal across all visible groups.

</details>

## Production boundary

This is a small synthetic portfolio demonstration. At enterprise scale I would use authenticated identity, enforce tenant isolation in the database, paginate evidence, measure query latency, and retest on permission changes. The deployable static file is suitable only for fictional data. Never expose a local PM server or export a real review history as a public demo.
