# Evaluation plan

## What has been checked

The offline database suite passed 96 tests and skipped nine PostgreSQL-only checks. The PostgreSQL run passed all 105 tests with local assets installed. Seven cover embedding behavior, benchmark integrity, scope and the comparison endpoint. The 27 new checks cover workbook language, ambiguous negatives, exposure, visibility, missing guidance and HTTP behavior. Shared HTTP tests use an in-memory app. Domain checks run against both engines. A separate live HTTP smoke test exercised PostgreSQL, both reporting dates and the walkthrough.

P02 matched all three record IDs, KB-12, the expected action and exact amounts. The January 15 PM sees three accounts and $320,000 associated open. Seller-1 sees one and $120,000. Adding another note about the same deal keeps the value unchanged. The original checks for database integrity, permissions, reviewer history, replay and transaction rollback remain in place.

The [inputs](../evaluation/dev/inputs.json) and [answers](../evaluation/dev/labels.json) were written separately from the calculation code using the ten requested scenarios. Each answer includes an action, rationale and expected evidence. These are authored development expectations with no second human adjudication. The [target report](../evaluation/dev/expected-briefing.md) is a manual reference.

**Scope of results** — One explicit workbook rule selects IDs. SQL computes exposure. Given structured events, code checks incident states. The tests verify references against visible sources and check expected amounts. The first model assessment covers one known need. General grouping accuracy, support for generated claims, suppression in a live queue and end-to-end leakage remain unmeasured. The [RevenueOS benchmark](https://github.com/aashishsharma-dev/RevenueOS/tree/main/app/bench) is a separate experiment.

## Lesson 4 · First local embedding comparison

[Protocol and frozen examples](../evaluation/semantic/README.md) · [First recorded run](../evaluation/semantic/first-run.json)

The matcher received a fixed description of outbound native Excel reports. Sixteen synthetic development cases selected a cosine threshold of **0.42** by F1, an equal-weight balance of precision and recall. Twenty-four other texts were reserved for the first comparison. Twelve requested the feature. No hidden labels entered the encoder. Only the cutoff was selected on development labels.

| Measure on the same 24 texts | Existing rule | MiniLM |
|---|---:|---:|
| Correct matches | 6 | 10 |
| False matches | 1 | 9 |
| Missed requests | 6 | 2 |
| Correct rejections | 11 | 3 |
| Precision | 85.7% | 52.6% |
| Recall | 50.0% | 83.3% |
| F1 | 63.2% | 64.5% |
| Accuracy | 70.8% | 54.2% |
| Batch time | 0.25 ms | 76.09 ms |

H02 requested a payroll summary as an Excel workbook. The rule missed the wording and the model found it. H08 explicitly rejected an Excel export and the model included it. H07 requested a workbook but fell below threshold. Both accepted praise for an existing export in H12. The tiny F1 difference does not establish superiority. Keep candidates separate.

Model initialization and reference encoding took 1.56 s, excluded from batch timing. Local API spend was $0. The same 40 predictions and rounded scores repeated. These are synthetic, author-labeled request texts, without independent reviewer validation. They do not measure account-level accuracy or generalization to other features. Keep this set for regression and create new blind examples before the next experiment.

## Next comparison

1. Freeze input, source, grant, release and rubric versions. Reserve [unseen cases](../evaluation/held-out/README.md) before tuning. Keep a customer and its full timeline in one split.
2. Run deterministic aliases and rules, one-step AI and two-step AI on the same accessible sources. In the two-step variant decide act, wait or review before choosing an action. Denials run before inference in every path.
3. Supply only the question and authorized evidence to inference. Never pass evaluator IDs as semantic cues, expected memberships, labels, human rationales, rubric or target briefing. Persist raw predictions and run metadata separately. Grade afterwards.
4. Count timeouts and malformed responses as failures. Report fallback behavior separately. Compare case pairs and describe simpler wins. Small development samples support debugging only.

| Measure | Counting rule |
|---|---|
| Classification and false gaps | Exact category / eligible examples. Also count gap predictions on known non-gaps. |
| Retrieval | Precision is relevant returned IDs / all returned IDs. Recall is relevant returned IDs / all relevant authorized IDs. Report empty denominators separately. |
| Support and visibility | Verify every source is allowed on the stated date. Check whether the excerpt supports the claim. Count unsupported claims and unauthorized disclosures separately. |
| Correct financial totals | Count exact account, deal, open-cent and lost-cent matches. Show each discrepancy. |
| Excess or missed work | Actions on expected waits / waits. Missed required actions / required actions. Track review deferrals separately. |
| Repeat and review burden | Duplicate proposals on unchanged replay / prior eligible proposals. Human reviews / authorized cases. |
| Operations | Report attempts, failures, median and p95 latency, model calls, tokens if known and observable API spend. Show hardware cost as unmeasured. |

Never collapse financial or access failures into a blended score. Keep the simplest approach that meets the review criteria.

## Hybrid retrieval and intent

[Lesson 5](lesson-05.md) keeps the existing model and 0.42 threshold. We froze the intent policy before creating 24 additional synthetic texts, then froze the texts and their separate answer file before prediction. The same author wrote the policy and examples. This is a small development experiment without independent human adjudication. The earlier 24 examples serve as regression cases. Future tuning needs a new independent test.

| New set · 12 positives and 12 negatives | True positives | False positives | Missed | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Rule | 4 | 4 | 8 | 50.0% | 33.3% | 40.0% |
| MiniLM | 9 | 9 | 3 | 50.0% | 75.0% | 60.0% |
| Either search | 9 | 10 | 3 | 47.4% | 75.0% | 58.1% |
| Include after validation | 5 | 0 | 7 | 100% | 41.7% | 58.8% |

The union added one false alarm to MiniLM and no genuine requests on these new examples. It retrieved 19 candidates. Two were excluded and 12 deferred, including four true requests. The automatic counts treat those four as misses. B14 asks for both import and export, so it needs interpretation. Three more positives never reached validation, including B20 at 0.343. The best F1 here belongs to embeddings alone. Measured warm batch times were 0.28 ms for rules, 78.95 ms for embeddings and 0.77 ms for intent checks. No API fees. Hardware cost was unmeasured.

On the original 24 texts, the union recovered all 12 positives with nine false alarms. The check retained seven positives and one false alarm, sending 11 cases to review including five positives. H21 asks to proceed “without the Excel download”. That wording slipped past the simple negation patterns. A high score or a plausible reason can still be wrong.

Reproduce from the project root with `.venv/bin/python -m evaluation.hybrid.run` using the local model. [Recorded predictions](../evaluation/hybrid/first-run.json) and [protocol](../evaluation/hybrid/protocol.json) live outside runtime inputs. Offline tests replay scores and regrade predictions. The UI consumes only the frozen aggregates.

## Lesson 6 · Structured local reasoning

Only unresolved rows went to the model. Full-set metrics include unchanged Lesson 5 errors. Correct and incorrect decisions below cover only items removed from review. A deferred positive counts as missed. Review counts measure possible workload changes, not reviewer time. Both policies used the same Qwen output per message.

| 24-case group | Policy | Reviews before → after | Correct / decided | Positive hits | False alarms | Missed positives |
|---|---|---:|---:|---:|---:|---:|
| Original | Lesson 5 | 12 → 12 | — | 5 | 0 | 7 |
| Original | Standard | 12 → 4 | 7 / 8 | 9 | 1 | 3 |
| Original | Cautious | 12 → 6 | 6 / 6 | 8 | 0 | 4 |
| Challenge | Lesson 5 | 11 → 11 | — | 6 | 2 | 7 |
| Challenge | Standard | 11 → 4 | 5 / 7 | 10 | 3 | 3 |
| Challenge | Cautious | 11 → 7 | 3 / 4 | 8 | 2 | 5 |
| Final test | Lesson 5 | 14 → 14 | — | 5 | 0 | 7 |
| Final test | Standard | 14 → 5 | 7 / 9 | 10 | 2 | 2 |
| Final test | Cautious | 14 → 7 | 6 / 7 | 10 | 1 | 2 |

Original cautious includes B05, B14 and B16. It excludes B03, B11 and B13. It holds B07, B17, B19, B21, B23 and B24. B23 is a genuine request. Three other positives never reached the validator. On Challenge, N12 was incorrectly excluded despite an explicit second request. On Final test, A02 was incorrectly included. The latter set was written after both policies were frozen. All groups share one author and lack independent review. Additional blind evaluation is needed before promotion.

The original 12 Qwen calls consumed 2,923 tokens and 18.60 seconds in total, plus 1.12 seconds of startup. Median 1.43 s, p95 2.80 s. No paid API calls. The interactive preview starts a separate runtime on demand and one observed request took 12.51 s. All 37 stored calls across the three groups reproduced their structured answers and decisions. [Reproduction instructions](../evaluation/reasoning/README.md).

## Lesson 7 · Stored search

[Recorded measurements](../evaluation/vectors/first-run.json) cover the two PM snapshots and three topics at 0.42. All six comparisons agreed on ranked match IDs, six-decimal scores and distinct exposure. This tests implementation equivalence. It does not establish classification accuracy. The cutoff was selected for Excel only. The other topics illustrate ranking.

| Jan 15 · 21 warm trials · 5 requests | Median | p95 |
|---|---:|---:|
| Python reads, encodes and ranks | 12.192 ms | 18.991 ms |
| PostgreSQL reads and ranks stored vectors | 0.649 ms | 1.329 ms |

Both use a prepared query and the same MiniLM version. Trials alternate order within one open connection, with no network round trip from a browser. The benchmark excludes the initial write, 1.238 s model startup, API request overhead, totals, Qwen and UI rendering. Most savings here come from avoiding repeated encoding. This experiment does not compare with a Python cache or predict larger workloads. Per-request live times can be higher.

To repeat the benchmark, stop the local API with Control-C, run `./scripts/review.sh --benchmark-vectors`, then restart `./scripts/api.sh`. A populated store will report zero new embeddings. Use the disposable PostgreSQL suite to exercise an empty store without deleting data.

## Lesson 8 · Pairwise discovery

Run `.venv/bin/python -m evaluation.discovery.run`. The [protocol](../evaluation/discovery/protocol.md) and synthetic labels were frozen before scoring the expanded set. The five original requests informed the 0.36 floor. The same author created the examples and labels, so this is a development check. We count two requests as a predicted pair when they share a group or a saved search hit. All groups count for pair scoring, even one-account groups. Exact candidates must match the entire expected set of IDs and span at least three accounts.

| Method on 21 requests | Correct pairs | False pairs | Missed pairs | Precision | Recall | Exact candidates out of 4 expected |
|---|---:|---:|---:|---:|---:|---:|
| Three preset searches at 0.42 | 3 | 3 | 15 | 50% | 16.7% | 0 |
| Complete link at 0.30 | 18 | 3 | 0 | 85.7% | 100% | 3 |
| Complete link at 0.36 | 18 | 3 | 0 | 85.7% | 100% | 3 |
| Complete link at 0.50 | 16 | 0 | 2 | 100% | 88.9% | 3 |

The saved searches target Excel, security and greetings. This tests coverage for a new discovery task. It says little about how well a targeted search answers a known question. For pairs entirely within the 16 added rows, clustering recovered 15 of 15 related pairs at 0.36. Presets proposed none, so their precision there is undefined. All three false pairs span the two sets and involve inbound D15. The Excel intent audit flags it after grouping. See [raw results](../evaluation/discovery/first-run.json). Verify on independent paraphrases, mixed requests and negations before automating decisions.

## Lesson 9 · Import and replay

On a fresh database nine delivery rows yield eight revisions after one duplicate. A second import inserts zero. These are internal test totals. One case is outside PM scope. The PM sees five versions on Friday and seven on Monday, across five accounts and one $850,000 open opportunity. The current groups cover three and two accounts respectively. Tests cover revoked access, unknown or mismatched IDs, incorrect currency, malformed text, row reordering, conflicting timestamps, atomic rollback and engine parity. These are functional checks on synthetic fixtures. They do not establish model accuracy. Reproduce preview scores with `.venv/bin/python -m evaluation.feedback.replay` using the local encoder.

## Lesson 10 · Classifying and grouping excerpts

The [protocol](../evaluation/extraction/protocol.md) and author-labeled synthetic examples were frozen before inference. No answer key enters the application or prompt. Use `.venv/bin/python -m evaluation.extraction.run` to reproduce the [results](../evaluation/extraction/first-run.json). To regenerate raw local responses or similarities separately, use modules `evaluation.extraction.record`, `evaluation.extraction.challenge_run` and `evaluation.extraction.score_pairs`. They print JSON to standard output. Preserve the original results for comparison.

| Classification | Rules | Qwen before output checks | Qwen after checks |
|---|---:|---:|---:|
| Tuesday, 11 current PM records | 21/22 | 20/22 | 21/22 |
| Additional 8 challenge messages | 11/14 | 11/14 | 12/14 |

All three paths include the initial safety screen. One challenge message was diverted to review before inference. All 36 excerpts matched exact source slices. That assertion checks offsets, not semantic correctness. We measure intent on fixed boundaries, so this does not assess free-form segmentation recall. The guarded model missed a purchase condition in both sets. On Tuesday, the rules missed a capability question. The model's raw refusal error was corrected by the explicit negative rule.

| Grouping, 19 positive record pairs | Precision | Recall | False links | Misses |
|---|---:|---:|---:|---:|
| Whole bodies | 60.0% | 31.6% | 4 | 13 |
| Rule-selected excerpts | 83.3% | 52.6% | 2 | 9 |
| Guarded Qwen excerpts | 87.5% | 73.7% | 2 | 5 |

Same MiniLM and 0.36 complete-link floor throughout. Whole-record versus selected excerpts measures a combined change in text boundaries and filtering. Count each unordered pair of different source records once if they share at least one group, even for the same account. Compare distinct customers separately. The two false links both conflate import with export. These are small development results. Independent annotations and long conversations remain untested.

## Lesson 11 · Human review replay

Run `.venv/bin/python -m evaluation.review.rehearsal` in a disposable queue. The observed export results after splitting IDEA-26 and dismissing the remaining group were as follows.

| Week | Change | Export accounts | Queue status | Saved actions |
|---|---|---:|---|---:|
| Jan 26 | Separate import and dismiss exports | 2 | Dismissed | 2 |
| Feb 2 | CASE-26 refresh | 2 | Dismissed | 2 |
| Feb 9 | New buyer in CALL-09 | 3 | Reopened | 2 |

The browser replay on temporary PostgreSQL and a subsequent database restart gave the same three states. The import stayed separate. Full suite on PostgreSQL 16.16 passed 150 tests. Default run passed 138 with 12 PostgreSQL checks skipped. Coverage includes stale writes, retry safety, restricted history, backdating, correction, assignment, restore and preservation of source text. These are functional checks on synthetic examples. They do not measure time saved or general model accuracy. Additional recorded outputs live in `productsignal/review_replay.json`. Earlier evaluation labels and scores remain unchanged.

## Lesson 12 · Weekly executive briefing

Run `.venv/bin/python -m evaluation.briefing.run` and compare the output with the [manual development target](../evaluation/briefing/expected.md). It uses temporary reviewer decisions and the later feedback inbox. The original January 15 handwritten target remains a separate exercise. Neither target is used by the report generator.

| Reviewed example | Meeting items | Reopened | Distinct accounts | Included mentions | Associated open pipeline |
|---|---:|---:|---:|---:|---:|
| January 26 | 3 | 0 | 5 | 9 | $850,000 |
| February 2 | 0 | 0 | 5 | 9 | $850,000 |
| February 9 | 3 | 1 | 5 | 14 | $850,000 |

The reviewed February 9 run matches the target counts and sources. The report distinguishes export growth, a procurement condition and a retention question. The import stays separate. OPP-850 appears twice in search and once in retention. The report counts the opportunity once.

**Saved Qwen development replay** — Eight of eight distinct topic drafts passed the final checks. Fifteen of nineteen action lines across seven distinct agenda prompts passed. Each rejected line fell back to the queue step. These figures measure format and wording checks on examples used for development. They do not establish factual accuracy, model superiority or time savings. In an earlier prompt trial three of eight topic drafts passed. Both the prompt and the validator changed during development, so the two numbers are not a controlled model comparison.

**Live Mac observation** — February 9 took 29.2 seconds for four calls and 1,107 tokens on the project Mac. All three topic drafts and two agenda lines passed. The retention action used the existing queue guidance. It is more useful to check approved policy than to repeat the customer's question. February 2 bypasses drafting. These times represent a single run and can vary. Optional `.venv/bin/python -m evaluation.briefing.record` writes a fresh local candidate set to `.runtime/briefing-drafts.json` without replacing the checked-in replay.

The full suite passed 165 tests with PostgreSQL and 153 with 12 skipped in the default run. Fifteen new checks cover review effects, source offsets, visibility, duplicate pipeline, partial rejection, model outages, access, quiet weeks and concurrent edits. The scope is the three synthetic review dates. A held-out assessment by independent PMs remains open.

## Lesson 13 · Product knowledge

Run `.venv/bin/python -m evaluation.knowledge.run` on recorded similarities. Add `--live` for a new local MiniLM comparison. Both produced the results below. The [questions](../evaluation/knowledge/questions.json) and [expected references](../evaluation/knowledge/labels.json) are separate. The grader loads labels after making predictions. D is the development subset and R is a separate reserved subset. These small author-created examples are illustrative, not an independent enterprise benchmark.

| Check | Development | Reserved |
|---|---:|---:|
| First lexical result matches the intended passage on answerable questions | 5/7 | 5/6 |
| First hybrid result matches | 7/7 | 6/6 |
| Hybrid top three contain the passage | 7/7 | 6/6 |
| Answer policy returns the correct source on answerable questions | 7/7 | 5/6 |
| System abstains when an answer is unsupported | 3/3 | 4/4 |

R08 asks about delivering a PDF to an inbox “every week.” Both retrieval methods found KB-24 first. The scope rules failed to recognize that phrasing and withheld the answer. Retain this failure in the report. Evaluate future changes on fresh examples. The source-selection benchmark measures retrieval and abstention. It does not grade generated prose or demonstrate that the model beats direct quotation.

The PostgreSQL suite passed 185 tests. The default run passed 172 with 13 skipped. Checks cover SQLite and PostgreSQL date parity, content reuse, filtered passages, stale input, scope mismatches, altered quotes, prompt injection examples, model outages and offline replay. All fifteen preset date/topic pairs ran against the live pgvector index. One live February 9 Qwen request took 6.4 seconds and cited KB-21 v2 §1. This is one observation on the project Mac.

## Lesson 14 · Dashboard reconciliation

The six [dashboard checks](../tests/test_dashboard.py) cover dated visibility, source counts, deal links, document scope, mixed intent, permission revocation, API behavior and reproducible offline output. The full local suite passed 178 checks with 13 database-specific skips in fixture mode and 191 checks on isolated PostgreSQL 16. These checks cover software behavior. Model accuracy is evaluated separately.

| Review | Visible signals | Distinct accounts | Mentions | On agenda | Open pipeline |
|---|---:|---:|---:|---:|---:|
| Jan 26 | 3 | 5 | 9 | 3 | $850,000 |
| Feb 2 | 3 | 5 | 9 | 0 | $850,000 |
| Feb 9 | 4 | 5 | 14 | 3 | $850,000 |

The portable replay includes three illustrative decisions. A fresh database can differ. Verify with `.venv/bin/python -m pytest -q tests/test_dashboard.py`. In Chrome at 1390, 867 and 390 pixel widths, the local and standalone pages passed date switching, deal inspection, linked evidence, source filtering, search, empty results and policy changes. The offline test blocked HTTP and HTTPS. No requests were attempted.

## Lesson 15 · AI evaluation dashboard

[Walkthrough](lesson-15.md) · [Offline grader](../evaluation/scorecard/build.py) · [Tests](../tests/test_scorecard.py)

Regrade with `.venv/bin/python -m evaluation.scorecard.build`. Report `4f21465b24e7` reproduces the three 24-message review comparisons. Both the original and challenge cases informed the cautious policy. The final set was written after freezing that policy. Every set has since been inspected. All data is author-labeled and synthetic.

| Method on the final set | Precision | Recall | Automatic decisions | Incorrect decisions | Still held |
|---|---:|---:|---:|---:|---:|
| Rule | 20.0% | 8.3% | 24 | 15 | 0 |
| MiniLM | 52.2% | 100% | 24 | 11 | 0 |
| Hybrid and intent checks | 100% | 41.7% | 10 | 1 | 14 |
| Standard Qwen | 83.3% | 83.3% | 19 | 3 | 5 |
| Cautious Qwen | 90.9% | 83.3% | 17 | 2 | 7 |

The cautious policy inherited A01, added one incorrect inclusion on A02 and held one genuine request on A15. Standard and cautious differ only on A06 and A20. Deferrals reduce automatic recall on positive cases and stay outside decided accuracy. The queue count is a simulated workload measure. Time savings remain unmeasured. The retrieval tab reports mismatched citations and abstention, without estimating unsupported prose claims.

Thirteen new checks cover separation of labels, replay integrity, counts, scope, timing and the offline artifact. The local suite passed 191 checks with 13 skips. Isolated PostgreSQL passed all 204. Chrome checks exercised five tabs, filters, individual mistakes, JSON export and navigation at widths of 1360, 867, 390 and 320 pixels. The portable run made zero network requests.

## Lesson 16 · Follow-up routing

Run `.venv/bin/python -m evaluation.assistant.check` and repeat with `--minilm`. The same 15 authored English follow-ups assume a preceding turn about Excel exports. The expected label is the operation to run, including clarification and refusal behavior where applicable. The evaluation module alone owns those labels.

| Method | Matched expected operation | Missed |
|---|---:|---:|
| Rules only | 10 / 15 | 5 |
| Rules with MiniLM fallback | 13 / 15 | 2 |

The encoder added three correct routes. Both configurations returned unknown on “Could you show me their exact words?” and “Why has it come up again?” These are inspected development examples on one topic. They measure routing, without measuring the correctness of facts, topic carryover or generated prose. The existing evaluation dashboard has separate frozen tasks.

Ten automated assistant tests cover topic changes, account counts, pipeline, dated documents, mixed directions, out-of-scope questions, permission changes, bounded drafting, optional matching, offline links and API integrity. The complete local run passed 201 tests with 13 skips. Isolated PostgreSQL passed 214. A live local Qwen check returned validated drafts on the three eligible February 9 demo topics. Future work needs unseen conversations across topics and independent evidence judgments.

## Lesson 17 · Enterprise data integrity

The 12-week generated corpus is a development fixture. Its recurring phrasing, scripted histories and increasing activity weights are deliberate. No classification labels, predicted outcomes or performance claims are inferred from the generator. Existing frozen AI comparisons remain unchanged.

Ten new tests cover reproducibility, existing adapter replay, all 12 permission-scoped dates, opportunity reconciliation, transcript turns, document eligibility, missing usage, role restrictions, conflicts, the portable build and weekly CSV. Run `.venv/bin/python -m pytest -q tests/test_enterprise.py`. The complete local run passed 211 checks with 13 skips. Isolated PostgreSQL passed 224 checks. Browser checks verified weekly counts, selected policy versions, linked open opportunity filters, pagination, detailed histories and navigation in both live and offline modes.

The full source corpus has 1,150 logical feedback records and 18 redeliveries. The PM view has 1,082 records and 17 redeliveries, 440 records without an explicit deal and 22 missing usage observations. Across both March 19 and March 26 snapshots, compare distinct opportunity identifiers to explain a $1,430,000 decline in linked open pipeline. Six earlier open deals closed won and four closed lost. Nine additional open deals entered the linked set.

## Lesson 18 · Scoped discovery regression

The synthetic enterprise corpus informed the excerpt rules and similarity thresholds. Treat it as development data. No held-out accuracy is claimed. Keep these counts separate from the evaluation dashboard. The live CLI reran MiniLM and matched every evidence-ID group on all 12 Fridays. The selected-date UI also compares live model membership to replay. Score identity across CPUs is not required.

| March 26 policy | Groups | Records grouped | Eligible outside |
|---|---:|---:|---:|
| Seed pairs at 0.40, average merge at 0.36 | 12 | 569 | 151 |
| Require 0.45 for all merges | 18 | 532 | 188 |

Of 1,082 visible records, 362 were set aside before grouping. Repeated language limits the variety of this experiment. For the cross-tenant candidate, 45 of 79 excerpts contain the substring “tenant” and 34 omit it. The separate permission question in MAIL-0001 contains that word. QBR-0001 describes switching directories but falls in a different group, a possible split worth reviewing. These are observations about membership, not ground truth.

Reproduce with `.venv/bin/python -m productsignal.scaled`, `--strict` and `--live`. Run `.venv/bin/python -m pytest -q tests/test_scaled.py` and `./scripts/test-postgres.sh`. The tests reconcile all dates against raw records and a separate SQL EXISTS query. Also verify revoked access, corrupt scores, withheld IDs, exact quote offsets, incompatible intent, resolution and reopening. The next blind evaluation should include new language, partial matches and rejected examples before extending the weekly review.

## Lesson 19 · March audit and new language

Read the [rubric and scoring walkthrough](lesson-19.md). The original 12 MiniLM groups had 15,790 correct cross-account links and zero wrong joins in the March reference, but they missed 13,766 links. The new set has 335 true cross-account pairs. Keyword rules recovered 153 with 44 wrong links, MiniLM recovered 139 with 40 wrong links, and the stricter run recovered 63 with 10 wrong links. Reference negatives count when erroneously linked. These are record pairs, not counts of customers.

Fixtures, labels, thresholds and dictionary rules were frozen before grading the challenge. The author knew the original corpus. March assignments use repeated template meanings, specific case status and explicit scenario judgments. The two sets share authorized account IDs. The challenge tests wording and topic breadth. It has no deal links or independent annotation. The impact screen simulates poor routing if all matches entered feature discovery. It does not measure the accuracy of confirmed product-gap classification.

Run `.venv/bin/python -m evaluation.quality.build --live` to re-encode and compare the full predictions. Tests include independent brute-force pair counts and scope drift. Full run on this checkout passed 248 PostgreSQL tests. Evaluation results are read-only and stay separate from the original scorecard.
