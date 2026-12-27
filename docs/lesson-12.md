# Lesson 12 · Weekly executive briefing

**The decision** — You have ten minutes with a product leader. Which customer needs changed, which decisions need another look and what should the team verify next? A long list of matches makes the PM do the synthesis. This screen starts with a meeting agenda and links every topic back to the evidence.

## Follow the story

1. Open the [briefing](http://127.0.0.1:8012/briefing). If the app is stopped, run the following from the repository root, `./scripts/api.sh` in Terminal. Leave it open. The page reads your current review history. The standalone example uses a separate synthetic replay.
2. Choose **2 Feb**. A case timestamp changed. After the previous week's dismissal you should see no new agenda items. The other open topics stay below. This week needs zero model calls.
3. Choose **9 Feb**. Click **Excel report exports**. Northlake asks to download reports in CALL-09. Expand **View evidence and history**, then expand the February 2 comparison. The earlier two buyers plus Northlake make three. The library's inventory upload stays separate. The new evidence justifies another conversation. Product availability remains unverified.
4. Under **Search across Microsoft 365 tenants**, look for the seller's procurement condition in OPP-850. The email MSG-25 adds a question about file permissions on that same opportunity. Ask the seller which tenants the buyer must search and which permissions a demo must respect.
5. Expand **How the totals work**. Both search and log retention link to Harborline's OPP-850. One opportunity ID gives one $850,000 amount across the report. There is no linked open deal for Excel. Its financial impact remains unknown.
6. Compare **AI brief** with **Facts only**. The wording and questions change. The dates, evidence, account counts and dollars stay fixed. Both views inherit earlier Qwen and MiniLM extraction and grouping. This isolates the value of the new writing step.
7. **Run local Qwen** generates a fresh draft in the recorded run. Recorded output loads by default for speed. A fresh draft lasts until you reload or change weeks. **Review this signal** opens the same date and topic in the queue. **Print / PDF** uses your browser's print dialog.

If you start with an empty queue, the workbook group still mixes imports and exports. Follow [Lesson 11](http://127.0.0.1:8012/review) to split IDEA-26, dismiss exports on January 26 and correct OPP-850 to a purchase condition on February 9. The command below demonstrates that path without saving anything to your account.

## What runs behind the screen

| Step | Engineering decision | Reason |
|---|---|---|
| Read | FastAPI loads both weeks in a consistent database view for the simulated PM. | Current account permissions govern both weeks. |
| Compare | Python applies PM decisions and compares sets of buyer, wording, intent and opportunity. | A timestamp refresh should stay quiet. New evidence on a dismissal can reopen it. |
| Prioritize | Put reopened items first, then purchase conditions and account reach. Separate assigned and accepted follow-ups from unchanged open items. | This is an explicit pilot priority rule. You can challenge it. |
| Count | Resolve linked deal IDs against the latest visible Salesforce version on the same account. Count a deal once in each topic and once across the whole report. | Email and case references cannot supply their own dollar values. |
| Write | Give local Qwen up to four eligible excerpts per topic. It selects an evidence key and drafts a headline and question. A separate call turns up to three approved topic descriptions into proposed meeting actions. | Keeping the model's job narrow makes its output easier to check. Mixed groups and quiet weeks skip drafting. |
| Validate | Check the structured response, vocabulary and citation choices. Python supplies a hypothesis tied to the selected source. An invalid agenda line falls back to the review queue. | Questions, hypotheses, proposed actions and verified quantities have different levels of certainty. |
| Recheck | Rebuild the allowed report after live inference and discard the result if its input changed. | A PM may have saved a new decision while the model was running. |

## Trace one decision in code

Start with [the February JSON](http://127.0.0.1:8012/api/briefing?as_of=2027-02-09). Find the `workbooks` signal. Compare `prior.accounts` with `accounts`. Look for `new_account` on CALL-09. Then locate the `draft.citation` inside the included evidence. The quote explaining growth and the quote the model selected to frame a question can differ.

- `productsignal/briefing.py` builds the facts. In `exposure()`, assigning a deal to `deals[key]` means another reference to that ID replaces the same entry. The sum runs on those unique entries.
- `productsignal/briefing_ai.py` contains the prompts, response checks and fallback behavior. Saved model responses are matched to their exact prompt, schema and model fingerprint. Grants and citations are checked again using the current request.
- `productsignal/api.py` serves `GET /api/briefing` and `POST /api/briefing/generate`. The client chooses a date. It cannot supply a reviewer, dollar amounts or quotes.
- `productsignal/briefing.html` renders the same report in two modes. This uses the existing local stack and needs no new service, model download or migration.

## Reproduce it safely

```bash
.venv/bin/python -m evaluation.briefing.run
.venv/bin/python -m pytest -q tests/test_briefing.py
./scripts/test-postgres.sh tests/test_briefing.py
```

The first command creates an isolated synthetic queue. Compare its February 9 results to `evaluation/briefing/expected.md`. Expect three agenda items, one reopened, five distinct accounts, fourteen mentions and one $850,000 open opportunity. These are counts across displayed signals. The import contributes to the totals even though it is outside the meeting agenda.

**Where the simpler approach wins** — On a quiet week the rules finish the job. For log retention, the model partly repeated the buyer's question. The existing instruction to check the approved documentation is more useful. The current app cannot verify the actual retention policy.

**Exercise** — Find the two references to OPP-850 under search and its third reference under retention. Predict both the search total and the overall total if the retention message were removed. Explain why a sum of topic amounts would mislead a product leader.

**Interview answer** — “I separated financial and access logic from language generation. I replayed review decisions against dated evidence, calculated distinct opportunity exposure and used a local LLM for the agenda and discovery questions. I tested duplicate links, stale drafts and unsupported wording. When a generated line failed validation, the report kept the PM's existing next step.”

**Limits** — Three synthetic review dates, one simulated PM, curated topic descriptions and short English excerpts. The validators check format, citations and selected language. They cannot guarantee usefulness or factual entailment. A production team would need authenticated access, independent grading, input monitoring and a release process for any distributed report. There is no scheduled delivery, cloud inference or CRM write.
