#!/bin/bash
# A private, temporary Unix socket. No network listener or existing database.
set -euo pipefail
cd "$(dirname "$0")/.."
bin="${PG_BIN:-$PWD/.tools/pg16/bin}"
if [[ ! -x "$bin/initdb" ]]; then
  echo "PostgreSQL tools missing. See docs/setup.md or set PG_BIN." >&2
  exit 1
fi
umask 077
scratch="$(mktemp -d /tmp/productsignal.XXXXXXXX)"
cluster="$scratch/data"
cleanup_cluster() {
  if [[ -f "$cluster/postmaster.pid" ]]; then
    "$bin/pg_ctl" -D "$cluster" -m fast -w stop >/dev/null || return 1
  fi
  rm -rf -- "$scratch"
}
trap cleanup_cluster EXIT
"$bin/initdb" --no-locale -E UTF8 -D "$cluster" --auth-local=trust --auth-host=reject -U fixture >/dev/null
"$bin/pg_ctl" -D "$cluster" -l "$scratch/postgres.log" \
  -o "-c listen_addresses='' -k $scratch" -w start >/dev/null || { cat "$scratch/postgres.log"; exit 1; }
"$bin/postgres" --version
"$bin/createdb" -h "$scratch" -U fixture fixture_lab
env -i PATH="$PATH" HOME="$HOME" PS_TEST_SOCKET="$scratch" .venv/bin/python -m pytest -q "$@"
