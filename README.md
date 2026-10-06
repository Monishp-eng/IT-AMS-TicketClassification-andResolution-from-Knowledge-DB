# Ticket Resolution Assistant

**TCS-SASTRA Academy Connect Hackathon, Use Case #2: IT AMS Ticket Classification and Resolution from a Knowledge DB**

Users raise IT tickets in plain language. The assistant classifies each ticket, finds the best knowledge-base (KB) articles with a **hybrid RAG score**, and either:
- **auto-resolves** it with an answer in which every step cites its KB source, or
- routes it to a **support analyst**, who can ask the user one clarifying question on the same ticket, regenerate the suggested draft, approve it, and save it as a new KB article so similar tickets are auto-resolved next time.

Admins get **spike alerts** when many same-type tickets arrive at once, and an **evaluation dashboard** that measures accuracy on unseen tickets.

![Architecture](docs/architecture.png)

## Features

| Area | What it does |
|---|---|
| Classification | Groq LLM picks a category and subcategory from a closed list (5 × 11) and maps them to the owning team, with a confidence and a one-sentence reason. Off-list answers fall back to a keyword match. |
| Hybrid retrieval | TF-IDF similarity + keyword overlap + error code + category + application, combined into one weighted score per article (top 3 kept) |
| Grounded answers | Answers use **only** the top-3 articles. A step citing anything else is dropped, and if no cited step remains the ticket goes to an analyst |
| Analyst workflow | Review queue (table) of unmatched tickets. For each one the analyst either **asks the user one question** (status `AWAITING_USER`; the user's answer re-runs the pipeline and the ticket returns to the top of the queue) or **resolves** it: regenerate the draft for the chosen category, edit, **Approve & send**. The admin gets a copy with the team |
| Role-based access | JWT login (bcrypt passwords). User, analyst and admin each see only their view; the API enforces 401/403; users see only their own tickets. For role `user` the API returns a separate `UserTicketView`: **no scores, evidence, matched terms, confidence, contradiction, KB ids or drafts** |
| Resilience | Groq failures return a readable **HTTP 502** ("AI service unavailable"), never a crash, and nothing is half-saved |

### Unique features
| Feature | Why it matters |
|---|---|
| **Evidence heatmap** (analyst/admin) | The top 3 articles, all 5 score components as bars, the matched terms, and the threshold line with pass/fail, so every decision can be explained |
| **Resolution lineage** | Every grounded step cites `KB-001 §Steps` for analysts; users get the same steps in plain form plus one line, *"Based on knowledge article: <title>"* |
| **Missing-information detective** | Rule-based checks tell the user what to add (error code, app, when it started, impact, detail), which speeds up analyst handling |
| **Contradiction detection** | If two retrieved articles give conflicting instructions, the analyst sees a "sources disagree" notice |
| **Spike alerts** | 6+ tickets of the same type within 30 minutes trigger an OPEN alert for the admin ("something may be broken"), with a **Mark team notified** button |
| **Clarifying-question loop** | One analyst question per ticket; the user answers on the same ticket number, the pipeline re-runs on description + answer, and a grounded draft is prepared for approval (never auto-sent) |
| **Learning loop** | An analyst's approved reply can be saved as a KB article; the index rebuilds instantly and the next similar ticket is auto-resolved from it |

## Stack
| Layer | Tech |
|---|---|
| Frontend | React 19 (Vite), Axios, plain CSS (no UI library); neutral service-desk styling, system fonts, no emojis |
| Backend | Python 3.11+, FastAPI, Uvicorn |
| Database | PostgreSQL + SQLAlchemy 2.0 |
| LLM | Groq `openai/gpt-oss-120b` (set via `GROQ_MODEL`), temperature 0, JSON mode |
| Retrieval | scikit-learn TF-IDF (unigrams + bigrams) + rule-based signals; no vector DB |
| Auth | JWT (PyJWT, HS256) + bcrypt |

## Architecture
A **modular monolith**: one FastAPI app, one PostgreSQL database, one deploy.
- **Modules:** `auth`, `tickets`, `analyst`, `admin`, `evaluation` and the internal `pipeline` (the RAG engine).
- **Layers in every module:** a thin `router.py` (validate, check role, call the service), then `service.py` (business logic), then the shared `core/` (config, db, models, security, exceptions).
- **Module boundaries:** modules call each other only through public service functions, so any module can later be extracted into a microservice.

Full details, three Mermaid diagrams (system, ticket flow, ER) and the scoring rationale are in **[docs/architecture.md](docs/architecture.md)**.

**Hybrid score:**
```
R = 0.35·S_tfidf + 0.25·S_keyword + 0.15·S_errorcode + 0.15·S_category + 0.10·S_app      auto-resolve if R ≥ 0.35
```

![Ticket flow](docs/ticket-flow.png)

## Run

### 1. Database (once)
```bash
psql -U postgres -c "CREATE DATABASE ticketdb;"
```

### 2. Backend
```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # set GROQ_API_KEY and the password in DATABASE_URL
uvicorn app.main:app --reload --port 8000         # API docs: http://localhost:8000/docs
```
On first start the backend creates the 6 tables, seeds 4 demo users + 15 KB articles, and builds the search index.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev                                       # http://localhost:5173
```

### Useful commands (from `backend/`)
```bash
pytest                                    # 40 tests, no AI calls
python scripts/validate_data.py           # check the synthetic data
python -m app.modules.evaluation.tune     # threshold tuning on the tuning split (cached)
```

### Reset database
To start the demo from a clean state (the seed runs again on startup):
```bash
# stop the backend first (Ctrl+C)
psql -U postgres -c "DROP DATABASE IF EXISTS ticketdb WITH (FORCE);"
psql -U postgres -c "CREATE DATABASE ticketdb;"
uvicorn app.main:app --reload --port 8000     # recreates tables, seeds users + articles
```
Users also need to log in again in the browser, since their old ids no longer exist.
A database created before the clarifying-question feature lacks five `tickets` columns (`analyst_question`, `asked_by`, `asked_at`, `user_reply`, `replied_at`); `create_all` never alters existing tables, so reset it once.

## Demo accounts
| username | password | role |
|---|---|---|
| user1 | user123 | user |
| tester1 | tester123 | user |
| analyst1 | analyst123 | analyst |
| admin1 | admin123 | admin |

These are fictional demo credentials for the prototype only. They are documented here and in the user manual only; the sign-in page shows no hints. The step-by-step demo script is in the [User Manual](docs/USER_MANUAL.md#6-demo-script-3-minutes).

## Evaluation results

Synthetic dataset: 15 KB articles and 30 labeled tickets, split into **20 tuning / 8 test / 2 holdout**. The threshold was tuned on the **tuning split only**: 0.30 and 0.35 both scored 100% there, and 0.35 was chosen to stay conservative. The numbers below come from the **10 unseen test + holdout tickets** (`GET /api/evaluate`, full output in [docs/sample_output/evaluation_report.json](docs/sample_output/evaluation_report.json)).

| Metric (test + holdout, threshold 0.35) | Result |
|---|---|
| Category accuracy | **90%** |
| Subcategory accuracy | **70–80%** (varies between runs; the LLM isn't fully deterministic even at temperature 0) |
| Top-1 article accuracy | **87.5%** |
| Top-3 article hit rate | **100%** |
| No-match accuracy (correctly sent to an analyst) | **100%** |
| Match-decision accuracy | **90%** (vs 70% at the plan's default 0.45) |

The single miss is the deliberately ambiguous holdout ticket T-029 ("payroll numbers look off… not sure if the run even finished"). It was classified as a data problem and safely routed to an analyst.

## Tests
- **`pytest`: 40 tests pass with no AI calls.** The API tests run the real app on a throwaway SQLite database with the two Groq calls replaced by fakes, and `GROQ_API_KEY` is blanked. They cover:
  - data integrity (counts, splits, labels, unique ids and error codes);
  - normalization and missing-info rules;
  - retrieval (every clear ticket ranks its article in the top 3, every no-match ticket scores below the threshold);
  - that a ticket fetched as `user1` contains none of the hidden fields (evidence, scores, matched terms, confidence/reason, contradiction, draft, KB ids);
  - the ask → answer → re-analysis → regenerate → approve flow (one question per ticket, owner-only answers, queue ordering);
  - the match-decision rule.
- **End-to-end:** the full demo script, including the clarifying question, was walked in a real browser on PostgreSQL with live Groq calls (Playwright, 25/25 checks). Screenshots are in [docs/screenshots](docs/screenshots).

## Deliverables
| Deliverable | Where |
|---|---|
| Working prototype | `backend/` + `frontend/` (run steps above) |
| Source code | this repository |
| Architecture diagram | [docs/architecture.png](docs/architecture.png), [docs/architecture.md](docs/architecture.md) |
| Sample execution / output | [docs/screenshots/](docs/screenshots), [docs/sample_output/](docs/sample_output) |
| Presentation | [docs/presentation.pptx](docs/presentation.pptx) |
| User manual | [docs/USER_MANUAL.md](docs/USER_MANUAL.md) |
| Prompt log + AI usage across the SDLC | [prompts.md](prompts.md) |

## Team
| Name | Role | Modules / files |
|---|---|---|
| | Core + auth | `backend/app/core/*`, `backend/app/modules/auth/*`, `main.py`, `seed.py` |
| | Data + pipeline | `backend/data/*`, `backend/app/modules/pipeline/*`, `backend/tests/*` |
| | Tickets + analyst + admin | `backend/app/modules/{tickets,analyst,admin}/*` |
| | Evaluation + tuning | `backend/app/modules/evaluation/*` |
| | Frontend | `frontend/src/*` |
| | Docs + presentation | `docs/*`, `prompts.md`, `README.md` |
