# Reproduce the review experiment

The three groups each contain 24 fictional messages. Original reuses the frozen Lesson 5 B inputs. Challenge uses N messages written after the standard prompt and checks were frozen. The optional cautious policy was designed after inspecting those two groups. Audit uses A messages written after both policies were frozen. Each set has a separate answer file. Labels identify active outbound demand, with no independent human adjudication. A review remains a miss for automatic recall when the label is positive.

From the repository root, regrade saved outputs with no models installed.

```bash
.venv/bin/python -m evaluation.reasoning.compare
.venv/bin/python -m pytest -q tests/test_reasoning.py
```

For fresh local inference, follow [setup](../../docs/setup.md). Run the following to compare structured answers and decisions without overwriting the saved results. Batch latencies vary.

```bash
.venv/bin/python - <<'PY'
from evaluation.reasoning.run import BASE, read, run
from evaluation.reasoning.compare import AUDIT, audit
saved = read(BASE / "first-run.json")["records"]
saved["audit"] = read(AUDIT / "first-run.json")["records"]
repeat = run()["records"]
repeat["audit"] = audit()["records"]
for group, rows in saved.items():
    changes = [a["id"] for a,b in zip(rows,repeat[group],strict=True)
               if (a["after"],a["answer"]) != (b["after"],b["answer"])]
    print(group, changes)
PY
```

The run checks model and policy fingerprints, scores each set before grading, then compares the original baseline to Lesson 5. Both decision policies reuse the same Qwen response. The offline reader consumes a derived, post-grading display file. Keep this report limited to synthetic evaluation cases. A changed policy needs a versioned run and new independent examples. Preserve the saved predictions and fingerprints.
