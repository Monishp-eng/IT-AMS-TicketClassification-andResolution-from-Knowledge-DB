# Prompt Log

Every prompt used in the project: text, version, and why it changed (judging criterion, plan Section 0).

All LLM calls: Groq `openai/gpt-oss-120b` (the plan's `llama-3.3-70b-versatile` is not available to our key), `temperature=0`, JSON mode (`response_format={"type": "json_object"}`), one retry, then HTTP 502.

## 1. Classification prompt (Groq call #1, `pipeline/classify.py`)
### v1
**System** (`{categories}` is replaced with the JSON list from `data/categories.json`):
```text
You are an IT service desk triage assistant. Classify the user's ticket into exactly ONE category and ONE subcategory from this list (JSON):
{categories}

Rules:
- Choose ONLY from the list above. Copy the category and subcategory names exactly.
- Error code prefixes are strong hints: AUTH=Access, PERF=Performance, BATCH=Batch Job, API=Interface, DATA=Data.
- If the ticket is vague, pick the most likely pair and lower your confidence.
- confidence is a number from 0 to 1.
- reason is ONE short sentence explaining the choice.

Respond with JSON only:
{"category": "...", "subcategory": "...", "confidence": 0.0, "reason": "..."}
```
**User:**
```text
Application: <app or "unknown">
Error code: <code or "none">
Ticket: <normalized ticket text>
```
**Why / changes:** v1. Giving the model a closed list plus "copy names exactly" keeps it from inventing labels. Code still checks the answer against the list, and an off-list pair falls back to a keyword match with confidence 0.0. The error-code prefix hint is there because codes are the most reliable signal we have.

## 2. Grounded draft prompt (Groq call #2, `pipeline/draft.py: grounded_draft`)
### v1
**System:**
```text
You are an IT support assistant. Answer the user's ticket using ONLY the knowledge-base articles provided.

Rules:
- Use ONLY information in the provided articles. Never add steps, commands, links or advice that are not in them.
- First write "reply": a short, friendly message to the user (1-2 sentences, no steps in it).
- Then "steps": the steps the user should follow, in order. Each step has "text" (one instruction, without numbering) and "source".
- "source" names exactly where the step comes from, in the form "KB-001 §Steps", "KB-001 §Prerequisites" or "KB-001 §Escalation".
- Only use articles that actually address this ticket. If none of them addresses the problem, respond with exactly {"status": "NO_RELIABLE_MATCH"}.
- Contradiction check: if two provided articles give conflicting instructions for THIS ticket, describe the conflict in one sentence in "contradiction"; otherwise set it to null.

Respond with JSON only:
{"status": "OK", "reply": "...", "steps": [{"text": "...", "source": "KB-001 §Steps"}], "contradiction": null}
```
**User:**
```text
Ticket: <original description>

Articles (JSON):
[{"id", "title", "prerequisites", "steps", "escalation"} × top 3]
```
**Why / changes:** v1. Each step has its own structured `source` field, so code can verify every citation. Steps that cite an article or section outside the top 3 are dropped. If no cited step is left, the ticket is treated as NO_RELIABLE_MATCH, so an uncited step never reaches the user. The model only sees the cited sections (prerequisites, steps, escalation) and the ticket's original wording.

## 3. Suggested draft prompt (no-match, `pipeline/draft.py: suggested_draft`)
### v1
**System:**
```text
You are an IT support assistant drafting a reply that a human support analyst will review and edit before sending. No knowledge-base article matched this ticket.

Write a polite reply to the user that:
- acknowledges the problem in one sentence and says a support analyst is looking into it;
- asks for each item listed under "Missing information" (skip this part if nothing is missing);
- lists 2-4 generic, safe first checks (e.g. sign out and in again, try another browser, note the exact error and time). Never suggest deleting data, changing system settings, or anything risky.
- Do not invent error explanations, links, phone numbers or ticket promises.

Respond with JSON only: {"reply": "..."}
```
**User:**
```text
Ticket: <original description>
Category: <category> / <subcategory>
Missing information:
- <each missing_info item>
```
**Why / changes:** v1. The model is told up front that an analyst will review the reply and that nothing in the KB matched, so it stays generic and safe. It also asks the user for the missing information that the rule-based detector found. Code stores the reply with a warning prefix that only the analyst sees: originally `⚠️ AI-suggested — not from Knowledge Base. Verify before sending.`, now `Suggested draft - not from the knowledge base. Verify before sending.` (the emoji was removed in the UI-polish iteration; `strip_warning_prefix()` still accepts the old prefix).

**Re-use (clarifying-question loop):** the prompt text is unchanged. After the user answers the analyst's question, the same two prompts run on `description + "

Additional details: " + answer`. **Regenerate draft** re-runs them with the analyst's category/subcategory in place of Groq call #1.

## 4. Synthetic data generation prompts

### v1: categories, 15 KB articles, 30 labeled tickets
**Tool:** Claude Code (Claude Opus 5.5). `categories.json`, `KB-001` and `T-001` already existed from the skeleton step and were kept unchanged.
**Prompt (verbatim):**

```text
Phase 1 only: generate the synthetic data in backend/data/ following IMPLEMENTATION_PLAN.md §4 exactly.

1. articles.json: exactly 15 articles, 3 per category (5 categories from categories.json).
   - Spread across the 5 fictional apps: HR Portal, PayFlow Payroll, OrderHub, InvenTrack, ClaimDesk.
   - Each: 1–2 error codes in PREFIX-NNN format (AUTH, PERF, BATCH, API, DATA prefixes), 4–8 lowercase keywords, realistic symptoms/cause/prerequisites, 3–5 concrete steps, an escalation line naming the owning team.
   - Keep the existing KB-001 as is.
   - No two articles may share an error code.

2. tickets.json: exactly 30 tickets.
   - Split: 20 tuning, 8 test, 2 holdout.
   - Mix: ~14 clear (error code + app), ~8 paraphrased (different wording from the article, some without an error code), ~4 vague (missing app or error code), ~4 no-match (realistic IT problems NOT covered by any article, expected_article = null).
   - At least 1 no-match ticket in test; both holdout tickets must be ambiguous or no-match.
   - At least 6 tickets with Batch Job / Job failed on PayFlow Payroll (for the spike demo), spread across splits.
   - Keep the existing T-001.
   - Write descriptions like real users: casual, sometimes typos, sometimes mentioning time and impact, sometimes not.

3. Validate with a script: 15 articles, 30 tickets, split counts 20/8/2, every expected_article is null or an existing id, every category/subcategory exists in categories.json, no duplicate ids or error codes. Print a summary table of tickets per category, per split, and per type.

4. Un-skip the retrieval tests in tests/test_pipeline.py that only need the data (not Groq), keeping them skipped if they depend on unimplemented functions.

5. Append the exact prompt you used to generate the data to prompts.md under "Synthetic data generation prompts".

Don't touch any other files.
```

**Result:** 15 articles (3 per category, 3 per app, 17 unique error codes); 30 tickets: 14 clear, 8 paraphrased, 4 vague, 4 no-match; split 20/8/2; 7 spike tickets (Batch Job / Job failed / PayFlow Payroll) across all splits. Ticket ranges: clear T-001–T-010 and T-021–T-024; paraphrased T-011–T-016, T-025, T-026; vague T-017, T-018, T-027, T-029; no-match T-019, T-020, T-028, T-030.
**Why / changes:** first version. A reference run of the §6.5 formula (using the labeled category, no Groq) put every expected article at rank 1. No-match tickets topped out at 0.28 and clear tickets started at 0.55. Six paraphrased/vague tickets scored 0.35–0.44, which is under the default 0.45 threshold. This was left as is so Phase 7 tuning has a real trade-off to find.

## 5. App-building prompts

The app was built with **Claude Code** (Claude Opus 5.5) in phases. Each prompt below is summarized; every one ended with an explicit verification step that the agent had to run and report.

| # | Phase | Prompt (summary of the instruction given) | Key constraints we added | Verified by |
|---|---|---|---|---|
| 1 | Skeleton | "Read IMPLEMENTATION_PLAN.md. Do NOT implement features yet. Create only the skeleton so the team can work on modules in parallel." Modular monolith: modules `auth, tickets, pipeline, analyst, admin, evaluation`; each `router → service → core`. | Routers hold no logic; modules talk only via public service functions; stubs return **HTTP 501 "TODO: <function>"** so `/docs` stays browsable | health 200, login 200/401, queue 401/403/501, pytest, `npm run build` |
| 2 | Phase 1: data | Verbatim in §4 above | Keep KB-001/T-001; no shared error codes; casual user wording | `scripts/validate_data.py` + reference scorer |
| 3 | Phase 3: pipeline | "Implement the RAG pipeline in `pipeline/` following §6 exactly, plus ticket-creation wiring… in order a–g, running pytest after each." | `run_pipeline()` must make **no DB writes** (reused by evaluation); never copy values from `.env` | 30 tests; live Groq smoke test (auto-resolve, no-match, spike); wrong key → 502 |
| 4 | Phases 4, 6, 7 | "Analyst + admin services, evaluation (test + holdout only, separate index from `articles.json`), threshold tuning on the tuning split with a cached classification file." | Evaluation must not be affected by analyst-added articles; tuning never sees test data | 20-check API smoke test incl. learning loop; tuning table; evaluation at 0.35 vs 0.45 |
| 5 | Interface notes | Source badge per article origin, approver name in escalations, split column, threshold read from API instead of hard-coded | | `npm run build` |
| 6 | Phase 5: UI | "Build UserView, AnalystView and the Admin tabs per §8 and the TODO specs. Clean, professional support-desk look, plain CSS, readable on a projector." | Loading spinners, empty states, readable 502 message, 5 s auto-refresh that never overwrites analyst edits | Playwright walk of the full §11 demo: **32/32 checks** |
| 7 | Phase 8: deliverables | "Switch to PostgreSQL and produce every hackathon deliverable": screenshots, sample output, architecture + diagrams, user manual, README, this file, presentation | Only `DATABASE_URL` may change in `.env`; secrets never printed | pytest, build, browser demo on Postgres |
| 8 | UI polish, role-based views, clarifying question | "Four changes: (1) restyle the frontend like an enterprise service desk (neutral palette, one accent, system font, 8px grid, no emojis or 'AI magic' wording, tables for lists); (2) login page without any credential hints; (3) RAG scores visible to analyst/admin only, enforced in the backend with a separate `UserTicketView`, plus a test; (4) analyst chooses either ONE clarifying question (`AWAITING_USER` → user replies on the same ticket → pipeline re-runs, grounded draft never auto-sent) or regenerate + approve." | Hidden fields enforced server-side, not just in the UI; one question per ticket (2nd → 400); owner-only answers; same ticket number throughout | 40 pytest tests (3 new API tests on SQLite with fake LLM); Playwright walk on PostgreSQL with live Groq: **25/25 checks** |

**What changed between prompt iterations (and why)**
- **Model:** the plan's `llama-3.3-70b-versatile` returned `model_not_found` for our key, which the live smoke test caught. We switched to `openai/gpt-oss-120b` via `GROQ_MODEL`. The prompts did not need changes.
- **Threshold:** the plan's default 0.45 was tuned to **0.35** on the tuning split. On ties we pick the higher threshold, because a wrong auto-answer costs more than an extra analyst review.
- **User view:** the first UI showed users the evidence heatmap and `KB-xxx §Steps` chips. We moved those to the analyst/admin views. Users now get plain steps and a single "Based on knowledge article: <title>" line, and the API no longer sends them scores at all.
- **Grounding guard:** code drops any cited step whose source is not one of the provided articles. If no cited step remains, the ticket is treated as `NO_RELIABLE_MATCH` instead of sending an uncited answer.

## 6. AI usage across the SDLC

| SDLC stage | How AI was used | Human control / guardrail |
|---|---|---|
| **Planning** | `IMPLEMENTATION_PLAN.md` was written as an executable spec for an AI coding agent: phases, acceptance checks per phase, a "cut list" if time ran out. The agent proposed the modular-monolith split so 5 people could work in parallel. | The team set the architecture rules (no business logic in routers, service-only cross-module calls) and the phase order. |
| **Data generation** | Claude generated the 15 KB articles and 30 labeled tickets (clear / paraphrased / vague / no-match mix, spike set, splits) from the §4 prompt above. | Validated by a script (counts, splits, unique ids and error codes, label consistency), plus a reference scorer that checked the data separates match from no-match **before** any pipeline code existed. |
| **Coding** | Claude Code built each module phase by phase from the plan: skeleton with typed stubs, pipeline, services, UI. | Every phase ended with tests and a live smoke test whose results were reported; the agent had to say exactly which files it changed and why. |
| **Runtime (in the product)** | Groq LLM does two jobs: **classification** (category, subcategory, confidence, reason) and **drafting** (a reply grounded in KB articles, with citations and a contradiction check; or a suggested reply for the analyst). | Retrieval and the match decision are deterministic (TF-IDF + rules), and the LLM never decides alone. Drafts are only sent if every step cites a provided article. Unverified drafts go to an **analyst** and are never shown to users. |
| **Testing** | AI wrote the pytest suite (40 tests, none call the LLM; API tests replace the two Groq calls with fakes), the live API smoke tests, and a Playwright script that walks the demo in a real browser. | Tests run with the API key blanked to prove no LLM calls happen. Accuracy is reported only on unseen test + holdout tickets, and the threshold was tuned on a separate split. |
| **Documentation** | AI drafted the architecture doc, rendered and validated the Mermaid diagrams, captured screenshots, and wrote the user manual, README and presentation. | The team reviewed the docs for accuracy; numbers in the docs come from actual runs (`docs/sample_output/`). |

**Lessons learned**
- **Live end-to-end checks catch what unit tests can't.** The model deprecation and the learning loop's dependence on the subcategory were both found that way.
- **LLM output varies between runs, even at temperature 0.** Subcategory accuracy moved between 0.7 and 0.8, so we report the range instead of a single number.
- **Keep the LLM's role narrow and checkable.** It picks a label from a closed list and writes text that must cite its sources; code validates both.
