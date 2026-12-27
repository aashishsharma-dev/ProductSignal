"""Short-lived, local-only llama.cpp process. No TCP listener or cloud fallback."""
from contextlib import contextmanager
from pathlib import Path
from subprocess import DEVNULL, Popen, TimeoutExpired
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx

from .fixtures import ROOT

DIR = ROOT / ".tools" / "qwen"
SERVER = DIR / "build/bin/llama-server"
WEIGHTS = DIR / "model.gguf"
MODEL = "Qwen2.5-1.5B-Instruct-Q4_K_M"
MODEL_SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
RUNTIME_SHA = "6ff7ba3d9f8150735bae762bc3040cced6fd5a6de8997bf6af2fc840a3b27327"


class Unavailable(RuntimeError):
    pass


def installed():
    return SERVER.is_file() and WEIGHTS.is_file()


@contextmanager
def session():
    if not installed():
        raise Unavailable("Missing local model")
    with TemporaryDirectory(prefix="ps-", dir="/tmp") as tmp:
        socket = str(Path(tmp) / "llm.sock")
        cmd = [str(SERVER), "-m", str(WEIGHTS), "--alias", MODEL, "--host", socket,
               "--no-webui", "--no-slots", "--no-warmup", "--log-disable",
               "-t", "5", "-np", "1", "-c", "2048", "-ngl", "0"]
        process = Popen(cmd, stdout=DEVNULL, stderr=DEVNULL, stdin=DEVNULL, env={})
        try:
            transport = httpx.HTTPTransport(uds=socket)
            with httpx.Client(base_url="http://localhost", transport=transport,
                              timeout=25, trust_env=False) as client:
                deadline = monotonic() + 20
                while process.poll() is None and monotonic() < deadline:
                    try:
                        if client.get("/health", timeout=1).status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    sleep(.1)
                else:
                    raise Unavailable("Local startup failed")

                def complete(messages, schema):
                    response = client.post("/v1/chat/completions", json={
                        "model": MODEL, "messages": messages, "temperature": 0,
                        "seed": 42, "max_tokens": 110, "stream": False,
                        "response_format": {"type": "json_schema", "json_schema": {
                            "name": "intent", "strict": True, "schema": schema}},
                    })
                    response.raise_for_status()
                    body = response.json()
                    choice = body["choices"][0]
                    if choice["finish_reason"] != "stop":
                        raise ValueError("Incomplete response")
                    return choice["message"]["content"], body.get("usage", {}).get("total_tokens")

                yield complete
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except TimeoutExpired:
                    process.kill()
                    process.wait()
