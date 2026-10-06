# Architecture

Ticket Resolution Assistant: IT ticket classification and resolution from a knowledge base (TCS-SASTRA hackathon, Use Case #2).

![System architecture](architecture.png)

## 1. Modular monolith, layered

The system is **one FastAPI application, one PostgreSQL database, one deploy** (uvicorn). There are no microservices. The backend is split into independent **modules**, and each module has the same three **layers**:

```
router.py    API layer (thin)    validate input (Pydantic) → check role (JWT) → call one service → return a schema
service.py   business logic      every decision, DB reads/writes, calls to other modules' public services
core/        shared foundation   config, db session, SQLAlchemy models, security (JWT/bcrypt), exceptions
```

| Module | Responsibility | Routes |
|---|---|---|
| `auth` | Login with username + password → JWT; current user | `/api/auth` |
| `tickets` | Raise, list and view tickets; helpful yes/no feedback; answer the analyst's question; owner-only access; role-based view (`UserTicketView` for users) | `/api/tickets` |
| `analyst` | Review queue (user replies first); ask the user one question; regenerate the draft; approve & send; save the reply as a KB article | `/api/analyst` |
| `admin` | Escalations, spike alerts (notify team), knowledge-base management | `/api/admin` |
| `evaluation` | Accuracy report on test + holdout; threshold-tuning CLI (`tune.py`) | `/api/evaluate` |
| `pipeline` | RAG engine: normalize → classify → missing info → retrieve → draft → spike | *(internal, no routes)* |

**Rules the code follows**

1. **Routers hold no business logic.** Each endpoint is a few lines: dependencies for the DB session and role, then one service call.
2. **Modules talk only through public service functions.** For example, `tickets.service` calls `pipeline.service.process_ticket()`, and `analyst`/`admin` call `pipeline.service.rebuild_index()`. No module imports another module's router or private helpers.
3. **Shared code lives only in `core/`.** Services raise `core.exceptions` errors (`NotFoundError`, `BadRequestError`, `GroqError`, …) instead of HTTP errors. Handlers in `main.py` map them to 404/400/502. An LLM failure therefore becomes a readable **HTTP 502**, never a crash, and nothing is half-saved.

Any module (e.g. pipeline) can be extracted into a microservice later because modules only talk through service functions.

## 2. System architecture

```mermaid
flowchart TB
    subgraph UI["React UI (Vite) — one view per role, chosen by the JWT"]
        direction LR
        U["User view"] ~~~ A["Analyst view"] ~~~ AD["Admin view"]
    end
    subgraph RT["FastAPI module routers — thin: validate · role check · call service"]
        direction LR
        R1["/api/auth"] ~~~ R2["/api/tickets"] ~~~ R3["/api/analyst"] ~~~ R4["/api/admin"] ~~~ R5["/api/evaluate"]
    end
    subgraph SV["Services — business logic"]
        direction LR
        S1[auth] ~~~ S2[tickets] ~~~ S3[analyst] ~~~ S4[admin] ~~~ S5[evaluation]
    end
    subgraph PL["pipeline.service — RAG engine (public functions only)"]
        direction LR
        P1[normalize] --> P2["classify<br/>(Groq #1)"] --> P3[missing info] --> P4["hybrid retrieval<br/>TF-IDF index"] --> P5["draft<br/>(Groq #2)"] --> P6[spike check]
    end
    DB[("PostgreSQL · ticketdb<br/>6 tables")]
    LLM{{"Groq LLM<br/>gpt-oss-120b · JSON · temp 0"}}

    UI -->|"axios + Bearer JWT"| RT --> SV
    SV -->|"process_ticket() · run_pipeline() · rebuild_index()"| PL
    SV --> DB
    PL --> DB
    PL -->|"chat_json()"| LLM
```

## 3. Ticket flow

```mermaid
flowchart TD
    T([User raises a ticket]) --> N["1 · Normalize<br/>clean text · error code regex · app detection"]
    N --> C["2 · Classify (Groq #1)<br/>category / subcategory → team · confidence · reason"]
    C --> M["3 · Missing-info detective<br/>error code? app? when? impact? detail?"]
    M --> R["4 · Hybrid retrieval<br/>top-3 KB articles with 5 score components"]
    R --> D{"top score R ≥ 0.35?"}
    D -->|yes| G["5a · Grounded draft (Groq #2)<br/>only top-3 articles · every step cites KB-xxx §Section<br/>+ contradiction check"]
    G -->|"OK"| AUTO(["RESOLVED_AUTO<br/>user sees reply + plain steps + source article title"])
    G -->|"NO_RELIABLE_MATCH"| Q
    D -->|no| Q["5b · Suggested draft (Groq #2)<br/>not from KB, analyst only"]
    Q --> UE(["UNDER_EVALUATION<br/>user sees 'Under evaluation'"])
    UE --> AN["Analyst reviews evidence + scores,<br/>fixes category"]
    AN -->|"Ask the user (once)"| AW(["AWAITING_USER<br/>question shown on the same ticket"])
    AW -->|"user answers"| RR["Re-run pipeline on description + answer<br/>new evidence + draft (grounded if R ≥ 0.35, never auto-sent)"]
    RR -->|"User replied, top of queue"| UE
    AN -->|"Approve & send"| RA(["RESOLVED_ANALYST<br/>reply to user · copy to admin with team"])
    AN -->|"Save as KB article"| KB[(New KB article)]
    KB -->|"rebuild_index()"| R
    AUTO & UE --> S{"6 · Spike check<br/>≥ 6 same category+subcategory in 30 min?"}
    S -->|yes| AL(["OPEN alert → Admin<br/>'something may be broken' → Mark team notified"])
```

The **clarifying-question loop**: the analyst may ask the user **one** question. The ticket keeps its number and waits in `AWAITING_USER`. The user's answer is appended to the description (`"

Additional details: …"`) and the pipeline re-runs: classification, evidence rows, missing info and the draft are all replaced. A grounded result is stored as a draft for the analyst, never auto-sent. **Regenerate draft** re-runs retrieval and the draft with the analyst's category/subcategory, skipping Groq call #1.

The **learning loop**: when an analyst saves an approved reply as a KB article, the in-memory index is rebuilt, and the next similar ticket is auto-resolved with steps citing the new article.

## 4. Hybrid RAG scoring

Each of the top-3 candidate articles gets a weighted score in [0, 1]:

```
R = 0.35·S_tfidf + 0.25·S_keyword + 0.15·S_errorcode + 0.15·S_category + 0.10·S_app
```

| Signal | Weight | Definition | Why it exists |
|---|---|---|---|
| **S_tfidf** | 0.35 | Cosine similarity of TF-IDF vectors (unigrams + bigrams, English stop words removed), computed between the ticket text and the article's title + symptoms + cause + keywords + steps | The main **semantic overlap** signal: it catches paraphrased tickets that share vocabulary but not exact keywords |
| **S_keyword** | 0.25 | Fraction of the article's curated keywords found in the ticket (whole words, plurals allowed) | **Precision.** Curated keywords are the terms support staff actually use, and they reward tickets that hit the article's core vocabulary |
| **S_errorcode** | 0.15 | 1 if the ticket's error code (e.g. `AUTH-401`) is one of the article's codes | Error codes are the **most reliable identifier** of a known issue. The weight stays moderate so tickets without a code can still match |
| **S_category** | 0.15 | 1 = same category and subcategory, 0.5 = same category, 0 = otherwise (category from the LLM classifier) | Brings in the **LLM's understanding** of the problem type, and keeps retrieval within the right domain |
| **S_app** | 0.10 | 1 if the ticket's application equals the article's application | **Disambiguation** between similar issues in different apps (e.g. timeouts in PayFlow vs OrderHub) |

- **The weights sum to 1.0.** The code asserts this, and a test checks it.
- **Every component is stored per ticket** in `retrieval_results` and shown to analysts and admins in the **evidence heatmap**, so they can see *why* an answer was chosen. Users never receive the scores.
- **The threshold (0.35)** was tuned with `python -m app.modules.evaluation.tune` on the **20 tuning tickets only**. Thresholds 0.30 and 0.35 both scored 100% there. 0.35 was chosen because a wrong automatic answer is worse than one extra analyst review. Results are reported only on the **10 unseen test + holdout tickets**.
- **There is a second safety net after the threshold:** the grounded-draft prompt returns `NO_RELIABLE_MATCH` when the articles don't actually address the ticket. Any step citing a source outside the top 3 is dropped. A ticket with no valid cited step goes to the analyst.

## 5. Data model

```mermaid
erDiagram
    users ||--o{ tickets : "raises (created_by)"
    users |o--o{ tickets : "approves (approved_by)"
    users |o--o{ tickets : "asks (asked_by)"
    users ||--o{ feedback : gives
    tickets ||--o{ retrieval_results : "top-3 evidence"
    articles ||--o{ retrieval_results : "scored as"
    tickets ||--o{ feedback : receives
    alerts |o--o{ tickets : "groups (alert_id)"

    users {
        int id PK
        text username UK
        text full_name
        text password_hash "bcrypt"
        text role "user | analyst | admin"
        timestamptz created_at
    }
    articles {
        text id PK "KB-001"
        text title
        text category
        text subcategory
        text app
        json error_codes
        json keywords
        text symptoms
        text cause
        text prerequisites
        json steps
        text escalation
        text source "seed | analyst | admin"
        timestamptz created_at
    }
    tickets {
        text id PK "T-0001"
        int created_by FK
        int approved_by FK
        text description
        text app
        text error_code
        text normalized_text
        text category
        text subcategory
        text team
        float classification_confidence
        text classification_reason
        json missing_info
        text status "RESOLVED_AUTO | UNDER_EVALUATION | AWAITING_USER | RESOLVED_ANALYST"
        float top_score
        text ai_draft "never shown to users"
        bool draft_is_grounded
        json draft_steps "text + KB source"
        text contradiction
        text final_reply
        text analyst_feedback
        bool sent_to_admin
        int alert_id FK
        text analyst_question "one per ticket"
        int asked_by FK
        timestamptz asked_at
        text user_reply
        timestamptz replied_at
        timestamptz created_at
        timestamptz updated_at
    }
    retrieval_results {
        int id PK
        text ticket_id FK
        text article_id FK
        int rank "1-3"
        float r_total
        float s_tfidf
        float s_keyword
        float s_errorcode
        float s_category
        float s_app
        json matched_terms
    }
    feedback {
        int id PK
        text ticket_id FK
        int user_id FK
        text rating "up | down"
        timestamptz created_at
    }
    alerts {
        int id PK
        text category
        text subcategory
        text team
        int ticket_count
        json ticket_ids
        text status "OPEN | TEAM_NOTIFIED"
        timestamptz created_at
    }
```

## 6. Security

- **Login:** username + password, checked against a **bcrypt** hash. The server returns a JWT (HS256) containing the user id and role; it expires after 8 hours.
- **Protected routes:** every route except login and health requires the token. A missing or invalid token gets **401**; the wrong role gets **403**. The UI shows only the view for the token's role.
- **Ticket ownership:** a user sees only their own tickets. Another user's ticket id returns **404**, so ids don't leak. `created_by` and `approved_by` always come from the token, never from the request body.
- **Role-based ticket views:** for role `user` the API builds a separate `UserTicketView` field by field: status, category, team, the resolution with citations removed, the source article title, missing info and the question thread. It has **no** evidence, scores, matched terms, classification confidence/reason, contradiction, KB ids or `ai_draft`, so neither unverified drafts nor retrieval internals can reach a user. Analysts and admins get the full `TicketView`. Responses are tagged `view: "user" | "full"`. An API test fetches a ticket as `user1` and asserts that none of the hidden fields are present.
- **Answers are owner-only:** only the ticket's creator can answer the analyst's question, and only while it is `AWAITING_USER`; a second question on a ticket returns **400**.
- **Secrets:** they live only in `backend/.env`, which is gitignored. `.env.example` holds placeholders only.

## 7. Folder map

```
backend/app/
├── main.py                 app factory: CORS, startup (create tables → seed → build index), routers
├── seed.py                 4 demo users + 15 KB articles when tables are empty
├── core/                   config · db · models · security · exceptions        (shared)
└── modules/
    ├── auth/               router · service · schemas
    ├── tickets/            router · service · schemas
    ├── analyst/            router · service · schemas
    ├── admin/              router · service · schemas
    ├── evaluation/         router · service · schemas · tune (CLI)
    └── pipeline/           service (public API) · normalize · classify · missing_info
                            · retrieve · draft · spike · groq_client
backend/data/               categories.json · articles.json (15) · tickets.json (30 labeled)
backend/scripts/            validate_data.py
backend/tests/              test_pipeline.py + test_api.py (40 tests, no AI calls; API tests use SQLite + fake LLM)
frontend/src/               api/ · context/ · hooks/ · components/ · pages/ (Login, User, Analyst, Admin)
```
