# Lesson 16 · A conversation you can verify

**What should the PM do when a dismissed feature comes back?** A dashboard shows the change. During the review a seller asks who else cares, whether a document already answers the request and how much business is associated with it. The assistant keeps the topic through that conversation. Every answer has a fresh evidence check in the live app.

## 1. Try the meeting

Open [Product assistant](http://127.0.0.1:8012/assistant?as_of=2027-02-09) in the running app. Alternatively, download [the demo](dashboard/index.html#assistant), open it in your browser and choose **Product assistant**. Use the guided buttons offline. The demo simulates three PM decisions in a disposable queue. In a fresh local queue, Excel imports and exports are still mixed and require a split.

| Ask in order | What to check in the reviewed February 9 example |
|---|---|
| Why did Excel exports reopen? | Select **1** for Northlake University's call. **2** shows the Jan 26 dismissal and the move from two accounts to three. **3** opens the approved release note. |
| Who asked for it? | Northlake University, Springfield Transit Authority and City of Springfield, IL. A separate inventory upload stays out. |
| What pipeline is linked? | $0 in linked open deals for exports. That tells us about the CRM links. Customer value is still unknown. |
| Is it supported? | KB-12 states that native .xlsx is unsupported. Select the citation to read the whole paragraph, including CSV and PDF. |
| What should we do next? | The PM should clarify the format and check alternatives. The queue stays unchanged. |
| What should I ask the buyer? | A suggested question and a hypothesis. Look at the model label and verify the selected quote before using the question. |

Open **Questions** and choose **Tell me about cross-tenant search**. Ask **Who asked for it?** to see five accounts and six mentions. **Show me the evidence** includes a buying condition from Harborline Foods. **Is it supported?** leads to human review. A request proves customer interest. Only an appropriate approved document can establish product behavior.

Finish with **Questions → Why is pipeline counted only once?** Search and retention both refer to OPP-850. The CRM provides one open opportunity worth $850,000. Several feedback records refer to it. The amount tells us which deal to investigate and cannot predict a win, loss or return on investment.

## 2. Follow one message through the system

1. **Load a dated view.** FastAPI serves `GET /api/assistant`. It calls the dashboard code using the server's simulated PM identity and current grants. The response includes an example, a menu and a version identifier computed from that view.
2. **Remember a small piece of context.** The browser shows the conversation. The next request sends the current question, date, version, topic such as `export` and a switch for local generation. “It” can refer to Excel exports. A new named topic changes the focus. There is no history table or full transcript in the prompt.
3. **Choose a task.** The router in `productsignal/assistant_intent.py` first checks familiar language and explicit topics. For an unfamiliar follow-up with a known subject, MiniLM can compare its 384 numbers with examples of question types. If “Where did you hear that?” is closest to a request for evidence, the app runs the evidence reader. Cosine similarity measures direction. The best type needs at least 0.66 and a 0.07 lead over the runner-up. These pilot settings are not probabilities.
4. **Build the answer.** `productsignal/assistant.py` reads the scoped view again for each request. A Python function groups excerpts by account ID, another uses deduplicated deals, and another checks the approved passage for the mapped product question. The existing knowledge path handles pgvector search and dated approval. The conversation does not perform unconstrained search across the company.
5. **Use generation selectively.** Asking for a buyer question on an eligible agenda item can launch local Qwen via llama.cpp. It sees a small selection of untrusted excerpts with temporary IDs. The application's validator checks the chosen ID, topic, vocabulary and question format. It supplies the hypothesis from the selected topic. A failed run can show a labeled, previously validated draft or ask for review. The model cannot write SQL, assign a ticket or set an amount.
6. **Verify before display.** The app releases the database connection during inference and checks the current scoped version again before returning the answer. A mismatch gives HTTP 409 and clears the chat on the next response. The UI renders customer content as text. Numbered citations open the original excerpts, review metadata, calculation or document. New chat and a week change both clear context.

## 3. Compare the two approaches

From the repository root, try the following.

```bash
.venv/bin/python -m evaluation.assistant.check
.venv/bin/python -m evaluation.assistant.check --minilm
.venv/bin/python -m pytest -q tests/test_assistant.py
.venv/bin/python -m evaluation.dashboard.demo --assistant --out .runtime/assistant.html
open .runtime/assistant.html
```

Only the second command requires the optional local encoder. See the repository setup guide for model installation. The bundled examples are synthetic. With the existing PostgreSQL instance stopped, `./scripts/api.sh` starts the live app. Use `./scripts/api.sh --fixture` for a separate SQLite queue.

| Same 15 authored follow-ups about Excel exports | Correct task choices | Misses |
|---|---:|---:|
| Rules | 10 | 5 |
| Rules plus local MiniLM fallback | 13 | 2 |

The extra matches were requests for evidence, business exposure and a next step. Try “How much business is connected to it?” and look for the MiniLM label. Both approaches missed “Could you show me their exact words?” and “Why has it come up again?” The dashboard's intent benchmark measures a different problem, classifying customer messages. This development probe measures which function the assistant selects. It cannot establish overall answer quality, time saved or generalization.

## 4. Explain the design in an interview

“I reused the same permission-checked review for the dashboard and chat. A small local encoder helps interpret a follow-up. Code resolves the customer and deal records, and approved dated documentation supports product claims. I let a local LLM draft a question that a person can review. When a source or permission changes, the user must start a fresh chat.”

For a production rollout, integrate identity and workspace isolation, recheck access on source opens, expire earlier results on grant changes, define retention with the customer and measure accuracy on independently labeled conversations. This pilot has a simulated identity and a short list of English topics. Previously displayed evidence is not remotely erased. A new date is a new conversation.

## 5. Five-minute exercise

Ask **How long do we keep search logs?** on January 26 and February 9. Offline, choose **Questions → Tell me about log retention → What should we do next?** Open both citations and write down the version, effective date and answer. Explain why changing the date must clear the conversation even when the topic stays the same. Then write one new follow-up that the router misses and record the expected task before changing any rules.
