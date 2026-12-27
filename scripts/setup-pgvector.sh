#!/bin/bash
# Build against only the PostgreSQL installation in this checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
pg="$PWD/.tools/pg16/bin/pg_config"
if [[ ! -x "$pg" || ! -f "$("$pg" --pgxs)" ]]; then
  echo "Install the project-local PostgreSQL build first. See docs/setup.md." >&2
  exit 1
fi
[[ "$("$pg" --pkglibdir)" == "$PWD/.tools/pg16/"* ]] || exit 1
mkdir -p .runtime
archive="$PWD/.runtime/pgvector-1.0.0.tar.gz"
if [[ ! -f "$archive" ]]; then
  curl --proto '=https' --retry 2 -fsSL https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v1.0.0 -o "$archive"
fi
echo "4c51677b5620bce4544f06b34e354805ce05662be58927ae6119ce54c4d15952  $archive" | shasum -a 256 -c -
build="$(mktemp -d "$PWD/.runtime/pgvector.XXXXXXXX")"
trap 'rm -rf "$build"' EXIT
tar -xzf "$archive" -C "$build"
cd "$build/pgvector-1.0.0"
make -s -j 4 PG_CONFIG="$pg"
make -s install PG_CONFIG="$pg"
echo "pgvector 1.0.0 installed for $("$pg" --version)"
