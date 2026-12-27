#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "${1:-}" == "--fixture" ]]; then
  shift
  exec .venv/bin/python -m productsignal.api "$@"
fi
exec ./scripts/review.sh --api "$@"
