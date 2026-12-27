# Lesson 17 · Build a realistic enterprise dataset

**Why did linked pipeline fall in a week with 121 new feedback records?** That question is hard to explore with a tiny set of static examples. The new Meridian Systems dataset follows 100 fictional customers across ten industries for 12 weeks. The PM can trace an issue across systems, compare dated snapshots and inspect adoption alongside feedback.

Use [Enterprise data](http://127.0.0.1:8012/enterprise) in the running app, or open the downloaded [offline dashboard](dashboard/index.html#enterprise) and choose **Enterprise data**. This view explores the expanded source data. The original AI assistant, clustering, weekly review, review history and evaluation still operate on the small pilot. A source record can contain praise, a question or several unrelated needs. Its presence alone does not make it a valid product request.

## 1. Follow one account

1. Select **Through Mar 26 → One search after a merger**. Briarport Freight has seven records across six channels. Scroll down and open **Read full transcript**. The seller suggests moving files. The customer says the acquired company must keep its own directory. Only the customer turns become feedback.
2. Read the subsequent support case, feature request, seller note, two emails and success update. The final email asks about retention. Same account, same deal, different question. Avoid treating all seven items as independent evidence for a single need.
3. Open **Inspect usage by week**. Active seats decline from 1,400 of 2,000 to 800 of 2,000. That is 70% to 40%, a decline of 30 percentage points. This is a scripted example. The records support asking whether the merger affected adoption. They cannot prove why usage fell.
4. Find OP-0001 in the CRM section. The open expansion is associated with $850,000. Other opportunities on that account carry their own IDs. No money is assigned by interpreting the transcript.
5. Return to **Feedback** and search for `tenant`. Look for other companies with similar requests. This is a literal search. It can miss the phrase “separate SharePoint environments.” That gap motivates a later semantic retrieval experiment.

## 2. See what the generator created

| Source | All synthetic records | PM view through March 26 |
|---|---:|---:|
| Accounts | 100 | 96 |
| CRM opportunities | 250 | 242 |
| Sales notes | 500 | 467 |
| Support cases | 300 | 279 |
| Feature requests | 100 | 97 |
| Call transcripts | 50 | 46 |
| Customer emails | 120 | 115 |
| Customer success notes | 80 | 78 |
| Weekly usage rows | 1,200 | 1,152 |
| Product document versions | 16 | 12 active |

The middle six feedback rows total 1,150 across the company and 1,082 in the PM view. An account grant is a pairing between a viewer and a company. Four accounts are excluded from the PM role so we can test visibility. The raw development files include all 100 fictional companies. The portable dashboard embeds only data authorized for the demo PM, including historical versions that were effective in earlier weeks.

## 3. Understand the engineering

- **Generate.** A seed is a repeatable starting point for a random number generator. Seed 20270326 produces the same accounts, memberships, deals, timing and activity on the verified runtime. Selected customer stories are hand-authored. Other messages draw from industry and account profiles, weighted language patterns and recurring needs. See the file guide in `data/enterprise/README.md`.
- **Resolve identity.** Briarport might appear as `room-0001` in calls and `org-0001` in support. Both map to `MS-001`. The system joins on identifiers. It never assumes similarly named companies are identical.
- **Normalize.** The existing source adapters understand CSV, JSON and JSON Lines, a format with one record per line. A dedicated reader adds sales notes. Repeated deliveries must exactly match the original ID and payload. A mismatched retry or a deal belonging to another customer fails validation.
- **Respect time.** A CRM opening row and a later closing event describe one opportunity. The app only applies the closing event after its date. Cases can reopen. The document filter checks approval, audience and dates. A blank usage count means unknown. Zero means we measured no activity.
- **Keep the pilot intact.** The API checks the existing role, then applies separate demonstration grants in temporary SQL tables. Local requests use in-memory SQLite. The same tables and queries are exercised on isolated PostgreSQL. A larger deployment would persist revision history and apply identity and account authorization at every read. No new package or external connection is required.

## 4. Count the right thing

Choose **Five notes, one opportunity**. Juniper Bay Transit has five distinct notes attached to OP-0002. In the exposure query, `DISTINCT` reduces five repeated account and opportunity pairs to one pair. A join then looks up the amount on the matching CRM row. The result is one $500,000 linked opportunity. Adding note amounts would produce an incorrect $2.5 million. Summing distinct dollar values would also be wrong because two different deals can share a price.

The full query lives in `sql/enterprise_exposure.sql`. The top tiles describe the whole visible period through the selected Friday. Each chart bar covers that week's feedback only. Search and filters affect the list. Select **Linked pipeline** to see just the linked open deals.

## 5. Explain a surprising change

| Through Friday | Cumulative feedback | Linked open opportunities | Linked open pipeline |
|---|---:|---:|---:|
| March 19 | 961 | 127 | $32,930,000 |
| March 26 | 1,082 | 126 | $31,500,000 |

Compare the sets of linked open opportunity IDs on the two Fridays. Ten worth $3,055,000 left the open set. Six closed won and four closed lost. Nine worth $1,625,000 entered the linked set. The net change was −$1,430,000. A drop in open pipeline can include successful sales.

To verify one example, choose **Opportunities** and search for `OP-0048` on both dates. This $2,180,000 deal moved from open to closed won. That alone explains why a lower pipeline figure cannot be called lost revenue.

## 6. Verify independently

Run these commands from the ProductSignal repository root. The first checks the versioned source files. The next prints one row per Friday with amounts in integer cents.

```bash
.venv/bin/python -m productsignal.meridian
.venv/bin/python -m productsignal.enterprise
.venv/bin/python -m pytest -q tests/test_enterprise.py
.venv/bin/python -m evaluation.dashboard.demo --enterprise --out .runtime/enterprise.html
open .runtime/enterprise.html
```

The PM API also accepts a cutoff, for example [the January 22 response](http://127.0.0.1:8012/api/enterprise?as_of=2027-01-22). Regenerate a separate copy with `.venv/bin/python -m productsignal.meridian --out .runtime/meridian-copy`. The generator requires a new or empty output directory.

## Interview example

“I built a seeded simulation of six feedback channels, CRM history and usage. I used customer identity mappings, explicit opportunity IDs and dated events to reconstruct what a PM could see each Friday. I tested repeated deliveries, conflicting evidence, missing measurements and revoked access. Before scoring AI against it, I would get independent labels and test on unfamiliar phrasing.”

## Five-minute exercise

Follow **Kestrel Ridge University** through February 19, March 5 and March 19. At each cutoff, write one sentence about the sign-in issue and cite the strongest available record. When would you ask a human to investigate? Explain why the internal cleanup task and a new customer report deserve different treatment.
