# Lesson 9 · Six sources, one customer feedback inbox

**Decision for the outbound PM** — Does a search request have support from three independent buyers? Would a case correction or two messages from the same account change your answer?

Open [Customer feedback](http://127.0.0.1:8012/feedback). These are fictional Meridian records. The five original excerpts come from the cross-tenant search story. For this exercise we assigned each to a different existing account and created a second Monday. The following week adds a correction and a buyer email to test the first interpretation.

## A three-minute walkthrough

1. Choose **Fri 22 Jan** and select **Sales call**. Open **Trace this record**. The original JSON contains a seller question and a customer response. Only the customer's words go into the feedback text. The full approved source fields remain available to the authorized reviewer.
2. Select **Salesforce opportunity**. The seller describes a purchase condition. The amount comes from the CRM export. A seller's summary is a different kind of evidence from a buyer's own words.
3. At the bottom, inspect the related records. The call, case and portal request span three accounts. The $850,000 deal is outside this group on Friday. The total in the header covers the visible CRM inbox. It cannot be attributed to the group.
4. Choose **Mon 25 Jan**. Read **Earlier evidence** under the support case. IT now says the missing site was in the same tenant. An indexing problem weakens the cross-tenant interpretation. The old wording remains available in Friday's view.
5. Select **Customer email** and trace its account. The buyer and seller now describe the same deal. The sales opportunity, idea and email form a group of three records but only two accounts. Our three-account discovery rule no longer qualifies a group. Follow up with the seller about procurement and ask support to verify indexing separately. Neither action requires promising a feature.

| PM view | Current records | Channels | Accounts | Visible versions | Open CRM value |
|---|---:|---:|---:|---:|---:|
| Fri 22 Jan 2027 | 5 | 5 | 5 | 5 | $850,000 |
| Mon 25 Jan 2027 | 6 | 6 | 5 | 7 | $850,000 |

## Trace the engineering

**Ingestion** means collecting evidence in a form the rest of the product can use. Each source names its fields differently. A small adapter tells Python where to find the external ID, account reference, event time, revision time and text.

| Synthetic export in `data/feedback/` | Source record | How we obtain the text |
|---|---|---|
| calls.json | CALL-18 | Customer turns in a transcript |
| cases.jsonl | CASE-47 | Case description, one revision per line |
| opportunities.csv | OPP-850 | Seller's Description field |
| ideas.json | IDEA-42 | Request field in the portal's ideas list |
| meetings.csv | QBR-22 | Customer success manager's note |
| messages.jsonl | MSG-25 | Approved email body |

**Normalization** gives each record the same field names. UTC keeps timestamps comparable. The Salesforce row has an amount of 850000.00 USD. We use decimal arithmetic to store 85,000,000 cents. The email only references the opportunity.

**Identity resolution** uses a reviewed lookup file. In Salesforce, the account key is `001-MER-05`. In the mail export, the customer key is `buyer-55`. Both map to `A-105`, Harborline Foods. The importer checks the account on the linked opportunity. A shared company name or a high similarity score cannot grant access or establish a deal link.

**Idempotency** means retrying the same delivery leaves the stored result unchanged. A source and its native record ID identify one item. The source revision timestamp identifies a version. Identical retries do nothing. A different payload at the same version, an unknown account, a changed owner or a mismatched deal rejects the batch. A transaction commits everything together or rolls the changes back.

**Historical reads** use the latest source revision available by the selected UTC day. The API checks today's account grants, even for past views. This is source history. A late export can backfill a previous day because we do not yet track exactly when ProductSignal first received each version. This is a cumulative inbox through a date, not a weekly delta.

**Semantic comparison** runs after reading authorized current evidence. The app reuses Lesson 8's clustering code with locally recorded cosine scores keyed to exact text and model version. New text without scores leaves the inbox readable and the preview unavailable. The CLI can run the actual MiniLM encoder locally. No AI participates in ingestion, account matching or financial calculations.

## Read the SQL

This teaching query shows why a correction counts as another version of the same item. The application fetches the version rows too so the PM can inspect earlier wording.

```sql
SELECT source, native_id, count(*) AS versions, max(updated_at) AS latest
FROM visible_feedback
WHERE viewer_id = 'pm-1'
  AND updated_at <= '2027-01-25T23:59:59.999999+00:00'
GROUP BY source, native_id
ORDER BY source, native_id;
```

The view joins versions to account grants. The date filters the evidence before grouping. The support case has two versions. All other visible records have one. Change the cutoff to January 22 and count again.

## Verify it on your Mac

From Terminal, these commands work alongside the running API. The first two use an in-memory copy of the local exports. The third uses the installed MiniLM model. PostgreSQL tests create a separate temporary database.

```bash
.venv/bin/python -m productsignal.feedback
.venv/bin/python -m productsignal.feedback --as-of 2027-01-25 --viewer seller-1
.venv/bin/python -m productsignal.feedback --as-of 2027-01-25 --compare
.venv/bin/python -m pytest -q tests/test_feedback.py
./scripts/test-postgres.sh tests/test_feedback.py
```

If the server is stopped, run `./scripts/api.sh` for PostgreSQL or `./scripts/api.sh --fixture` for SQLite. Open [Friday JSON](http://127.0.0.1:8012/api/feedback?as_of=2027-01-22) and [Monday JSON](http://127.0.0.1:8012/api/feedback?as_of=2027-01-25). The server chooses the viewer.

**Exercise** — Find two different external IDs for Harborline in the trace panels. Explain why Monday adds one record and two versions while adding zero accounts and zero dollars. Then switch to the seller command and explain why the $850,000 opportunity disappears.

**Interview example** — “I normalized six synthetic enterprise exports, preserved speaker attribution and source revisions, and used account mappings to avoid treating multiple channels as independent demand. I tested duplicate retries, corrections and authorization on both databases. An updated support case changed which evidence went to product review.”

## Production boundary

This exercise uses controlled synthetic file exports. At deployment, approved read-only connectors would replace file readers. An enterprise team would add authenticated users, source-specific access checks, incremental cursors, retention and deletion handling, redaction, failed-record review and monitoring. Avoid connecting real mail, recordings or CRM data to this demo. The importer rereads a small batch at API startup and rejects malformed batches. A fresh update timestamp creates a new revision even if only metadata changed. Detecting meaningful changes and extracting separate issues from long conversations are further steps.
