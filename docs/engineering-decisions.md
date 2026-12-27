# Engineering decisions

## Why use both SQLite and PostgreSQL?

RevenueOS rebuilt a read-only SQLite snapshot for each request and used a local file for team state. SQLite runs inside Python, costs little to set up and supports transactions and joins. It allows one writer per database at a time. That fits an offline exercise. [SQLite guidance](https://www.sqlite.org/whentouse.html)

PostgreSQL has a server that clients connect to. Later, a weekly import and reviewers can work concurrently, with transactional updates, managed roles and row-level policies. The extra server, connection handling and migrations have a real maintenance cost. The weekly review uses persistent local storage. Tests run in a separate disposable cluster. The fixture volume alone would not justify moving. [PostgreSQL architecture](https://www.postgresql.org/docs/16/tutorial-arch.html) · [Row security](https://www.postgresql.org/docs/16/ddl-rowsecurity.html)

Both engines enforce the same relationship checks here. SQLite needs foreign keys explicitly enabled and has more flexible typing. Python validates ISO dates and integer amounts before insert. The future application role must be a non-owner subject to access policies. Testing a join under a local test owner does not validate production row security.

## Which tool earns its place?

| Timing | Choice | Trade-off and decision trigger |
|---|---|---|
| Now | Python, SQL, pytest, Psycopg | Read the joins directly. Psycopg connects the same tests to PostgreSQL. SQLite keeps the tutorial dependency-free. |
| Now | Alembic and SQLAlchemy Core | Alembic applies versioned schema changes through SQLAlchemy. Psycopg executes explicit reporting SQL. One extra dependency pair buys a recorded schema version across restarts. |
| Now | FastAPI, Pydantic, Uvicorn and HTTPX | Serve typed JSON and validate explicit PM review commands. Uvicorn runs the local server. HTTPX tests requests in process. Keep matching and SQL callable without HTTP. |
| Week 3 | One local provider plus fixture responses | Start with llama.cpp given the previous working setup. Consider Ollama only if it simplifies local operation. Use one small interface and record invalid outputs. Never silently switch to a paid provider. |
| Now | Local MiniLM, OpenVINO, Tokenizers and NumPy | Use the CPU on this Intel Mac, without a second Python install or hosted inference. Run one vector scan over a few authorized requests. Lesson 7 now persists the vectors and retains this Python comparison. |
| Week 4 | One review screen | Start with simple server-rendered HTML if that fits. Use React and TypeScript when interactive edits need client state. Tailwind and charts are optional. |
| Later | Docker, hosted PostgreSQL or Supabase | Revisit for reproducibility or shared deployment. Avoid a second infrastructure stack for one Mac. |

## Workbook rule

Start with explicit format aliases and an outbound delivery cue in the same request sentence. A third independent account plus reviewed release guidance triggers discovery in this demo. The threshold is a working hypothesis. Keep cents, permissions and decision rules deterministic when testing future model-based matching.

## Why keep the baseline?

On the 24 held-out texts, the model found four more true requests in total while adding eight false alarms overall. The model also missed two positives the rule found. Keep both visible, and keep semantic candidates outside the active recommendation. A PM should examine disagreement before changing the evidence. We used [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and its masked mean pooling recipe.

## AI concepts in this product

An **embedding** is a list of numbers representing text. “Native Excel workbook” and “Office Open XML spreadsheet” may point in similar directions. **Cosine similarity** compares those directions using the dot product divided by the product of the vector lengths. Near 1 means similar direction. A high score can still merge a request to import with a request to export. Validate groups against labeled examples before setting a threshold.

**Clustering** groups related requests. Count distinct customers after grouping. **Retrieval-augmented generation (RAG)** fetches relevant approved passages first and gives those passages to a model as context. KB-12 explicitly excludes workbooks. An empty search result leaves capability unknown. **Orchestration** is the Python code that orders retrieval, decision, validation and review. A model never controls grants, joins or financial totals.

## Hybrid retrieval and conditional inclusion

Use the union of Boolean rule and semantic hits to preserve a candidate found by just one method. Requiring both would drop the paraphrases this experiment is meant to recover. A second deterministic pass checks short English requests for direction, format, active demand and conflicting cues. It makes the reasoning visible and adds no dependencies. Indirect refusals can still pass. A held case contributes no evidence to the experimental total. Retain the original weekly rule until human review and a larger evaluation justify a change.

## Lesson 6 · Pay the inference cost only on reviews

Use the local Qwen2.5 1.5B model and llama.cpp through a private Unix socket. The isolated runtime is compatible with this Intel Mac and its CPU. Starting it per interactive request adds latency but avoids a long-lived service. Batch mode amortizes startup. Keep Pydantic and HTTPX already in the project. Request a closed intent category and a direct quote. Deterministic code decides whether the quote is adequate. Both standard and cautious checks have made mistakes. Keep this feature as a read-only comparison until independent validation and reviewer feedback are available.

## Lesson 7 · Reuse embeddings inside PostgreSQL

Install [pgvector 1.0.0](https://github.com/pgvector/pgvector/tree/v1.0.0) in the project-local PostgreSQL 16 build. Use psycopg parameters and cast the numeric array text to the native vector type at insertion. No extra Python adapter or hosted vector service is necessary for these small batches. Rank all scoped rows exactly. The primary key supports reuse. No approximate nearest-neighbor index is justified by five visible requests. A larger deployment should process changed records in bounded batches, version the encoder recipe, enforce database roles, plan vector retention and measure recall before introducing approximation.

## Lesson 8 · Exact complete-link clustering

Use the existing pgvector operator and a small deterministic Python merge loop. Complete linkage prevents weak chains and leaves unrelated requests alone. A fixed cluster count would force a guess about how many needs exist. We accept slower execution for explainability within a 100-request cap. Use a real representative quote and show every member. Require three distinct accounts by default and let reviewers check conflicting intent. Keep the sample data opt-in for the discovery path. No additional dependencies.

## Lesson 9 · File exports before live connectors

Use Python's CSV and JSON readers with explicit source field mappings and a reviewed account crosswalk. This needs no credentials, paid services or new packages. Unknown fields or conflicting identities reject the local batch. Preserve immutable revisions to make corrections inspectable. Reuse existing grants and the local database. Avoid updating the weekly snapshot catalog with partially populated weeks. The optional grouping preview replays recorded text-pair similarities so ingestion stays independent of inference. Production would need per-source recovery, authenticated access and data minimization.

## Lesson 10 · Constrain the model to existing evidence

A deterministic splitter preserves character offsets. The model sees all numbered excerpts from one authorized record and must output exactly one allowed label per key. This limits invented content and keeps local inference small. Short English inputs with clear sentence boundaries work best. The model can still overlook a refusal or a purchase condition. Compare with rules and keep interpretation separate from financial calculations. Reuse Qwen and MiniLM with versioned local replay and no new dependencies. Show an advisory warning when import and export language mix. Keep measured predictions unchanged.

## Lesson 11 · Keep review decisions in SQL

A PM needs to know what changed since a particular decision. Use an append-only application history with small JSON snapshots for this pilot. Storing snapshots costs extra space but makes a dated read simple. Rebuild from authorized evidence and the latest permitted snapshot. Changed account grants hide old history because free-text reasons can mention another account. A production deployment would need authenticated users, stricter database roles, retention controls and a policy for changed access.

Three curated source locations provide stable topic IDs. Cluster membership still comes from the recorded model run. A group with zero or several known locations uses a fingerprint of its members, preventing uncertain inheritance. Compare sets of account, normalized quote, effective intent and opportunity ID. A paraphrase can reopen a review. No fuzzy matching of prior dismissals or model training. Reuse FastAPI, Pydantic and both local databases without new dependencies.

## Lesson 12 · Give the model an editorial role

Reuse the PM queue and pinned local Qwen runtime. Code determines access, changes, priorities and money. The model chooses a supporting excerpt, writes discovery questions and drafts a short meeting agenda from bounded topics. Python selects an explicitly labeled hypothesis for the chosen evidence. An earlier prompt led the model to copy an unrelated mobile-access example. We removed that example from the agenda prompt and kept a regression test. Reject invalid lines individually and keep PM edits authoritative. Restricting the vocabulary can reject good wording. Compare with the queue before expanding this approach.

## Lesson 13 · Retrieve by relevance and verify scope separately

Use authored sections for this small library. Rank the allowed text with 70% MiniLM cosine similarity and 30% shared-word Dice similarity. Require a unique matching subject and field in the eligible library, a top-three hit and at least 0.25 combined score. If neither live nor recorded embeddings are available, use word overlap with a 0.12 floor. These thresholds are pilot settings. A separate small vector table reuses pgvector without mixing knowledge with account-level text. No new dependencies.

Use extractive RAG for seller-facing product facts. Qwen selects a source and returns a complete quotation, with a separately checked follow-up. A verified direct excerpt is cheaper for simple facts and is also the fallback for a rejected model response. An unanswered question is never proof that functionality is missing. A reserved paraphrase showed that conservative scope rules can reject a useful result. Production requires governed document ingestion, entitlement checks and independently reviewed evaluations.

## Lesson 14 · One consistent weekly view

One read session produces the dashboard, including both cutoffs. Assembling the existing briefing and retrieval results costs more work per request than reading a cached total, but avoids stale decisions or shared caches crossing permissions. A small payload can include all excerpts in this pilot. A larger deployment would page evidence behind the same authorization and snapshot checks.

Use the existing HTML stack and native SVG so the same UI can run from one file. No additional runtime packages, browser build or model calls for drafting. The generated demo creates its own queue. Never snapshot the user's database for portfolio material. A future React migration should be justified by shared editing state or components across screens.

## Lesson 15 · Separate evaluation from the serving path

Use a reproducible offline grader and a small read-only FastAPI endpoint. Recheck a content fingerprint and the original PM grant set before serving the complete synthetic result. A digest detects accidental drift and does not authenticate the author. The trade-off is that the report changes only after an explicit rebuild. No extra runtime packages, paid inference or scheduled infrastructure. Track correctness on decided cases separately from recall and review burden. Compare both policies on identical Qwen outputs. Reusing inspected data for regression is useful, but a new claim requires new independent tests.

## Lesson 16 · Separate understanding, evidence and drafting

A small English question router reuses MiniLM for high-similarity follow-ups. Keep explicit dates, permissions, unique opportunity counts and approved answers in application code. Reuse Qwen only for a constrained discovery question. The trade-off is limited phrasing and subject coverage. A displayed topic lets the PM spot mistakes. A fresh read before responding costs an extra projection but catches stale decisions without a long database transaction. The fingerprint detects changes and does not authorize the user. Avoid a new agent framework, chat database or model dependency. A portable demo uses authored question choices so its behavior can be checked without inference.

## Lesson 17 · Keep the scale exercise reproducible

Use the existing adapters and a seeded generator with recurring account needs and hand-written scenarios. Repeated language and scripted growth are known limitations. The current clustering preview has a 100-record bound and the pilot uses content-specific replays. Preserve those tests and expose the larger collection as a separate evidence explorer. No new dependency, paid model, database migration or persistent queue write.

With 1,150 records, temporary SQLite tables per request make isolation simple and avoid cross-user cache invalidation. Both SQL engines run the tests. At larger scale, persist versioned imports, add incremental jobs and paginate the permitted subset server-side. A static file is only appropriate for fully fictional, deliberately exportable examples.

## Lesson 18 · Exact grouping before approximate retrieval

Preserve the original 100-record lesson. Batch existing MiniLM inference over distinct scoped excerpts. Each wording gets one vote during grouping. Reattach every record when counting customers and deals. A heap orders merges. Reuse sums of cross-group similarities to calculate averages after each merge. An import/export veto survives intermediate merges. Caption rules only run once membership is fixed.

On March 26, 75 distinct eligible sentences require 2,775 pair comparisons. Comparing 720 eligible rows directly would take 258,840. Exact grouping still needs quadratic storage, so this local method caps the number of distinct wordings at 512 and rejects larger inputs. At higher diversity use versioned pgvector neighbors and evaluate recall versus this exact baseline. No new dependency or migration. We deliberately avoid sending the corpus to an LLM.

The model run is optional. Scope and phrase checks protect replay. Clustering uses only the selected Friday's active submatrix. A fresh model run checks the PM view again after inference. A standalone file stores read-only synthetic results. There is no automatic transfer to decision memory.

## Lesson 19 · Grade real group membership

Compare full predictions on the same inputs. Use direct dictionary rules as a domain-aware baseline and retain both existing MiniLM thresholds. Exclude same-account pairs. Score omitted positives as misses and unrelated records joined inside a candidate as errors. Match groups to reference topics once using a small exact assignment that maximizes supported account credit. Keep a separate, explicit test of hypothetical feature misrouting. No model or rubric was changed based on the new scores. No additional runtime dependency.
