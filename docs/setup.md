# Local setup

To explore the product without installing anything, use the [public demo](https://aashishsharma-dev.github.io/ProductSignal/). The steps below are for development on macOS. Run them from the repository root in Bash.

## SQLite and recorded examples

Use Python 3.11 or newer. The recorded examples run without the optional model weights.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
./scripts/api.sh --fixture
```

Open the [dashboard](http://127.0.0.1:8012/dashboard) or [learning lab](http://127.0.0.1:8012/). Stop the process with Control-C before switching launchers. A local demo role simulates access. A fresh queue starts with no decisions. See [the review rehearsal](lesson-11.md). The raw API schema is available at `/openapi.json`. Swagger at `/docs` uses CDN assets.

## Optional MiniLM

Run `./scripts/setup-embeddings.sh` in the checkout to install the optional CPU dependencies and verify pinned [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) files in `.tools/minilm`. Allow about 91 MB for the model files. Restart the app to test [live comparisons](http://127.0.0.1:8012/enterprise/discovery). Use `.venv/bin/python -m evaluation.quality.build --live` to verify recorded membership.

## Optional PostgreSQL and pgvector

Use `./scripts/api.sh` with PostgreSQL 16 and the vector extension configured. It uses private Unix sockets and persists its checkout-specific database under `.runtime/postgres`. The separate `./scripts/test-postgres.sh` launches an isolated test cluster. Run a single server at a time.

If PostgreSQL 16 already exists with pgvector installed for that exact build, set `PG_BIN` to its bin directory for one invocation. For example, with the [Homebrew package](https://formulae.brew.sh/formula/postgresql@16), run `PG_BIN="$(brew --prefix postgresql@16)/bin" ./scripts/test-postgres.sh`. No background service is necessary.

To reproduce the project-only build on this Intel Mac, run `xcode-select -p` first. If missing, run `xcode-select --install` and finish the Apple installer. Run this block in a fresh checkout with no existing `.tools/pg16` directory. The [PostgreSQL source](https://www.postgresql.org/ftp/source/v16.16/) is checked against its published SHA-256 digest. The minimal local test build omits optional ICU, readline and zlib support.

```bash
(
  set -eu
  prefix="$PWD/.tools/pg16"
  test ! -e "$prefix"
  build="$(mktemp -d)"
  cd "$build"
  curl -fSLO https://ftp.postgresql.org/pub/source/v16.16/postgresql-16.16.tar.bz2
  echo '9d5cd8633043b75740d5d59749c6b7365e6aeb53c47098b1a5e80bb18f87881a  postgresql-16.16.tar.bz2' | shasum -a 256 -c -
  tar -xjf postgresql-16.16.tar.bz2
  cd postgresql-16.16
  ./configure --prefix="$prefix" --without-icu --without-readline --without-zlib CFLAGS=-O1
  make -j 4
  make install
)
./scripts/setup-pgvector.sh
./scripts/test-postgres.sh
```

The [source build instructions](https://www.postgresql.org/docs/16/install-make.html) explain the private installation prefix. Docker and Node.js require no setup for this phase. There are no hosted resources, model credentials, external jobs or CRM connections.

## Vector storage on an Intel Mac

PostgreSQL migrations now require the vector extension. The project setup script verifies a pinned source archive and builds [pgvector](https://github.com/pgvector/pgvector/tree/v1.0.0) with the local pg_config. No system installation or administrator rights are required. In a new checkout, complete the PostgreSQL build above, then run `./scripts/setup-embeddings.sh` and `./scripts/api.sh`. The app fills the new tables on startup for the selected viewer. A prepared store can rank saved topics without MiniLM, while fresh text and live comparisons require the encoder.

SQLite fixture mode continues to support the earlier lessons. The dedicated vector endpoint requires PostgreSQL and returns 503 if coverage is incomplete. The public demo provides recorded examples.

## Optional local Qwen on an Intel Mac

Saved comparisons work without a model. With the project virtual environment and base dependencies installed, run these commands from the repository root for new live text.

```bash
./scripts/setup-embeddings.sh
./scripts/setup-reasoning.sh
./scripts/api.sh --fixture
```

Use the default `./scripts/api.sh` instead of the last command if local PostgreSQL is configured. Keep that Terminal window open. Open [Lesson 6](http://127.0.0.1:8012/reasoning). Do not start a second server on the same port. The Qwen script downloads the pinned llama.cpp b6500 Intel Mac runtime and Qwen2.5 1.5B Instruct Q4_K_M weights, verifies SHA-256 and starts a private test session. Reserve about 1.2 GB for the optional files. They live in ignored `.tools/qwen` and are absent from the source archive. No hosted AI account is required.
