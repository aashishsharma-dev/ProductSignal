# Relational data model

A table is a set of facts with a defined unit per row. A primary key identifies that row. A foreign key requires a matching parent row. The executable [schema](../sql/schema.sql) is shared by the two test engines.

```mermaid
erDiagram
  ACCOUNTS ||--o{ ACCOUNT_GRANTS : permits
  ACCOUNTS ||--o{ OPPORTUNITIES : owns
  ACCOUNTS ||--o{ RECORDS : supplies
  SNAPSHOTS ||--o{ OPPORTUNITIES : values
  SNAPSHOTS ||--o{ RECORDS : freezes
  OPPORTUNITIES o|--o{ RECORDS : contextualizes
  RECORDS ||--o{ PRIOR_REVIEWS : anchors
  DOCUMENTS {
    text document_id PK
    text status
    date published_on
  }
  ACCOUNTS {
    text account_id PK
    text name
  }
  ACCOUNT_GRANTS {
    text viewer_id PK
    text account_id PK,FK
  }
  SNAPSHOTS {
    date as_of PK
  }
  OPPORTUNITIES {
    date as_of PK,FK
    text opportunity_id PK
    text account_id FK
    bigint amount_cents
    text stage
  }
  RECORDS {
    date as_of PK,FK
    text record_id PK
    text account_id FK
    text opportunity_id FK
    text thread_id
    date occurred_on
    date updated_on
    text source
    text event_type
    text body
  }
  PRIOR_REVIEWS {
    text review_id PK
    text reviewer_id
    date as_of FK
    text record_id FK
    text decision
  }
```

| Table | One row represents | Why it matters |
|---|---|---|
| accounts | One customer ID | Two Springfields have different IDs and grants. Names are unsafe join keys. |
| account_grants | One viewer and account pair | A PM may have several accounts. There is no automatic global PM access. |
| snapshots | One Friday cutoff | Both files are complete histories as known that day. |
| opportunities | One deal at one cutoff | The same O-106 moves from open to closed lost. The date belongs in every join. |
| records | One source record at one cutoff | A note can have no deal. The compound foreign key prevents linking a note to another account's deal or another week. |
| documents | One version of public product guidance | Status and effective date decide eligibility. Documents are independent of customer accounts. Use new IDs for published revisions. |
| prior_reviews | One historical decision anchored to a dated record | D-22 belongs to pm-1 and R-220. It is input history, never a model label. |

## Reading the fixtures

The two Fridays contain six accounts, six deals each, three documents in the shared catalog and one prior dismissal. January 8 has 11 unique records. January 15 has 22 raw rows and 21 unique records. N-103 is an exact repeat in the second file. A conflicting repeat aborts the load. Dates are ISO calendar dates. Monetary amounts are integer USD cents.

A thread is a source reference scoped to an account. T-11 links an outage, an admin task and a customer confirmation. The three Excel requests sit in separate threads. Their semantic relationship is a future prediction. An event type represents a structured source update. The fixture does not infer it from free text.

## Access and time

| Simulated identity | Account grants |
|---|---|
| pm-1 | A-101, A-102, A-103, A-105, A-106 |
| seller-1 | A-101, A-102 |
| seller-2 | A-201 |
| Unknown viewer | None |

`visible_records` joins accounts to grants through the record's account ID. Bind a viewer and date before returning rows or computing metrics. No permission means no excerpts, citations, counts, prompt context or review history for that account. The fixture has no authentication. Anyone with file access can inspect the synthetic inputs. Production would bind a verified identity, apply database policies, reauthorize reads and discard stale cached results.

## Persistent import history

Alembic revision `0001_weekly` applies the frozen `sql/schema.sql` baseline and adds PostgreSQL-only `import_log`. One receipt per catalog or snapshot stores a unique key, a SHA-256 fingerprint and the time of acceptance. Each snapshot fingerprint covers the full parsed file and its historical review inputs. Whitespace and object key order are ignored. Reordering list items or revising a stored file triggers a conflict. New corrections need a future versioning workflow. Never edit the baseline to change an installed schema.

## Later migrations

Introduce `analysis_runs` for input, policy and model versions. Add `signals` for durable issues and `signal_evidence` as a many-to-many link from each issue to dated records. One note may support two issues. Anchor recommendations to a run and signal, use separate links for approved document versions, and append reviewer events to the proposal they address. Suppression must consider changed evidence, deal state, document status and reviewer scope. The current demonstration compares only source fields for one dismissed thread.

## Lesson 7 · Derived vectors

Alembic revision `0002_vectors` adds the vector extension and two PostgreSQL tables.

| Table | Identity | Payload |
|---|---|---|
| request_vectors | Account FK + model key + SHA-256 of exact UTF-8 body | Nonzero vector(384) and creation time |
| query_vectors | Model key + SHA-256 of approved reference text | Nonzero vector(384) |

The model key contains MiniLM name, revision, pooling, normalization, truncation and recipe version. A logical join from visible dated requests matches the account and computed fingerprint under the current model key. There is no direct record ID foreign key because many dated requests can share one vector. A vector alone never gives access to a source. Text edits leave older vectors available for historical evidence. A retention policy for orphaned or superseded vectors is future work. Treat vectors as sensitive derived data.

## Lesson 8 · Isolated practice requests

Revision `0003_discovery` adds `discovery_samples`, keyed by date and source ID, with an account and optional matching dated deal. The `visible_discovery` view combines authorized weekly requests and granted samples using an extra flag. The original records and import receipts stay unchanged. Embeddings reuse the account, model version and content digest key. Groups and representatives are recomputed per request. They have no durable identity across weeks.

## Lesson 9 · Source history

Alembic revision `0004_feedback` adds `feedback_items` keyed by source and native ID with one account and original event time. Each item has one or more `feedback_versions` keyed by the same pair and a UTC source update time. The version stores the approved source fields as JSON text, normalized body and optional deal metadata. Times use fixed-width UTC ISO strings for comparable ordering on both engines. Only Salesforce versions carry a stage and USD cents. The importer verifies email links against the owning account. `visible_feedback` joins account grants and account names. Existing Friday snapshots and import receipts remain separate.

## Lesson 10 · Derived excerpts

The January 26 bundle reuses the feedback item and revision tables. Mixed-source payloads retain their export filename alongside the approved raw fields. No new migration. An excerpt uses a source, native ID, revision timestamp and a zero-based character range in the normalized body with an exclusive end. S1 and S2 are local positions within one version. Group member indices point into the response only. They are unsuitable as permanent issue IDs.

## Lesson 11 · Reviewer decisions

Migration `0005_reviews` adds [signal_review_events](../sql/review_schema.sql). Each row is one PM action. The primary key combines reviewer, a fingerprint of the granted account IDs, a stable topic ID and an increasing revision. A unique request ID within each reviewer's scope prevents duplicate writes. The synthetic reporting date (`as_of`) and real save time (`created_at`, UTC) answer different questions.

`command_json` records the action, reason and optional value. `snapshot_json` keeps the prior proposed step, cited source revisions and the resulting state. Original and separated cards have separate decisions in a shared topic history. Each correction belongs to one account, source item, excerpt position and exact quote. The historical `prior_reviews` fixture and feedback revisions stay untouched. Fixture saves live in the ignored `.runtime/reviews.sqlite3` file.

## Lesson 12 · Derived briefing

No new tables. The report joins dated review cards to permitted feedback by source, native ID and revision. Each quote must match its original character range. Prior and current counts come from the included excerpts for each same-ID card. A shared topic history carries the specific signal ID, preventing a parent's dismissal from appearing as a decision on a separated child. Link an opportunity by ID and account to the visible Salesforce revision at the cutoff. Deduplicate again for the report-wide sum. Drafts are transient. Saved synthetic model responses are separate from decision history.

## Lesson 13 · Effective product passages

The frozen catalog remains unchanged. The [synthetic library](../data/knowledge/library.json) adds versions with publication, effective and exclusive end dates, audience and status. The citation identifies a document, version and one-based section. Each section carries a subject and field for conservative matching and an authored guidance category. Only the original, unchanged KB-11 and KB-12 catalog paragraphs inherit their reviewed metadata.

Alembic revision `0006_knowledge` adds `knowledge_vectors` keyed by model configuration and a digest of title, section heading and body. A 384-dimensional vector represents a passage. The same content can be reused across versions. Nine unique texts cover the three dates. Each date permits eight passages. The API supplies eligible digests to PostgreSQL before comparing vectors. Cached vectors alone never grant document access. Question vectors are transient.

## Lesson 14 · Dashboard response

The dashboard stores no additional tables. Each signal has included excerpts, prior sizes, decision metadata and optional dated guidance. A deal links back to every visible signal that references it. Count each deal once by opportunity ID. Count a mention by account and excerpt ID, which combines source, native record and span. A correction at the same location preserves the count. If the source renumbers spans, the pilot may count a removal and addition. The previous total is computed independently from visible groups at that cutoff.

## Lesson 15 · Evaluation artifact

No database migration. The derived JSON stores a version, report fingerprint and graded content. The report includes the grant fingerprint, model, threshold, dataset groups, per-case predictions, expected answers and method counters. Retrieval uses question IDs and dated passage references. Classification uses span IDs. Grouping and ranking publish aggregate values only. A case key is meaningful within its own task and split. This post-grading artifact must stay outside inference and indexing.

## Lesson 16 · Temporary conversation state

No migration. Each turn carries the selected date, a fingerprint of the scoped dashboard, an optional topic, a question and a local generation flag. The server resolves that topic against current signals. A response contains sections with one-based indices into its own source list. A source can identify a dated CRM opportunity, an excerpt ID, a document version and section, or a derived review summary. Only the UI holds previous turns. Review events still live in the review store. No chat transcripts or chat embeddings are added to PostgreSQL.

## Lesson 17 · Expanded Meridian cohort

The [field guide](../data/enterprise/README.md) describes the exports. Temporary tables have separate names and do not alter the pilot. CRM monetary fields become integer USD cents. Composite keys prevent linking a note to another account's opportunity. Missing usage remains SQL NULL. Individual documents carry version, audience, approval and effective dates.

```mermaid
erDiagram
    MS_ACCOUNTS ||--o{ MS_GRANTS : authorizes
    MS_ACCOUNTS ||--o{ MS_OPPORTUNITIES : owns
    MS_ACCOUNTS ||--o{ MS_FEEDBACK : raises
    MS_OPPORTUNITIES o|--o{ MS_FEEDBACK : links
    MS_ACCOUNTS ||--o{ MS_USAGE : reports
    MS_FEEDBACK ||--o{ MS_CASE_EVENTS : transitions
```

An account-week is the unit of usage. A source-native identifier names an activity in this fixture with disjoint prefixes. Opportunity histories support one terminal closure, while support cases may reopen. A prior report uses the stage and documents known at its cutoff. The [exposure query](../sql/enterprise_exposure.sql) selects distinct account and opportunity pairs before summing.

## Derived discovery view

No schema migration. Each signal is local to one reporting date. Its evidence rows contain a source ID, Unicode code-point offset and length within the normalized body, a rule-based intent and cosine to a representative excerpt. The API sends the same permitted records for lookups. A held ID has a reason instead. A deal may belong to multiple groups. The total is the union of distinct opportunity IDs. The account view includes all scoped contact history, which can exceed the selected group's evidence.

`scale_scores.json` stores a model key, an account-scope digest, hashes of exact wordings and the upper triangle of cosine scores in ten-thousandths. Hashes identify content and do not anonymize it. The fixture is restricted to synthetic text. There are 76 wordings across the full replay including earlier case states and 75 active on the final Friday.

## Quality report

The frozen challenge has 120 independent message IDs linked to 96 simulated account IDs with six channel categories. The existing March snapshot has 1,082 logical messages. Each reference file assigns one topic or an exclusion to every message ID. In the derived report each method has disjoint candidate memberships. Pairs are reconstructed from those memberships. No new operational tables or customer events.
