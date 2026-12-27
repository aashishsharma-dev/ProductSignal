# ProductSignal

**Three customers want to download reports in Excel. Would your product team know?**

One asks on a sales call. Another opens a support ticket. A third tells their customer success manager. Each team sees one request. ProductSignal connects the three, checks the product documentation and brings the question to the weekly product review.

**[Try the interactive demo](https://aashishsharma-dev.github.io/ProductSignal/)** · [Explore the dashboard](https://aashishsharma-dev.github.io/ProductSignal/dashboard/) · [See where AI made mistakes](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#quality)

[![Three customer quotes from a sales call, a support ticket and a customer success note point to one request for Excel downloads.](docs/preview.png)](https://aashishsharma-dev.github.io/ProductSignal/)

## Try it in one minute

1. **Read the three requests.** Select a quote to see its source. Three notes from a single customer would still count as one customer.
2. **Check the product docs.** The release note confirms that customers can download CSV and PDF files. They cannot get a native Excel workbook.
3. **Read the weekly brief.** The PM can ask what customers do with the report after downloading it. Sales can explain the options available today.

The public demo runs in your browser with fictional Meridian Systems data and recorded model results. No login, installation or API key is required. It cannot change a CRM or save review decisions.

## What ProductSignal does

| Product question | How to check it |
|---|---|
| How many customers share this problem? | [Read the evidence](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#exports) behind a group of related requests. |
| How much open pipeline is associated with it? | [Inspect the linked deals](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#pipeline). Two themes link to the same $850,000 opportunity. The total counts it once. Associated pipeline does not predict revenue. |
| Does the capability already exist? | [Check approved guidance](https://aashishsharma-dev.github.io/ProductSignal/demo/) and follow a dated citation. |
| What should the team investigate next? | [Open the weekly briefing](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#briefing) or [ask a follow-up](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#assistant). |

The **weekly review** follows a small pilot with three reporting dates and a simulated decision history. In the local app, a PM can correct, dismiss, assign or accept a recommendation. A change in the evidence can bring a dismissed request back.

The separate **[enterprise discovery example](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#discovery)** covers 12 weeks. The simulated PM has access to 1,082 feedback records across 96 of 100 accounts. MiniLM and deterministic checks surfaced 12 candidate themes. These groups are for investigation and have no automatic path into the pilot’s decision history.

## Where AI helped and where it failed

I compared a keyword dictionary and two MiniLM configurations on the same 120 new synthetic messages. The test asks whether two records from different customers describe the same need. F1 balances how often proposed links are right with how many expected links were found.

| Method | Pair precision | Pair recall | Pair F1 |
|---|---:|---:|---:|
| Keyword rules | 77.7% | 45.7% | **57.5%** |
| MiniLM | 77.7% | 41.5% | 54.1% |
| MiniLM with stricter grouping | 86.3% | 18.8% | 30.9% |

The dictionary scored highest overall. MiniLM connected all eight requests for a new approval webhook that the dictionary missed. Both methods grouped an Excel import with an export. That failure is why reviewers can inspect the original wording.

The reference labels were written by one author. This comparison describes a synthetic test, and the larger March dataset was used during development. [Inspect the errors](https://aashishsharma-dev.github.io/ProductSignal/dashboard/#quality) · [Read the evaluation method](docs/lesson-19.md)

## How it works

- **Ingest and scope.** Python normalizes six types of synthetic customer feedback. SQL applies account permissions and reporting dates before analysis.
- **Interpret.** Rules and MiniLM embeddings identify related wording. Optional local Qwen inference supports structured interpretation and briefing suggestions. Retrieval uses approved, dated product documents.
- **Count and review.** Code counts distinct accounts and opportunity IDs. The local review queue stores decisions and their evidence. The UI uses HTML, CSS and JavaScript served by FastAPI.
- **Run locally or replay.** SQLite and recorded outputs support the basic walkthrough. PostgreSQL, pgvector, Alembic and SQLAlchemy support the local database path. The expanded discovery experiment uses exact in-memory comparisons of distinct excerpts.

[Architecture](docs/architecture.md) · [Data model](docs/data-model.md) · [Engineering decisions](docs/engineering-decisions.md) · [Synthetic data](data/enterprise/README.md)

## Run the local app

Use Python 3.11+ and Bash. The commands below start the SQLite version without downloading models.

```bash
git clone https://github.com/aashishsharma-dev/ProductSignal.git
cd ProductSignal
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
./scripts/api.sh --fixture
```

Open the [local dashboard](http://127.0.0.1:8012/dashboard). A fresh local queue starts without the example decisions that the public demo replays. [Mac setup](docs/setup.md) covers optional databases and model downloads.

### Verify the results

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m evaluation.quality.build
.venv/bin/python -m evaluation.dashboard.demo
```

The last command regenerates the portable dashboard from synthetic fixtures and a disposable review queue. [GitHub Pages](https://aashishsharma-dev.github.io/ProductSignal/) serves the static files under `docs/`. Run `./scripts/test-postgres.sh` with the PostgreSQL and pgvector prerequisites for database checks.

## Scope

ProductSignal is a portfolio prototype. The demo uses simulated permissions and fictional data. It has no live CRM connectors or production sign-in. Keep the development server local and use synthetic data only. The public repository includes the synthetic source fixtures for reproducibility. Model weights, private databases, secrets and local review history are excluded.
