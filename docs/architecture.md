# Architecture

## V1 at a glance

There are two ways to run ProductSignal. The [public walkthrough](https://aashishsharma-dev.github.io/ProductSignal/) and [interactive dashboard](https://aashishsharma-dev.github.io/ProductSignal/dashboard/) use recorded examples on GitHub Pages. The local FastAPI application supports editable decisions and optional inference. See [setup](setup.md).

The February pilot connects customer evidence to a weekly decision. The March dataset exercises larger-scale discovery separately. The sections below trace the implementation in build order.

## Initial weekly review

The review command starts private PostgreSQL, applies pending Alembic revisions, checks batch receipts and loads each new Friday in a transaction. It compares the latest two stored dates under one viewer's grants and displays new, edited, refreshed and missing records, incident transitions and deal changes. The server stops on exit. The SQLite lab still works with no installed packages. The FastAPI launcher uses the same startup import and serves one workbook signal. An explicit phrase rule identifies related requests. An optional local sentence encoder now provides a second candidate list for this known issue. Later lessons add automatic grouping, multi-source extraction and a writable PM review queue.

### Read path

`GET /api/signals/excel-export` → validate optional date → filter authorized requests for each of two dates → recognize format and delivery → recompute scoped exposure → check release guidance → return typed JSON. The server fixes the simulated viewer at startup. The browser cannot widen access with query parameters. PostgreSQL reads are repeatable and read-only within each request. SQLite is also available for replay. Local simulation does not authenticate users.

```mermaid
flowchart TD
  A["Catalog + two Fridays<br/>Prior decisions"] --> B["Validate keys and dates<br/>Reject conflicting copies"]
  B --> C[("Persistent PostgreSQL or SQLite lab")]
  C --> D["Viewer grants<br/>and reporting date"]
  D --> E["Selected records<br/>and deal totals"]
  D --> F["Weekly changes, incidents<br/>and dismissal checks"]
  E --> G["CLI and tests"]
  F --> G
  H["Development labels"] -. "test assertions only" .-> G
```

The command line simulates identity. Both a seller and a PM can see a record, so every use of the shared view includes a single viewer. The test database includes hidden evidence to catch accidental aggregation before filtering.

## Similarity comparison

```mermaid
flowchart TD
  A["Current grants and Friday"] --> B["Visible request text"]
  B --> C["Unchanged language rule"]
  B --> D["Local MiniLM + reference sentence"]
  D --> E["Cosine score and threshold"]
  C --> F["Scoped SQL for rule IDs"]
  E --> G["Scoped SQL for candidate IDs"]
  F --> H["Read-only comparison"]
  G --> H
  I["Frozen aggregate benchmark"] --> H
```

Only text reaches the model. A single CPU encoder loads lazily. Its reference vector stays in memory. Customer vectors exist for one call. The replay fallback is limited to known synthetic text fingerprints. A new unsupported input fails closed when the encoder is unavailable. The rules endpoint remains usable. No account-level benchmark data goes into the shared scorecard.

## Hybrid experiment

```mermaid
flowchart LR
  A[Authorized requests] --> B[Phrase rule]
  A --> C[MiniLM score]
  B --> D{Either hit?}
  C --> D
  D -->|No| E[Skip]
  D -->|Yes| F[Intent checks]
  F --> G[Include]
  F --> H[Review or exclude]
  G --> I[SQL distinct deals]
  I --> J[Experimental exposure]
```

`GET /api/signals/excel-export/hybrid` returns the two original methods, their union and the included subset under one database snapshot. A separate `POST /api/signals/excel-export/preview` scores up to 400 characters of fictional text in memory at 0.42. It never reads customer records or stores text. Replay supports known demo inputs. Custom text requires the live encoder. The page displays reasons and renders plain text. See [Lesson 5](lesson-05.md).

## Structured review experiment

```mermaid
flowchart TD
  A[Authorized Lesson 5 decision] --> B{Review?}
  B -->|No| C[Keep decision]
  B -->|Yes| D[Pass request text only to local Qwen]
  D --> E{Valid category and supported quote?}
  E -->|No or timeout| F[Keep in review]
  E -->|Yes| G{Cautious policy passes?}
  G -->|No| F
  G -->|Yes| H[Include or exclude]
  H --> I[Scoped SQL totals for included IDs]
  C --> I
```

[Lesson 6](lesson-06.md) adds a read-only snapshot experiment and a database-free preview. The UI displays three synthetic evaluations from a separate post-grading artifact. The LLM cannot select a viewer or execute tools. The live weekly endpoint remains rule-based.

## Proposed end-to-end design

```mermaid
flowchart TD
  A["Synthetic CRM, notes and support"] --> B["Validate incoming batch<br/>Find new or materially changed records"]
  B --> C["Normalize accounts and sources<br/>Keep history and stable IDs"]
  C --> DB[("PostgreSQL<br/>Snapshots, evidence and decisions")]
  DB --> D["Resolve current grants<br/>Filter both reporting dates"]
  D --> E["Extract issues and group related language<br/>Rules first, optional local model"]
  E --> F["Classify against approved guidance"]
  KB["Approved documents<br/>Release and availability dates"] --> F
  F --> G["SQL impact and change metrics<br/>Distinct deals and accounts"]
  G --> H["Check prior decisions<br/>Suppress unchanged dismissals"]
  H --> I{"Act, wait or review?"}
  I -->|Act| J["Draft action with citations"]
  I -->|Review| K["Queue the conflict with evidence"]
  I -->|Wait| L["Record the reason to wait"]
  J --> M["Validate sources, claims and amounts"]
  K --> M
  L --> M
  M --> N["Weekly briefing and review queue"]
  N --> O["PM accepts, edits, dismisses or assigns"]
  O --> P["Append decision and evidence version"]
  P --> DB
```

## Boundaries and failure behavior

1. **Ingestion.** A snapshot is what was known by a Friday. Use source IDs and normalized business fields to compare versions. A sync timestamp alone is immaterial. Reject ambiguous ownership and conflicting copies. Commit a batch and its progress marker together so retries cannot publish a partial week.
2. **Authorization.** Scope both weeks before comparing. For portfolio trends, recompute both sides under current grants. A model can neither choose a viewer nor broaden a retrieval filter. Only approved, effective documentation is eligible. A draft about Excel cannot prove availability.
3. **Interpretation.** Start with simple explicit rules. Optionally ask a local model for a bounded category, proposed grouping, uncertainty and evidence IDs. Treat instructions inside source text as untrusted. The model cannot run SQL or change records. A malformed answer or unavailable provider goes to explicit fallback or human review.
4. **Decision.** Code computes totals and checks prior disposition. A material change reopens consideration. A new outage after customer confirmation reopens a service issue. An unresolved contradiction requires review. Preserve a reason to wait without generating a redundant assignment.
5. **Presentation and feedback.** Recheck authorization, time, amounts and evidence support before rendering. Withhold unsupported statements. Recheck evidence versions on review and store one decision per retry key. Record run version, rejection reason, duration and counts without customer prose. Evaluation joins predictions and labels only after prediction.

FastAPI exposes these read paths and the practice box in one local process. No service bus, scheduler, autonomous external actions or additional agents are needed for the review.

## Lesson 7 · Stored candidate search

```mermaid
flowchart LR
  A[Imported Fridays] --> B[Apply current grants]
  B --> C{Matching account, text and model?}
  C -->|Missing| D[Local MiniLM]
  D --> E[(PostgreSQL with pgvector)]
  C -->|Present| E
  F[Three approved search topics] --> E
  G[Date and permitted records] --> H[Exact cosine ranking]
  E --> H
  H --> I[Candidate IDs and distinct deal exposure]
  H --> J[Hybrid rule and optional Qwen]
```

The PostgreSQL API prepares missing vectors for its selected viewer after startup sync. Reads use the current grants and recompute the text fingerprint. An incomplete store produces HTTP 503 on the dedicated vector route. Hybrid and reasoning paths fall back to the original full scoped calculation or exact synthetic replay. The hybrid classroom examples still run separately. Lesson 4 remains the Python control. The active weekly recommendation remains rule-based.

## Lesson 8 · Query-free grouping

```mermaid
flowchart LR
    W[Weekly requests] --> G[Apply account grants and date]
    X[Optional synthetic requests] --> G
    G --> V[Stored MiniLM vectors]
    V --> P[pgvector request pairs]
    P --> C[Complete-link groups]
    C --> M[Distinct accounts and deals]
    V --> S[Three saved searches]
    S --> A[Compare overlap and check Excel intent]
    M --> A
    A --> D[Read-only discovery view]
```

Only request similarities enter grouping. The three query comparisons annotate coverage separately. SQLite replays exact text scores. See [Lesson 8](lesson-08.md) for the trace and limits.

## Lesson 9 · Source adapters and evidence history

```mermaid
flowchart LR
    A[Calls and ideas / JSON] --> D[Source adapters]
    B[Cases and mail / JSONL] --> D
    C[CRM and success / CSV] --> D
    D --> E[Validate fields and resolve account IDs]
    E --> F[Atomic insert of item and versions]
    F --> G[(PostgreSQL or SQLite)]
    G --> H[Current grants and UTC cutoff]
    H --> I[Latest evidence with history]
    I --> J[Read-only FastAPI inbox]
    I --> K[Optional Lesson 8 comparison]
    K --> J
```

The API launcher imports the local files into PostgreSQL once per startup. SQLite fixture requests rebuild an isolated copy. The read endpoint accepts a date only. Scoring uses authorized current text. See [the walkthrough](lesson-09.md).

## Lesson 10 · Intent extraction

```mermaid
flowchart LR
    A[Scoped current revision] --> B[Numbered excerpts]
    A --> C[Whole record comparison]
    B --> D[Rules]
    B --> E[Local Qwen or replay]
    E --> F[Validate keys and check intent]
    D --> G[Decision trace]
    F --> G
    F --> H[Eligible exact quotes]
    H --> I[MiniLM comparison]
    C --> J[Review groups and evidence]
    I --> J
```

`GET /api/extraction` returns the saved comparison for an optional UTC cutoff. `POST /api/extraction/live` rereads one permitted record by source and ID with the same cutoff and uses the existing local llama.cpp session lock. It writes no decisions. See [Lesson 10](lesson-10.md).

## Lesson 11 · Rebuilding the review queue

```mermaid
flowchart TD
    A[Current account grants and cutoff] --> B[Latest visible feedback]
    B --> C[Replay extraction and group excerpts]
    C --> D[Apply corrections and count distinct accounts]
    E[(Review events)] -->|Latest allowed state| D
    D --> F{Decided and evidence changed?}
    F -->|Yes| G[Show reopened with the difference]
    F -->|No| H[Keep current status]
    G --> I[PM review queue]
    H --> I
    I -->|Action and reason| J[Recheck scope, version and request ID]
    J -->|One valid new decision| E
```

`GET /api/review` reconstructs the dated queue without creating events. `POST /api/review` saves one PM command and returns the refreshed queue in a transaction. PostgreSQL serializes saves with a transaction lock. SQLite uses a separate local file with an immediate write transaction. An older view of a topic becomes read-only once a later decision exists. The [walkthrough](lesson-11.md) follows one topic across three weeks.

## Lesson 12 · Weekly executive briefing

```mermaid
flowchart TD
    A[Selected cutoff and current PM grants] --> B[Read current and prior review queues]
    B --> C[Verify exact excerpts and PM decisions]
    C --> D[Compare accounts and evidence sets]
    C --> E[Match open CRM deals by account and opportunity ID]
    D --> F[Ordered facts and review steps]
    E --> F
    F --> G[Facts only]
    F --> H[Eligible excerpts and approved topic descriptions]
    H --> I[Saved outputs or local Qwen]
    I --> J[Validate each draft and agenda line]
    J -->|Accepted| K[Briefing with source links]
    J -->|Unavailable or invalid| L[Use review step]
    L --> K
    G --> K
```

The PM endpoint reads both weeks under the same grants. Live generation releases the database transaction and uses the existing single local llama.cpp session lock. A second read checks for stale input before returning the result. A conflicting update produces HTTP 409. Report reads and generation create no decisions. [Lesson 12](lesson-12.md) describes the verification path.

## Lesson 13 · Product knowledge

```mermaid
flowchart TD
    A[Briefing topic or custom question] --> B[Weekly cutoff]
    B --> C[Visible feedback for the PM]
    B --> D[Published and effective customer guidance]
    D --> E[MiniLM cosine and word overlap]
    E --> F[Top three passages]
    F --> G{Unique matching subject and field?}
    G -->|No| H[Withhold claim for review]
    G -->|Yes| I[Qwen or recorded structured reply]
    I --> J{Matching citation and exact statement?}
    J -->|Yes| K[Quoted response and optional follow-up]
    J -->|No| L[Verified direct excerpt]
    C --> M[Product knowledge view]
    H --> M
    K --> M
    L --> M
```

`GET /api/knowledge` accepts a preset topic and cutoff. `POST /api/knowledge` accepts an optional short question and live generation flag. Both use the server's simulated PM identity. The displayed feedback context is excluded from the Qwen prompt. Live generation releases the transaction before inference and checks the result against a refreshed evidence packet. No new review events or CRM writes.

## Lesson 14 · Unified dashboard

```mermaid
flowchart TD
    UI[Dashboard date] --> API[GET /api/dashboard]
    API --> Session[Server selects PM and opens read session]
    Session --> Q[Visible feedback and decisions for two cutoffs]
    Q --> B[Briefing facts and checked suggestions]
    B --> Totals[Group sizes, source counts and distinct deals]
    B --> Topic[Curated question for eligible groups]
    Session --> KB[Approved passages in effect]
    KB --> Topic
    Topic --> Result[One dated dashboard response]
    Totals --> Result
    Result --> UI
    UI --> Review[Separate dated review workflow]
```

The PM home and `/dashboard` share a single HTML page. The full review, briefing and knowledge pages preserve the cutoff. Seller home and `/weekly` retain the Excel lesson. No new write endpoint. A generated, read-only [portfolio demo](dashboard/index.html) embeds only the three disposable synthetic reviews.

## Lesson 15 · AI evaluation dashboard

```mermaid
flowchart LR
    A[Saved outputs and fixed inputs] --> B[Replay and verify decisions]
    B --> C[Offline grading]
    D[Expected labels] --> C
    C --> E[Versioned synthetic report]
    E --> F[Check fingerprint and PM grants]
    F --> G[GET /api/evaluation]
    G --> H[Evaluation workspace]
    E --> I[Standalone dashboard]
```

The endpoint never runs a model or accepts viewer, threshold or score overrides. A repeatable read verifies the comparison scope. The UI can switch between recorded policies, datasets and clustering thresholds without changing the operating application. The local dashboard keeps its review date on return. A standalone file embeds both experiences.

## Lesson 16 · Conversational product assistant

```mermaid
flowchart TD
    A[Question, date, version, optional topic] --> B[PM identity and current grants]
    B --> C[Build dated dashboard view]
    C --> D{Version current?}
    D -->|No| X[Clear conversation and reload]
    D -->|Yes| E[Rules and optional MiniLM question matching]
    E --> F[Evidence, review history or unique open deals]
    E --> G[Mapped question and approved dated passage]
    E --> H[Eligible excerpts and optional local Qwen draft]
    H --> I[Check source, language and topic]
    E --> J[Ask for clarification or decline]
    I --> K[Check fresh view against version]
    F --> K
    G --> K
    J --> K
    K -->|Changed| X
    K -->|Current| L[Answer with numbered source details]
```

GET /api/assistant returns the dated menu, version and example. POST /api/assistant accepts a bounded question, date, version, topic and live-generation switch. The server owns the identity and supplies all facts. No transaction waits on Qwen. The browser holds the conversation in memory and uses text nodes for untrusted content. A portable build embeds answers from the same functions on an isolated simulated queue. Evaluation labels stay outside routing and generation.

## Lesson 17 · Isolated enterprise source history

```mermaid
flowchart LR
    A[Seed and fictional histories] --> B[CSV, JSON and JSON Lines]
    B --> C[Existing adapters and CRM note reader]
    C --> D[Temporary SQL tables with account and deal checks]
    E[Current PM scope and simulated grants] --> F[Authorized Friday view]
    D --> F
    G[Approved effective documents] --> F
    F --> H[Enterprise explorer and API]
    F --> I[Scoped standalone demo]
    F --> J[Weekly reconciliation CSV]
```

The live route reads the current PM grants first. A mismatch with the pilot role blocks access to the fixed demonstration mapping. Each request uses an isolated in-memory SQLite store. A separate test run exercises the SQL in temporary PostgreSQL tables. No data is appended to the review queue or model replay files. The offline file contains all twelve PM-visible weeks and reconstructs the selected date locally. An offline file cannot enforce a later permission change.

## Enterprise signal discovery

```mermaid
flowchart TD
    A[PM grants and reporting Friday] --> B[Scoped feedback and case states]
    B --> C[One eligible excerpt per record]
    C --> D[Distinct wordings]
    D --> E[Local MiniLM on demand]
    D --> F[Verified recorded similarities]
    E --> G[Cosine matrix for selected date]
    F --> G
    G --> H[Average linkage with direction checks]
    H --> I[Restore record IDs and account links]
    I --> J[Three accounts and two phrasings]
    A --> K[Dated opportunity stages and cents]
    K --> L[Distinct open deals]
    J --> L
    C --> M[Exclusions with reasons]
    J --> M
    L --> N[Read-only candidates and evidence]
    M --> N
```

`GET /api/enterprise/discovery?as_of=2027-03-26` rebuilds the clusters from authorized wordings and recorded cosines. `POST /api/enterprise/discovery/live` with the local discovery header and a JSON date runs the installed model on the selected view. The API rechecks scope and data before returning. No review transaction stays open during inference. A missing, incompatible or changed recording fails closed on replay. Both paths reuse the enterprise data explorer. The static HTML carries prepared PM snapshots for all Fridays, so it is only suitable for the fictional demo.

## Read-only discovery evaluation

```mermaid
flowchart LR
    A[Authorized March snapshot] --> C[Frozen prediction pass]
    B[120 new messages] --> C
    C --> D[Groups from three methods]
    D --> E[Offline grader]
    F[Separate reference files] --> E
    E --> G[Versioned quality report]
    G --> H[Check current PM and snapshot]
    H --> I[Signal quality and JSON export]
```

The discovery endpoints never load the grade files. The evaluation screen reads the recorded synthetic report via `GET /api/evaluation/quality`. Its digest protects against accidental drift. The method does not authenticate users. The dashboard has no write action into the PM queue.
