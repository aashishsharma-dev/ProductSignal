# Lesson 3 · From a customer request to a FastAPI response

**Decision** — Should Meridian interview customers about native Excel exports? You will trace one signal from raw evidence to a read-only API. Allow 15 minutes.

## 1. Start the service

```bash
./scripts/api.sh
```

Keep Terminal open. Visit [the live walkthrough](http://127.0.0.1:8012/weekly) and select January 8. The launcher starts private PostgreSQL, checks the two imports, then starts Uvicorn, the local HTTP server. Stop both with Control-C. Use `./scripts/api.sh --fixture` for an in-memory SQLite replay.

## 2. Trace the language rule

Open [productsignal/excel.py](../productsignal/excel.py). In Salesforce terms, we start with feature requests related to Accounts and sometimes Opportunities. The SQL in `workbook_requests` limits rows to the viewer's grants, date and request source **before** Python sees the text. A left join preserves a customer need even if the buyer has no opportunity.

`match_export` uses regular expressions, which are patterns for finding text. A sentence must contain a recognized format and an outbound cue. The rule abstains on ambiguous phrases about importing, uploading, CSV, PDF and common negations. It returns the matching words so a PM can inspect the result.

| Visible buyer | Format | Delivery cue | Source | Deal |
|---|---|---|---|---|
| Springfield Transit Authority | .xlsx | download | R-201 | O-102 · $120,000 |
| Northlake University | native Excel workbook | arrive | R-301 | O-103 · $120,000 |
| Harborline Foods | Office Open XML spreadsheet | download | R-501 | O-105 · $80,000 |

Transit mentions CSV in the next sentence. Restricting the rule to one sentence preserves the download request. A conservative rule can miss legitimate comparisons such as “Please export XLSX instead of CSV.” Record that failure before trying a model.

## 3. Inspect the calculation

The matcher supplies the actual record IDs to [exposure.sql](../sql/exposure.sql). Its first step repeats the access and date checks. It counts mentions and accounts separately, then builds a distinct set of deal keys.

```sql
SELECT DISTINCT as_of, account_id, opportunity_id
FROM selected
WHERE opportunity_id IS NOT NULL
```

Joining these keys to the dated opportunities gives $120,000 + $120,000 + $80,000 = $320,000 open. Distinct dollar amounts would incorrectly give $200,000. A repeated mention of O-102 adds zero dollars. The January 8 total was $240,000. Harborline adds $80,000 on January 15. These are associated amounts. No causal loss or benefit has been established.

## 4. Decide whether discovery is warranted

The approved January release guidance KB-12 explicitly rules out native workbooks. The draft KB-13 cannot establish availability. Our demonstration policy suggests discovery at three distinct accounts and monitors fewer. This threshold is adjustable in `DISCOVERY_ACCOUNTS`. Lack of verified guidance returns `verify_capability`. The release check is specific to the reviewed January passage. A revision or another relevant approved document requires review.

## 5. Follow an HTTP request

A route is the combination of a method and a path. FastAPI maps the GET route in [api.py](../productsignal/api.py) to the Python function `excel_export`. Pydantic checks the input date and the shape of the returned JSON. The route calls `excel_signal` in a fresh read-only transaction, then returns the structured result.

```text
Browser → FastAPI → authorized requests → match_export
        → distinct deal SQL → approved guidance → JSON
```

In a second Terminal window, inspect the raw response or use [interactive docs](http://127.0.0.1:8012/docs).

```bash
curl -fsS 'http://127.0.0.1:8012/api/signals/excel-export?as_of=2027-01-15' | python3 -m json.tool
```

Read `current.evidence`, `current.deals`, `current.metrics.open_cents`, `previous`, `change` and `recommendation.evidence_ids` in order. The date defaults to the latest stored snapshot. Without a snapshot exactly seven days earlier, both comparison fields are null. Missing dates in storage give HTTP 404. Malformed dates and extra parameters give HTTP 422.

## 6. Your exercise

Predict what happens to the count, pipeline and recommendation if the only visible matching account is Transit. Run the following in another Terminal without stopping the PM view.

```bash
./scripts/api.sh --fixture --viewer seller-1 --port 8013
```

Visit [the seller walkthrough](http://127.0.0.1:8013/) and check your prediction. Explain why filtering after aggregation would leak information. Press Control-C in each server window when done.

**Verification** — Run `.venv/bin/python -m pytest -q tests/test_excel.py` and `./scripts/test-postgres.sh`. Tests cover the customer group, equal prices, extra mentions, no deal, closed-lost stage, unverified docs, scope changes and the HTTP contract.

**Interview practice** — “I separated a language rule from financial calculations. I filtered records by the current viewer, kept excerpts for inspection, and counted each opportunity once per snapshot. I compared the recommendation with an independently specified development case. I still need unseen examples to measure generalization.”
