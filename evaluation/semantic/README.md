# Single-feature retrieval benchmark

The two splits are synthetic, text-only requests with disjoint phrasing. IDs exist for grading only. Read protocol.json for the decision boundary and tie-break rule. Before model scoring, the input files, independent answer files and protocol were fingerprinted in frozen.sha256. One author designed the cases and labels from the brief. This is a held-out split for threshold selection, without independent human adjudication.

Run `.venv/bin/python -m evaluation.semantic.run` from the repository root with the optional model installed. Compare the output with first-run.json. Each method receives only text. On held-out cases, decisions are made before labels are read. Timings vary. Repeated runs check regressions. The original examples have now been examined, so future tuning requires a new blind set for independent evaluation.

The app consumes the aggregate scorecard and synthetic replay scores in productsignal/semantic_reference.json. It does not load evaluation labels. Rebuilding this file with `.venv/bin/python -m evaluation.semantic.replay` uses the saved aggregate metrics, public practice examples and synthetic inputs from the two authorized demo scopes. Never use this fixture export with private data.
