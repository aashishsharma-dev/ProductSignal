#!/bin/bash
# Restore the tested Intel Mac runtime into this checkout only.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -sm)" != "Darwin x86_64" ]]; then
  echo "The pinned runtime needs an Intel Mac. Use the saved lesson on other platforms." >&2
  exit 1
fi
.venv/bin/python - <<'PY'
from hashlib import file_digest
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from productsignal.qwen import DIR, MODEL_SHA, RUNTIME_SHA, WEIGHTS, session

DIR.mkdir(parents=True, exist_ok=True)
def matches(file, digest):
    if not file.is_file():
        return False
    with file.open("rb") as f:
        return file_digest(f, "sha256").hexdigest() == digest

with TemporaryDirectory(dir=DIR) as tmp:
    def get(name, url, digest):
        path = Path(tmp) / name
        run(["curl", "--proto", "=https", "--retry", "2", "-fsSL", url, "-o", path], check=True)
        if not matches(path, digest):
            raise SystemExit(f"Unexpected checksum for {name}")
        return path
    runtime = get("runtime.zip",
        "https://github.com/ggml-org/llama.cpp/releases/download/b6500/llama-b6500-bin-macos-x64.zip",
        RUNTIME_SHA)
    run(["unzip", "-oq", runtime, "build/bin/llama-server", "build/bin/*.dylib",
         "build/bin/LICENSE*", "-d", DIR], check=True)
    if not matches(WEIGHTS, MODEL_SHA):
        get("model.gguf", "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf",
            MODEL_SHA).replace(WEIGHTS)
with session():
    print("Local model ready")
PY
