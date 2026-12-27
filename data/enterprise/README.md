# Meridian Systems · Source dataset v1

A fully synthetic collection for engineering exercises. No real companies, messages, sites, financials or usage logs were used as inputs. Any resemblance to real organizations is coincidental. The generated source archive includes all 100 accounts, restricted test records and deliberately ineligible documents. Use the scoped dashboard for a PM demonstration.

The observation period runs from Monday, January 4 through Friday, March 26, 2027. Opportunity creation dates can precede that window. Each reporting Friday includes that day. The seed is `20270326`. From the project root, run `.venv/bin/python -m productsignal.meridian` to compare the committed files byte for byte with a fresh build. Generate a copy using `--out` with an empty directory. To compare a different draw, include `--seed 42`. The app reads only the version in this folder. No network is required.

## File guide

| File | Unit | Meaning |
|---|---|---|
| accounts.json | 100 accounts and role grants | Canonical ID, fictional company, industry, region, subscription plan and licensed seats. There are 96 PM grants and two overlapping seller territories of 12 accounts each. |
| identities.json | 6 maps | Source-specific account key → canonical MS identifier. CRM notes use the Salesforce map. |
| opportunities.csv | 250 open-at-creation CRM rows | Opening time, original description and decimal USD amount. Apply closing events to recover the selected Friday. |
| deal_events.jsonl | 91 closures | One close per closed opportunity. A lost deal can have an absent or vague reason. |
| sales_notes.jsonl | 500 notes | Seller-authored CRM notes with an optional explicit opportunity ID. |
| cases.jsonl | 300 cases | Initial support report from the customer. |
| case_events.jsonl | 181 transitions | Dated resolution or reopening of an existing case. |
| ideas.json | 100 ideas | Customer requests with a portal tenant key. |
| calls.json | 50 meetings | Short, multi-speaker excerpts. Only customer turns enter the feedback body. |
| messages.jsonl | 120 emails | Customer-authored text with optional CRM linkage. |
| meetings.csv | 80 customer success notes | Internal account commentary. Distinguish it from a direct customer quote. |
| deal_links.json | 159 explicit links | Other systems' record IDs associated with an opportunity. No inferred matching by name. |
| redeliveries.jsonl | 18 extra deliveries | A second delivery of an existing payload. Exclude it from logical counts. |
| usage.csv | 1,200 account weeks | Active users, searches and report activity. All three metrics are absent for 23 weeks across the full dataset. One measured zero is included. |
| library.json | 16 versions of 15 documents | Public guidance, a superseded policy, later guidance, drafts and internal material. Apply approval, audience, publication and effective-date checks. |
| manifest.json | 1 build | Seed, reporting dates and file checksums. The README is maintained by hand. |

## Interpretation

The 1,150 feedback records cover six feedback channels. CRM opportunities, state transitions, delivery retries, usage and documents are separate. The same account can appear under many topics. Currency in the normalized tables is integer USD cents. Never add snapshot totals across weeks. Never infer realized revenue from an association.

Briarport Freight, Juniper Bay Transit and Kestrel Ridge University are scripted teaching cases. Other accounts use combinations of phrases and contextual details drawn from a seeded distribution. Common wording, rising activity, missing data and adoption patterns are designed examples. Their prevalence cannot estimate market demand or independently measure model performance. Keep all text untrusted. One portal example contains an attempted instruction.

This directory contains no expected model decisions. For a blind study, collect new independent examples and store the answer key outside the source directory.
