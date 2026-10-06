# IMPLEMENTATION PLAN — IT Ticket Classification & Resolution Assistant

> TCS-SASTRA Academy Connect Hackathon — Use Case #2 (IT AMS – Ticket Classification and Resolution from Knowledge DB)
> Time budget: **2 hours**. Build in the phase order below. Each phase ends with a runnable, testable state. Do not skip acceptance checks.

---

## 0. Instructions for Claude Code

- Build exactly what is described here. Do not add LangChain, agents, vector databases, OAuth/SSO providers, Docker, or extra frameworks. Authentication is simple username/password + JWT (Section 5A).
- Prefer simple, readable code over abstractions. This is a 2-hour hackathon prototype.
- All synthetic data must be fictional (no real names, credentials, internal URLs, or personal data).
- Every LLM call uses the Groq Python SDK, `temperature=0`, and JSON mode where structured output is needed.
- After each phase, run the acceptance check listed for that phase before moving on.
- Keep a running log of every prompt used in `prompts.md` (prompt text + version + why it changed). This is a judging criterion.

---

## 1. Product Summary

A support system where users/testers raise IT tickets. The system:

1. Normalizes the ticket and extracts error code and application name.
2. Classifies it into category / subcategory and maps it to a responsible team (Groq).
3. Detects missing information in the ticket.
4. Retrieves the top 3 knowledge-base (KB) articles using a **hybrid weighted score**.
5. **If a reliable match exists** → Groq drafts a resolution grounded only in those articles, with per-step source citations → shown to the user immediately.
6. **If no reliable match** → user sees "Ticket raised – Under evaluation"; Groq drafts a *suggested* reply flagged as not-from-KB; an **Analyst** reviews, edits, adds feedback and approves → reply goes to the user and a copy goes to the **Admin** with the suggested team. Analyst may also save the reply as a new KB article.
7. **Spike detection**: if 6+ tickets with the same category+subcategory arrive within 30 minutes → Admin alert ("something may be broken") → Admin marks the team as notified.
8. An evaluation endpoint reports accuracy on the test + holdout tickets.

### Roles (login with JWT auth — the role in the token decides which view and APIs are allowed)
Every user logs in with username + password. The backend returns a JWT containing the user id and role. The frontend shows only the view for that role, and the backend enforces role checks on every protected route.

| Role | Can do |
|---|---|
| User | Raise ticket, view status and reply with sources, give 👍/👎 |
| Analyst | View UNDER_EVALUATION queue, see AI draft + missing info + evidence, edit, give feedback, approve, optionally save as KB article |
| Admin | View analyst-approved tickets with team, spike alerts (mark notified), add KB article, view evaluation metrics |

### Ticket statuses
- `RESOLVED_AUTO` — KB match, grounded answer sent automatically
- `UNDER_EVALUATION` — no reliable match, waiting for analyst
- `RESOLVED_ANALYST` — analyst approved and sent reply

---

## 2. Tech Stack

| Layer | Tech |
|---|---|
| Frontend | React (Vite) + Axios + plain CSS (no UI library required) |
| Backend | Python 3.11+, FastAPI, Uvicorn |
| Database | PostgreSQL, SQLAlchemy 2.0 (fallback: SQLite via `DATABASE_URL` change only) |
| LLM | Groq Python SDK, model from env `GROQ_MODEL` (default `llama-3.3-70b-versatile`) |
| Retrieval | scikit-learn `TfidfVectorizer` + `cosine_similarity`, Python `re`, set matching |
| Auth | JWT (`PyJWT`, HS256) + password hashing with `bcrypt`, FastAPI `OAuth2PasswordBearer` dependency |
| Optional | `sentence-transformers` (`all-MiniLM-L6-v2`) semantic score — **only if all phases are done** |

### Environment (`backend/.env`)
```
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama-3.3-70b-versatile
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/ticketdb
MATCH_THRESHOLD=0.45
SPIKE_THRESHOLD=6
SPIKE_WINDOW_MINUTES=30
JWT_SECRET=change_me_to_a_long_random_string
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=480
```
Also create `backend/.env.example` with the same keys and no real secret.

### Backend dependencies (`backend/requirements.txt`)
```
fastapi
uvicorn[standard]
groq
scikit-learn
sqlalchemy
psycopg2-binary
python-dotenv
pydantic
PyJWT
bcrypt
python-multipart
```
(`python-multipart` is required for the OAuth2 password form on `/api/auth/login`.)

---

## 3. Project Structure

```
ticket-assistant/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, startup (create tables, seed, build index)
│   │   ├── config.py            # loads .env
│   │   ├── db.py                # engine, SessionLocal, Base
│   │   ├── models.py            # SQLAlchemy models
│   │   ├── schemas.py           # Pydantic request/response models
│   │   ├── seed.py              # loads data/*.json + demo users into DB if empty
│   │   ├── auth.py              # hashing, JWT create/verify, get_current_user, require_role
│   │   ├── routes/
│   │   │   ├── auth.py          # login, me
│   │   │   ├── tickets.py
│   │   │   ├── analyst.py
│   │   │   ├── admin.py
│   │   │   └── evaluate.py
│   │   └── pipeline/
│   │       ├── normalize.py
│   │       ├── classify.py      # Groq call #1
│   │       ├── missing_info.py
│   │       ├── retrieve.py      # hybrid scorer + index
│   │       ├── draft.py         # Groq call #2 (grounded) + suggested draft
│   │       ├── spike.py
│   │       ├── groq_client.py   # single shared client + safe JSON call helper
│   │       └── run.py           # orchestrates the full pipeline for one ticket
│   ├── data/
│   │   ├── categories.json
│   │   ├── articles.json
│   │   └── tickets.json
│   ├── requirements.txt
│   ├── .env.example
│   └── tests/
│       └── test_pipeline.py
├── frontend/
│   ├── src/
│   │   ├── api.js               # axios instance + JWT interceptor
│   │   ├── AuthContext.jsx      # token, current user, login/logout
│   │   ├── App.jsx              # login gate + role-based view
│   │   ├── pages/LoginPage.jsx
│   │   ├── pages/UserView.jsx
│   │   ├── pages/AnalystView.jsx
│   │   ├── pages/AdminView.jsx
│   │   ├── components/EvidenceHeatmap.jsx
│   │   ├── components/StatusBadge.jsx
│   │   └── styles.css
│   └── package.json
├── docs/
│   ├── architecture.md          # Mermaid architecture diagram
│   └── USER_MANUAL.md
├── prompts.md
└── README.md
```

---

## 4. Synthetic Data (Phase 1)

### 4.1 `categories.json` — 5 categories, each with subcategories and owning team
| Category | Subcategories | Team |
|---|---|---|
| Access | Login failure, Password reset, Permission denied | IAM Team |
| Performance | Slow response, Timeout | Infrastructure Team |
| Batch Job | Job failed, Job delayed | Batch Operations Team |
| Interface | API error, File transfer failed | Integration Team |
| Data | Incorrect data, Missing records | Data Support Team |

Format:
```json
[{"category": "Access", "team": "IAM Team", "subcategories": ["Login failure", "Password reset", "Permission denied"]}]
```

### 4.2 Fictional applications (use consistently)
`HR Portal`, `PayFlow Payroll`, `OrderHub`, `InvenTrack`, `ClaimDesk`

### 4.3 `articles.json` — exactly 15 KB articles
Cover all 5 categories (3 per category). Schema:
```json
{
  "id": "KB-001",
  "title": "Invalid session error on HR Portal login",
  "category": "Access",
  "subcategory": "Login failure",
  "app": "HR Portal",
  "error_codes": ["AUTH-401"],
  "keywords": ["login", "session", "sso", "invalid", "expired"],
  "symptoms": "...",
  "cause": "...",
  "prerequisites": "...",
  "steps": ["Step 1 ...", "Step 2 ...", "Step 3 ..."],
  "escalation": "Escalate to IAM Team if ... "
}
```
Error code format: `PREFIX-NNN` (e.g. `AUTH-401`, `PERF-504`, `BATCH-210`, `API-502`, `DATA-404`). Each article has 1–2 error codes, 4–8 lowercase keywords, 3–5 steps.

### 4.4 `tickets.json` — exactly 30 labeled tickets
Schema:
```json
{
  "id": "T-001",
  "description": "Since morning I can't log into HR Portal, it keeps saying invalid session AUTH-401",
  "app": "HR Portal",
  "error_text": "AUTH-401",
  "expected_category": "Access",
  "expected_subcategory": "Login failure",
  "expected_article": "KB-001",
  "split": "tuning"
}
```
- For no-match tickets use `"expected_article": null`.
- Split: **20 `tuning`**, **8 `test`**, **2 `holdout`**.
- Mix across the set:
  - ~14 clear tickets (error code + app present)
  - ~8 paraphrased tickets (different wording, sometimes no error code)
  - ~4 vague tickets (missing app or error code)
  - ~4 no-match tickets (problems not covered by any article) — at least 1 in test, both holdout tickets must be ambiguous or no-match
- Include **at least 6 tickets with the same category+subcategory** (e.g. Batch Job / Job failed on PayFlow Payroll) so spike detection can be demoed by submitting them quickly.

**Acceptance:** JSON files load with `json.load`; 15 articles; 30 tickets; split counts 20/8/2; every `expected_article` is null or an existing article id.

---

## 5. Database Schema (Phase 2)

### `users`
| column | type |
|---|---|
| id | int PK |
| username | text unique |
| full_name | text |
| password_hash | text (bcrypt) |
| role | text (`user` / `analyst` / `admin`) |
| created_at | timestamp |

### `articles`
| column | type |
|---|---|
| id | text PK (e.g. KB-001) |
| title, category, subcategory, app | text |
| error_codes, keywords | JSON (list) |
| symptoms, cause, prerequisites, escalation | text |
| steps | JSON (list) |
| source | text — `seed` or `analyst` |
| created_at | timestamp |

### `tickets`
| column | type |
|---|---|
| id | text PK (generated `T-` + 4 digits for new tickets) |
| created_by | FK users.id — the user who raised the ticket |
| approved_by | FK users.id nullable — the analyst who approved |
| description | text |
| app | text nullable |
| error_code | text nullable |
| normalized_text | text |
| category, subcategory, team | text |
| classification_confidence | float |
| classification_reason | text |
| missing_info | JSON (list of strings) |
| status | text (RESOLVED_AUTO / UNDER_EVALUATION / RESOLVED_ANALYST) |
| top_score | float |
| ai_draft | text — grounded answer or suggested draft |
| draft_is_grounded | bool |
| final_reply | text nullable — what the user sees |
| analyst_feedback | text nullable |
| sent_to_admin | bool default false |
| alert_id | int nullable |
| created_at, updated_at | timestamp |

### `retrieval_results`
| column | type |
|---|---|
| id | int PK |
| ticket_id | FK tickets.id |
| article_id | FK articles.id |
| rank | int (1–3) |
| r_total, s_tfidf, s_keyword, s_errorcode, s_category, s_app | float |
| matched_terms | JSON (list) — for heatmap word highlighting |

### `feedback`
| column | type |
|---|---|
| id | int PK |
| ticket_id | FK |
| user_id | FK users.id |
| rating | text (`up` / `down`) |
| created_at | timestamp |

### `alerts`
| column | type |
|---|---|
| id | int PK |
| category, subcategory, team | text |
| ticket_count | int |
| ticket_ids | JSON (list) |
| status | text (`OPEN` / `TEAM_NOTIFIED`) |
| created_at | timestamp |

On startup (`main.py`): create tables, run `seed.py` (insert articles only if `articles` table is empty; insert demo users only if `users` table is empty — **do not** insert the 30 labeled tickets as live tickets; they are only used by `/evaluate`), then build the retrieval index.

**Acceptance:** `uvicorn app.main:app --reload` starts; tables exist; 15 rows in `articles`; 4 demo users exist with hashed passwords.

---

## 5A. Authentication (Phase 2)

### Demo users (seeded, fictional — list them in README and USER_MANUAL)
| username | password | role |
|---|---|---|
| user1 | user123 | user |
| tester1 | tester123 | user |
| analyst1 | analyst123 | analyst |
| admin1 | admin123 | admin |

Passwords are stored only as bcrypt hashes. These are demo credentials for the prototype only.

### `app/auth.py`
- `hash_password(plain) -> str` and `verify_password(plain, hashed) -> bool` using `bcrypt`.
- `create_access_token(user) -> str`: JWT payload `{"sub": str(user.id), "username", "role", "exp"}`, signed with `JWT_SECRET` / `JWT_ALGORITHM`, expiry `JWT_EXPIRE_MINUTES`.
- `get_current_user` dependency: reads `Authorization: Bearer <token>` via `OAuth2PasswordBearer(tokenUrl="/api/auth/login")`, decodes and verifies the JWT, loads the user. Expired or invalid token → HTTP 401.
- `require_role(*roles)` dependency factory: returns the current user if the role is allowed, otherwise HTTP 403.

### Rules
- All routes except `/api/auth/login` and `/api/health` require a valid token.
- A `user` can only see and give feedback on **their own** tickets (filter by `created_by`; another user's ticket id → 404).
- `analyst` routes require role `analyst` or `admin`.
- `admin` routes require role `admin`.
- Store `created_by` on ticket creation and `approved_by` on analyst approval from the token's user, never from the request body.
- Never return `password_hash` in any response.

**Acceptance:** login with `user1` returns a token; calling `/api/analyst/queue` with that token returns 403; calling it with `analyst1`'s token returns 200; calling any protected route without a token returns 401.

---

## 6. Pipeline Modules (Phase 3)

### 6.1 `normalize.py`
`normalize(description: str, app: str | None, error_text: str | None) -> dict`
- `text`: lowercase, strip, collapse whitespace, remove non-alphanumeric except `-`.
- `error_code`: first match of regex `\b[A-Z]{2,6}-\d{3,5}\b` searched in `error_text` then in original `description` (case-insensitive, return uppercase).
- `app`: use provided app if given; otherwise detect any known app name (case-insensitive) in the description; else `None`.
- Return `{"text", "error_code", "app"}`.

### 6.2 `groq_client.py`
- One shared `Groq` client.
- `chat_json(system: str, user: str) -> dict`: calls `chat.completions.create` with `temperature=0`, `response_format={"type": "json_object"}`, parses JSON. On API error or invalid JSON, retry once, then raise a clear exception. Routes must catch it and return HTTP 502 with a readable message — never crash the server.

### 6.3 `classify.py` — Groq call #1
`classify(text, app, error_code, categories) -> dict`
- System prompt includes the full category/subcategory list and instructs: pick only from the list; return JSON `{"category", "subcategory", "confidence" (0–1), "reason" (one sentence)}`.
- Validate the output: if category/subcategory not in the list, fall back to the closest valid category by keyword or set `confidence` to 0.0 and category to the most likely valid value.
- Map category → team from `categories.json`.

### 6.4 `missing_info.py`
`detect_missing(norm, description) -> list[str]`
Rule-based checks:
- No error code → `"Error code / error message"`
- No app → `"Application name"`
- No time words (regex for `today|yesterday|since|morning|am|pm|\d{1,2}:\d{2}|hour|minute`) → `"When the issue started"`
- No impact words (`users|everyone|team|all|only me|blocked|cannot work`) → `"Number of users affected / business impact"`
- Description under 8 words → `"More detailed description"`

### 6.5 `retrieve.py` — Hybrid retrieval
Weights (must sum to 1.0):
```
R = 0.35·S_tfidf + 0.25·S_keyword + 0.15·S_errorcode + 0.15·S_category + 0.10·S_app
```
| Score | Definition (all in 0–1) |
|---|---|
| S_tfidf | cosine similarity between ticket text and article document (title + symptoms + cause + keywords + steps), TF-IDF with `stop_words="english"`, `ngram_range=(1,2)` |
| S_keyword | (# article keywords present in ticket text) / (# article keywords) |
| S_errorcode | 1.0 if ticket error code ∈ article error_codes else 0.0 |
| S_category | 1.0 if same category AND subcategory; 0.5 if same category only; else 0.0 |
| S_app | 1.0 if ticket app == article app; else 0.0 |

Implementation:
- `class RetrievalIndex` with `build(articles)` and `search(norm, classification, top_k=3) -> list[dict]`.
- Each result dict: `article_id, title, r_total, s_tfidf, s_keyword, s_errorcode, s_category, s_app, matched_terms` (keywords + error code that matched).
- Global singleton index, built at startup and **rebuilt whenever a KB article is added**.

### 6.6 Confidence & no-match decision (in `run.py`)
- `is_match = top_result.r_total >= MATCH_THRESHOLD` (default 0.45, tuned in Phase 7).
- Additionally treat as no-match if the grounded draft returns `NO_RELIABLE_MATCH`.

### 6.7 `draft.py` — Groq call #2
**`grounded_draft(ticket_text, top_articles) -> dict`** (match case)
- Pass only the top 3 articles (id, title, prerequisites, steps, escalation).
- System prompt rules:
  - Use ONLY the provided articles. Do not add steps that are not in them.
  - Write a short friendly reply to the user, then numbered steps.
  - End every step with its source in the form `[KB-001 §Steps]` or `[KB-001 §Prerequisites]` / `§Escalation`.
  - If the articles do not address the problem, return `{"status": "NO_RELIABLE_MATCH"}`.
- Return JSON `{"status": "OK", "reply": "...", "steps": [{"text": "...", "source": "KB-001 §Steps"}], "contradiction": null | "short description"}`.
- **Contradiction detection** (same call): instruct the model that if two provided articles give conflicting instructions for this ticket, describe the conflict in `contradiction`; otherwise `null`.

**`suggested_draft(ticket_text, classification, missing_info) -> str`** (no-match case)
- Groq writes a polite reply the analyst can edit: acknowledges the issue, lists the missing info to request, and gives generic safe first checks. Prefix the stored draft with `⚠️ AI-suggested — not from Knowledge Base. Verify before sending.` (the prefix is shown to the analyst only, never to the user).

### 6.8 `spike.py`
`check_spike(db, ticket) -> alert | None`
- Count tickets with the same category+subcategory created within the last `SPIKE_WINDOW_MINUTES`.
- If count ≥ `SPIKE_THRESHOLD` and there is no `OPEN` alert for that category+subcategory in the window → create alert with ticket_ids and team.
- If an OPEN alert already exists → append ticket id and increment count.
- Link `ticket.alert_id`.

### 6.9 `run.py` — orchestration for one ticket
```
1. norm = normalize(...)
2. cls = classify(...)
3. missing = detect_missing(...)
4. results = index.search(norm, cls)
5. save ticket + retrieval_results
6. if results[0].r_total >= threshold:
       d = grounded_draft(...)
       if d.status == OK: status=RESOLVED_AUTO, final_reply = reply + steps, draft_is_grounded=True
       else: go to no-match path
   no-match path:
       status=UNDER_EVALUATION, final_reply=None,
       ai_draft = suggested_draft(...), draft_is_grounded=False
7. check_spike(...)
8. return full ticket response
```

**Acceptance:** `tests/test_pipeline.py` runs (`pytest`) and checks: normalize extracts `AUTH-401`; retrieval weights sum to 1.0; a clear ticket ranks its expected article in top 3; a no-match ticket's top score is below threshold (retrieval-only tests must not call Groq).

---

## 7. API (Phase 4)

Enable CORS for `http://localhost:5173` (allow the `Authorization` header).

| Method | Route | Access | Body | Returns |
|---|---|---|---|---|
| POST | `/api/auth/login` | public | form `username`, `password` | `{access_token, token_type: "bearer", user: {id, username, full_name, role}}`; wrong credentials → 401 |
| GET | `/api/auth/me` | any logged-in | – | current user (no password hash) |
| POST | `/api/tickets` | user, analyst, admin | `{description, app?, error_text?}` | Full ticket view (see below); `created_by` = token user |
| GET | `/api/tickets` | user (own only); analyst/admin (all) | – | List of tickets, newest first |
| GET | `/api/tickets/{id}` | owner, analyst, admin | – | Full ticket view |
| POST | `/api/tickets/{id}/feedback` | owner only | `{rating: "up"|"down"}` | ok |
| GET | `/api/analyst/queue` | analyst, admin | – | UNDER_EVALUATION tickets with ai_draft, missing_info, classification, top 3 evidence |
| POST | `/api/analyst/{id}/approve` | analyst, admin | `{final_reply, analyst_feedback, category?, subcategory?, save_as_kb: bool, kb_title?}` | Ticket → RESOLVED_ANALYST, `sent_to_admin=true`, `approved_by` = token user; if `save_as_kb`, create article (source=`analyst`, keywords auto-extracted from the reply — top TF-IDF terms or simple frequency, steps split by line) and rebuild index |
| GET | `/api/admin/escalations` | admin | – | Tickets with `sent_to_admin=true` (team, category, analyst feedback, approved_by name) |
| GET | `/api/admin/alerts` | admin | – | Alerts newest first |
| POST | `/api/admin/alerts/{id}/notify` | admin | – | status → TEAM_NOTIFIED |
| GET | `/api/admin/articles` | admin | – | All KB articles |
| POST | `/api/admin/articles` | admin | article fields | Create article, rebuild index |
| GET | `/api/evaluate` | admin | – | Evaluation report (Phase 7) |
| GET | `/api/health` | public | – | `{status: "ok"}` |

**Full ticket view (user-facing fields)**: `id, description, status, category, subcategory, team, missing_info, final_reply (null if under evaluation), steps with sources, evidence (top 3 with all score components + matched_terms), contradiction, created_at`.
**User view must never show** `ai_draft` for UNDER_EVALUATION tickets.

**Acceptance:** Using `/docs` (Swagger, "Authorize" button with the demo users): as `user1` create a clear ticket → RESOLVED_AUTO with cited steps; create a no-match ticket → UNDER_EVALUATION with null final_reply; as `analyst1` approve it → RESOLVED_ANALYST; as `admin1` it appears in `/admin/escalations`; `tester1` cannot see `user1`'s tickets.

---

## 8. Frontend (Phase 5)

Base API URL from `VITE_API_URL` (default `http://localhost:8000/api`). Auto-refresh lists every 5 seconds in Analyst and Admin views.

### Auth flow
- `AuthContext.jsx`: holds `token` and `user`; `login(username, password)` posts form data to `/api/auth/login`, stores the token in `localStorage` (wrap in try/catch), then calls `/api/auth/me`; `logout()` clears it.
- `api.js`: axios instance whose request interceptor adds `Authorization: Bearer <token>`; response interceptor on 401 → logout and return to the login page.
- On app load, if a stored token exists, call `/api/auth/me` to restore the session; if it fails, show login.
- `LoginPage.jsx`: username + password form, error message on wrong credentials, and a small "Demo accounts" hint listing the four seeded users.
- `App.jsx`: if not logged in → `LoginPage`. If logged in → header with app title "Ticket Resolution Assistant", the user's name and role badge, and a Logout button; render `UserView` for role `user`, `AnalystView` for `analyst`, `AdminView` for `admin`. No role dropdown — the role comes from the token.

### UserView
- Form: description (textarea, required), application (dropdown of the 5 fictional apps + "Not sure"), error message (optional). Submit button with loading state.
- After submit and in "My tickets" list, each ticket card shows:
  - `StatusBadge`: green "Resolved" (AUTO or ANALYST), amber "Under evaluation"
  - Category / subcategory / team
  - If resolved: reply + numbered steps, each with a small source chip (`KB-001 §Steps`) — **Resolution lineage**
  - If under evaluation: text "Ticket raised – Under evaluation. Our support analyst will respond soon."
  - Missing info notice: "To help us faster, please add: …" — **Missing information detective**
  - 👍 / 👎 buttons on resolved tickets
  - Expandable "Why this answer?" → `EvidenceHeatmap`

### AnalystView
- Queue list of UNDER_EVALUATION tickets.
- Selecting a ticket shows: description, classification (editable category/subcategory dropdowns) with confidence and reason, missing info, top 3 evidence heatmap (to show why no article matched), the AI suggested draft with the ⚠️ warning banner.
- Editable textarea prefilled with the draft (without the warning prefix), feedback textarea, checkbox "Save as new KB article" + title input, **Approve & Send** button.

### AdminView (tabs)
1. **Spike Alerts** — cards: category/subcategory, team, ticket count, ticket ids, time; red if OPEN; "Mark team notified" button.
2. **Escalations** — table of analyst-approved tickets: id, category, team, analyst feedback, time.
3. **Knowledge Base** — list of articles (seed vs analyst-added badge) + simple add-article form.
4. **Evaluation** — button "Run evaluation" → shows metrics cards and a per-ticket results table.

### EvidenceHeatmap component
For each of the top 3 articles: title, total R, and five horizontal bars (TF-IDF, Keyword, Error code, Category, App) with width = score × 100% and color intensity by value; plus matched terms shown as highlighted chips. Show the threshold line/value and whether it passed.

**Acceptance:** Login works for all three roles and each sees only its own view; full demo works in the browser for match, no-match → analyst approve, and spike (submit 6 same-type tickets quickly → alert appears in Admin).

---

## 9. Evaluation (Phase 6)

`GET /api/evaluate` runs the pipeline (without saving to the live tickets table) over tickets with split `test` and `holdout` only, and returns:

```json
{
  "evaluated": 10,
  "category_accuracy": 0.9,
  "subcategory_accuracy": 0.8,
  "top3_article_hit_rate": 0.88,
  "top1_article_accuracy": 0.75,
  "no_match_accuracy": 1.0,
  "threshold": 0.45,
  "results": [{"id": "T-021", "expected_category": "...", "predicted_category": "...", "expected_article": "...", "top3": ["KB-..."], "top_score": 0.62, "decision": "MATCH", "correct": true}]
}
```
Definitions:
- `top3_article_hit_rate`: among tickets with a non-null expected_article, fraction where it appears in top 3.
- `no_match_accuracy`: among tickets with expected_article = null, fraction decided as NO MATCH.
- Cache Groq classification results in memory by ticket id during one evaluation run to save calls.

---

## 10. Threshold Tuning (Phase 7)

Create `backend/app/tune.py` (CLI: `python -m app.tune`):
- Runs retrieval on the **tuning** split only (classification from Groq, cached to `data/tuning_cache.json` so reruns are free).
- Tries thresholds from 0.25 to 0.70 in steps of 0.05; for each, computes accuracy of the match/no-match decision (match correct = expected article in top 3 and score ≥ threshold; no-match correct = expected null and score < threshold).
- Prints a table and the best threshold. Update `MATCH_THRESHOLD` in `.env` manually with the best value.
- Report evaluation numbers only from test + holdout (never tuning) in the presentation.

---

## 11. Documentation & Deliverables (Phase 8)

- `docs/architecture.md`: Mermaid flowchart of: React UI (User/Analyst/Admin) → FastAPI → Pipeline (normalize → classify [Groq] → missing info → hybrid retrieval [TF-IDF + keyword + error code + category + app] → threshold → grounded draft [Groq] / analyst queue) → PostgreSQL; plus spike detector → admin alerts; plus "save as KB" loop back to the index.
- `docs/USER_MANUAL.md`: setup steps; one section per role with what to click; demo script (below).
- `prompts.md`: final versions of the classification, grounded draft and suggested draft prompts, plus the prompts used to generate synthetic data and to build the app.
- `README.md`: features, stack, setup, run commands, evaluation results table.

### Run commands (put in README)
```
# backend
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # add GROQ_API_KEY
uvicorn app.main:app --reload --port 8000

# frontend
cd frontend
npm install
npm run dev
```

### Demo script (3 minutes)
Use two browser windows (one normal, one incognito) so you can stay logged in as two roles at once.
0. **Login** as `user1` — show that the login decides the view.
1. **User**: submit a clear ticket (e.g. HR Portal AUTH-401) → instantly Resolved with cited steps; open "Why this answer?" heatmap.
2. **User**: submit a vague ticket → show missing-info detective prompt.
3. **User**: submit a no-match ticket → "Under evaluation".
4. **Analyst** (login as `analyst1`): open it, see ⚠️ AI-suggested draft + evidence showing why nothing matched, edit, tick "Save as new KB article", approve.
5. **User**: ticket now Resolved. Resubmit a similar ticket → now auto-resolved from the new article (learning loop).
6. **User**: submit 6 Batch Job / Job failed tickets quickly → **Admin** (login as `admin1`) sees spike alert → Mark team notified.
7. **Admin → Evaluation**: show accuracy metrics on test + holdout.

---

## 12. Phase Order & Time Budget

| Phase | Work | Target time |
|---|---|---|
| 1 | Synthetic data (categories, 15 articles, 30 tickets) | 0:00–0:15 |
| 2 | Backend skeleton, config, DB models, seed, JWT auth + demo users | 0:15–0:30 |
| 3 | Pipeline modules + run.py + retrieval tests | 0:30–0:57 |
| 4 | API routes with role protection | 0:57–1:10 |
| 5 | React UI (login + 3 views + heatmap) | 1:10–1:35 |
| 6 | Evaluation endpoint | 1:35–1:42 |
| 7 | Threshold tuning | 1:42–1:47 |
| 8 | Docs, diagram, prompts.md, README | 1:47–2:00 |

If time runs short, cut in this order (last = cut first): optional semantic score → contradiction detection → KB tab add-article form (keep analyst "save as KB") → auto-refresh. **Never cut**: hybrid retrieval, grounded draft with citations, no-match → analyst flow, spike alert, evaluation.

---

## 13. Definition of Done

- [ ] JWT login for user / analyst / admin; each role sees only its view; protected routes return 401 without a token and 403 for the wrong role
- [ ] Users see only their own tickets
- [ ] Clear ticket → RESOLVED_AUTO with every step citing a KB source
- [ ] No-match ticket → user sees "Under evaluation", never the unverified draft
- [ ] Analyst can edit, give feedback, approve → user gets reply, admin gets copy with team
- [ ] Saving as KB article makes a similar new ticket auto-resolve
- [ ] 6 same-type tickets within 30 min → admin spike alert
- [ ] Evidence heatmap shows all 5 score components and matched terms
- [ ] Missing information shown to user and analyst
- [ ] `/api/evaluate` returns metrics on test + holdout only
- [ ] Groq failures return a readable error, server does not crash
- [ ] README, architecture diagram, user manual, prompts.md present
