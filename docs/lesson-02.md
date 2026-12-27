# Lesson 2 · What changed since Friday?

**Goal** — Run the first persistent part of ProductSignal and explain why a retry can safely show the same changes. Allow ten minutes. You only need Terminal.

## 1. Run the real import and review

Imagine a Salesforce export finishes, but the importer loses its connection before acknowledging success. On retry, the product manager still needs to see the original changes once.

```bash
./scripts/review.sh
```

The two snapshots have already been imported in the recorded run. Expect **0 loaded, 2 unchanged**. A fresh installation will load both the first time.

The report below that line should still show **10 new records**. The two numbers answer different questions.

| Question | Comparison | Answer |
|---|---|---|
| Did this run save new batches? | Files against the stored import receipts | No |
| What changed for the PM? | January 15 against January 8 under the PM's grants | Ten new sources and one timestamp-only refresh |

Read the line for A-103. The earlier confirmation Y-310 and the later case C-311 explain why the issue reopened. The city thread A-101 is resolved even though I-110 still needs internal cleanup.

## 2. Follow one decision in the code

Open `productsignal/ingest.py` and find `import_friday`. These lines are the heart of the feature.

```python
with db.transaction():
    if not claim(db, day, [week, reviews]):
        return False
    load_week(db, week)
```

- A **transaction** saves a group of writes together. If the last row fails, PostgreSQL also rolls back the receipt and earlier rows for that Friday.
- **Idempotency** means repeating an operation leaves the same stored result. The date identifies the batch. A fingerprint of its contents tells us whether this is a safe retry. Changed contents for an imported date stop the run for review.
- R-220 has a different sync date across Fridays. It carries the same customer request. The comparison keeps that refresh separate from material edits. The fingerprint protects a single Friday's history. The business rules compare different Fridays.

An enterprise team would keep import receipts separate from reviewer decisions. A successful import cannot establish whether a customer issue has been resolved. Only the evidence can do that.

## 3. Try one change yourself

Seller-1 can see A-101 and A-102. Predict whether the reopened Northlake case on A-103 will appear. Then run the same command with only the viewer changed.

```bash
./scripts/review.sh --viewer seller-1
```

Check your answer. Expect four new records and no Northlake case. See `weekly_changes` in `productsignal/review.py` for the two calls that load the viewer's records before comparison.

**Your turn** — Explain in one sentence why the importer can say zero loaded while the seller sees four new records. Then predict the result for `--viewer seller-2`.

## 4. Verify a failure safely

```bash
./scripts/test-postgres.sh -k 'replay_across or bad_friday'
```

These two tests use a different, temporary database. One reconnects and checks that receipts, source counts and review history are stable. The other introduces a conflicting final record, verifies rollback and retries the corrected batch.

**Interview version** — “I made Friday imports safe to retry with a unique batch key and a content fingerprint. I saved the receipt and rows in one transaction. Then I compared two snapshots after applying account permissions, so a retry preserved the same weekly report.”

**Next build** — Turn the report downloads into a discovery candidate with evidence. Decide whether “.xlsx,” “native Excel workbook” and “Office Open XML spreadsheet” are the same customer need. Start with explicit rules and test them before adding a model.
