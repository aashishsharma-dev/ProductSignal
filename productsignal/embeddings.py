"""A local sentence encoder. Only the optional setup script downloads files."""
from functools import lru_cache
from hashlib import sha256
from math import isfinite
from threading import Lock

from .fixtures import ROOT

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
TARGET = "Download or receive a report as a native Microsoft Excel workbook (.xlsx), with separate worksheets."
PRACTICE = [
    "Our team wants the weekly sales results saved directly to an .xlsx file.",
    "We need to import Excel workbooks when onboarding new suppliers.",
    "An Excel download is no longer necessary. We use the API.",
    "Schedule a daily alert when a support ticket is overdue.",
]
AMBIGUOUS_EXAMPLE = "Could we download the report as an Excel workbook or a PDF?"
FOLDER = ROOT / ".tools" / "minilm"
HASHES = {
    "model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}


def cosine(a, b):
    # encode() already scaled each vector to length one.
    value = float(a @ b)
    if not isfinite(value):
        raise ValueError("Non-finite cosine")
    return round(max(-1.0, min(1.0, value)), 6)


class MiniLM:
    def __init__(self):
        import openvino as ov
        from tokenizers import Tokenizer

        for file, expected in HASHES.items():
            if sha256((FOLDER / file).read_bytes()).hexdigest() != expected:
                raise ValueError("Unexpected embedding asset")
        self.tokenizer = Tokenizer.from_file(str(FOLDER / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        self.model = ov.Core().compile_model(str(FOLDER / "model.onnx"), "CPU", {
            "INFERENCE_NUM_THREADS": 3, "INFERENCE_PRECISION_HINT": "f32",
        })
        self.lock = Lock()
        self.target = self.encode([TARGET])[0]

    def encode(self, texts):
        import numpy as np

        if not texts:
            return np.empty((0, 384), dtype=np.float32)
        with self.lock:
            tokens = self.tokenizer.encode_batch(texts)
            mask = np.array([t.attention_mask for t in tokens], dtype=np.int64)
            hidden = self.model({
                "input_ids": np.array([t.ids for t in tokens], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.array([t.type_ids for t in tokens], dtype=np.int64),
            })[0]
            # One sentence vector = mean of the non-padding token vectors.
            weights = mask[:, :, None].astype(np.float32)
            vectors = (hidden * weights).sum(axis=1) / weights.sum(axis=1)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            if not np.isfinite(norms).all() or (norms <= 0).any():
                raise ValueError("Invalid sentence vector")
            return vectors / norms

    def scores(self, texts):
        return [cosine(row, self.target) for row in self.encode(texts)]


@lru_cache(maxsize=1)
def local_encoder():
    return MiniLM()
