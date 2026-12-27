#!/bin/bash
# Data persists in this checkout. The server runs only during this command.
set -euo pipefail
cd "$(dirname "$0")/.."
module=productsignal.review
if [[ "${1:-}" == "--api" ]]; then
  module=productsignal.api
  shift
elif [[ "${1:-}" == "--benchmark-vectors" ]]; then
  module=evaluation.vectors.run
  shift
fi
bin="${PG_BIN:-$PWD/.tools/pg16/bin}"
cluster="$PWD/.runtime/postgres"
if [[ ! -x "$bin/initdb" || ! -x .venv/bin/python ]]; then
  echo "See docs/setup.md for the local Python and PostgreSQL setup." >&2
  exit 1
fi
umask 077
mkdir -p .runtime
if [[ ! -f "$cluster/PG_VERSION" ]]; then
  "$bin/initdb" -D "$cluster" --no-locale -E UTF8 -U productsignal \
    --auth-local=trust --auth-host=reject >/dev/null
fi
if "$bin/pg_ctl" -D "$cluster" status >/dev/null 2>&1; then
  echo "The local database is in use. Stop the API with Control-C or run ./scripts/api.sh --fixture." >&2
  exit 1
fi
socket="$(mktemp -d /tmp/ps-review.XXXXXXXX)"
started=0
finish_review() {
  if [[ "$started" == 1 ]]; then
    "$bin/pg_ctl" -D "$cluster" -m fast -w stop >/dev/null
  fi
  rmdir "$socket"
}
trap finish_review EXIT
"$bin/pg_ctl" -D "$cluster" -l "$PWD/.runtime/server.log" \
  -o "-c listen_addresses='' -k $socket" -w start >/dev/null
started=1
env -i PATH="$PATH" HOME="$HOME" .venv/bin/python -m "$module" "$socket" "$@"
