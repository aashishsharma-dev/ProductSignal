#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m pip install -r requirements-embeddings.txt
.venv/bin/python - <<'PY'
from hashlib import sha256
from subprocess import run
from tempfile import TemporaryDirectory
from pathlib import Path
from productsignal.embeddings import FOLDER, MODEL, REVISION, HASHES, local_encoder
FOLDER.mkdir(parents=True, exist_ok=True)
with TemporaryDirectory(dir=FOLDER) as tmp:
    for name, expected in HASHES.items():
        dst = FOLDER / name
        if dst.is_file() and sha256(dst.read_bytes()).hexdigest() == expected:
            continue
        resource = "onnx/model.onnx" if name == "model.onnx" else name
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{resource}"
        download = Path(tmp) / name
        run(["curl", "--proto", "=https", "--retry", "2", "-fsSL", url, "-o", download], check=True)
        if sha256(download.read_bytes()).hexdigest() != expected:
            raise SystemExit(f"Integrity check failed for {name}")
        download.replace(dst)
print("Verified local encoder with", len(local_encoder().target), "dimensions.")
PY
