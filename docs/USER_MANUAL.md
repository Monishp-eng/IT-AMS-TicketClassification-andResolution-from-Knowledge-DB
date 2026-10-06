# User Manual: Ticket Resolution Assistant

The assistant classifies IT tickets, finds the right knowledge-base (KB) article, and answers with steps that cite their source. When no article fits, it routes the ticket to a support analyst. This manual covers setup, each role, the demo script and troubleshooting.

---

## 1. Setup

### 1.1 Prerequisites
| Tool | Version used |
|---|---|
| Python | 3.11+ (tested on 3.14) |
| Node.js | 18+ (tested on 24) |
| PostgreSQL | 14+ (tested on 18), running on `localhost:5432` |
| Groq API key | free at console.groq.com |

### 1.2 Database
Create an empty database once (the app creates its tables and seed data itself):
```bash
psql -U postgres -c "CREATE DATABASE ticketdb;"
```

### 1.3 Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # macOS/Linux: cp .env.example .env
```
Edit `backend/.env`:

| Key | What to set |
|---|---|
| `GROQ_API_KEY` | your Groq key |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |
| `DATABASE_URL` | `postgresql+psycopg2://postgres:<your password>@localhost:5432/ticketdb` |
| `MATCH_THRESHOLD` | `0.35` (tuned value) |
| `JWT_SECRET` | any long random string (32+ characters) |

Start it:
```bash
uvicorn app.main:app --reload --port 8000
```
On first start it creates 6 tables, seeds **4 demo users + 15 KB articles**, and builds the search index. Check http://localhost:8000/api/health → `{"status":"ok"}`. The API docs are at http://localhost:8000/docs.

### 1.4 Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**.

---

## 2. Demo accounts

| Username | Password | Role | Sees |
|---|---|---|---|
| user1 | user123 | user | My tickets (own tickets only) |
| tester1 | tester123 | user | My tickets (own tickets only) |
| analyst1 | analyst123 | analyst | Review queue |
| admin1 | admin123 | admin | Administration |

These are fictional demo credentials for the prototype only. They are documented here and in the README only; the sign-in page shows no hints. Your login decides which view you get; there's no role switcher.

![Sign in](screenshots/01-login.png)

---

## 3. User: raise a ticket and get an answer

1. Under **New ticket**, describe the problem in your own words. Pick the **application** (or "Not sure") and paste the **error message** if you have one.
2. Click **Submit ticket** (the button shows "Submitting…" for a few seconds).
3. The ticket appears at the top of **My tickets** with its id, date, status, category and assigned team:
   - **Resolved:** a short reply and numbered steps, with one quiet line underneath: *"Based on knowledge article: <title>"*. Users never see scores, evidence, KB ids or drafts; the API removes them for this role.

     ![Auto-resolved ticket](screenshots/02-user-auto-resolved.png)

   - **Under evaluation:** no knowledge article matched well enough, so a support analyst is reviewing it. The page refreshes every 5 seconds, so the reply appears on its own.

     ![Under evaluation](screenshots/04-under-evaluation.png)

4. **"To help us resolve this faster, please add: …"** lists what the ticket is missing: error code, application, when it started, how many users are affected, more detail.

   ![Missing information](screenshots/03-missing-info.png)

5. **Awaiting your reply:** the analyst may ask you **one** question on the same ticket. Type your answer under the question and click **Send answer**. The ticket goes back to *Under evaluation* and the analyst gets a refreshed draft that uses your answer.

   ![Answering the analyst's question](screenshots/07-user-answers-question.png)

6. When the analyst resolves it, the same ticket number shows **Resolved** with the analyst's reply and your question/answer thread.

   ![Resolved by the analyst](screenshots/09-user-resolved-by-analyst.png)

7. Under each resolved ticket, answer **Was this helpful? Yes · No**.

---

## 4. Analyst: review tickets the knowledge base couldn't answer

1. The **Review queue** table lists open tickets with category, top retrieval score and status. Tickets where **the user replied** move to the top; then *Under evaluation* tickets, oldest first; then tickets *Awaiting user*. It refreshes every 5 s and keeps your selection.
2. Click a row to open the ticket:
   - the description, application, error code and **top score vs threshold**;
   - the **question/answer thread**, if you asked something;
   - **Classification**: change the category/subcategory if it's wrong. The team updates and a **changed** tag appears. Model confidence and reason are shown.
   - **Missing information**;
   - **Retrieval evidence**: the top 3 articles with all five score components (TF-IDF, keyword, error code, category, application), matched terms and the threshold line. This shows why nothing matched.

   ![Evidence](screenshots/05-analyst-evidence.png)

3. Choose **one** action:

   **Ask the user** (one question per ticket). Type the question and click **Send question**. The ticket becomes *Awaiting user*. When the user answers, the pipeline re-runs on the description plus the answer: classification, evidence, missing info and the draft are refreshed. If the new top score passes the threshold, the draft is **grounded in the knowledge base** (with `KB-xxx §Section` sources) but is **not** sent automatically. The ticket returns to the top of the queue marked **User replied**.

   ![Ask the user](screenshots/06-analyst-ask-question.png)

   **Resolve.** The draft box shows either *"Suggested draft - not from the knowledge base. Verify before sending."* or *"Draft grounded in the knowledge base. Sources: KB-xxx §Steps"*. **Regenerate draft** re-runs retrieval and the draft with the category/subcategory currently selected. Edit the reply, add an **internal note for admin**, optionally tick **Save as new knowledge article** (with a title), then click **Approve & send**. The user sees the reply on the same ticket and the admin gets a copy with the team.

   ![User replied, ready to resolve](screenshots/08-analyst-user-replied.png)

> **Tip:** set the correct **subcategory** before saving a knowledge article. The new article inherits it, and matching tickets score higher when category *and* subcategory agree.

---

## 5. Admin: alerts, escalations, knowledge base, evaluation

| Tab | What you do |
|---|---|
| **Spike alerts** | When **6+ tickets of the same category/subcategory arrive within 30 minutes**, an **Open** alert row appears ("something may be broken") and the tab shows a count. Check the ticket ids and the owning team, then click **Mark <team> notified**. |
| **Escalations** | Every analyst-approved ticket, with category, team, the analyst's note, who approved it and when. |
| **Knowledge base** | All articles in a table with a source tag (**Seed**, **Analyst** = saved from an approved reply, **Admin** = added here). Click a row to expand symptoms, steps and escalation. **New article** opens the add form; the search index is rebuilt immediately. |
| **Evaluation** | Click **Run evaluation** (about 15 s) to measure accuracy on the labeled **test + holdout** tickets, which were never used for tuning. It shows the metrics and a per-ticket table (split, expected vs predicted, top 3, score, decision, correct). |

![Spike alert](screenshots/11-spike-alert.png)
![Escalations](screenshots/12-escalations.png)
![Knowledge base](screenshots/13-knowledge-base.png)
![Evaluation](screenshots/14-evaluation.png)

---

## 6. Demo script (3–4 minutes)

Use two browser windows (one normal, one incognito) so two roles stay logged in at once.

| # | Who | Do | Show |
|---|---|---|---|
| 0 | user1 | Sign in | The login decides the view; no hints on the sign-in page |
| 1 | user1 | Submit *"Since morning I can't log into HR Portal, it keeps saying invalid session AUTH-401. The whole team is blocked."* · app **HR Portal** · error **AUTH-401** | Instantly **Resolved**: plain steps + "Based on knowledge article: Invalid session error on HR Portal login" |
| 2 | user1 | Submit *"a claim i created yesterday has disappeared, search says not found"* · app **Not sure** | **To help us resolve this faster, please add: …** |
| 3 | user1 | Submit *"Outlook keeps asking for my password every few minutes since this morning, even after I type it correctly"* | **Under evaluation** |
| 4 | analyst1 | Open the Outlook ticket, expand **Retrieval evidence**, then **Ask the user**: *"Which application shows the password prompt, and does it also happen on other devices?"* | Scores and evidence visible to the analyst only; ticket → **Awaiting user** |
| 5 | user1 | On the same ticket, answer *"It is the Outlook desktop app on my work laptop. Webmail works fine. It started at 9am today and only affects me."* → **Send answer** | Same ticket number, back to **Under evaluation** |
| 6 | analyst1 | The ticket is on top with **User replied**. Set subcategory **Login failure**, **Regenerate draft**, edit the reply into clear steps, tick **Save as new knowledge article** (title *Outlook keeps asking for password*), **Approve & send** | Thread, refreshed draft, toast |
| 7 | user1 | Ticket now **Resolved**; submit *"Outlook is prompting me for my password over and over since this morning"* | The new ticket **auto-resolves** "Based on knowledge article: Outlook keeps asking for password" (learning loop) |
| 8 | user1 → admin1 | Submit 6 *PayFlow Payroll* batch-job failures (e.g. *"PayFlow nightly payroll job failed again with BATCH-210"*) · sign in as admin1 | **Open** spike alert + tab count → **Mark Batch Operations Team notified** |
| 9 | admin1 | **Escalations**, **Knowledge base**, **Evaluation → Run evaluation** | Approver + note; KB-016 with the Analyst tag; metrics on unseen tickets |

![Learning loop](screenshots/10-learning-loop-auto-resolved.png)

---

## 7. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Red box **"AI service unavailable"** (HTTP 502) when submitting a ticket or running the evaluation | The Groq call failed after one retry: wrong/expired `GROQ_API_KEY`, no internet, or rate limit. **Nothing was saved.** | Check the key in `backend/.env`, restart the backend, try again. "Technical details" in the red box shows Groq's exact message. |
| 502 details say **`model_not_found`** / "does not exist or you do not have access" | `GROQ_MODEL` names a model your key can't use (e.g. the retired `llama-3.3-70b-versatile`) | Set `GROQ_MODEL=openai/gpt-oss-120b` in `backend/.env` and restart. |
| Backend won't start: **`password authentication failed for user "postgres"`** | Wrong password in `DATABASE_URL` | Fix the password in `backend/.env` (URL-encode special characters, e.g. `@` → `%40`). |
| Backend won't start: **`database "ticketdb" does not exist`** | Database not created | `psql -U postgres -c "CREATE DATABASE ticketdb;"` |
| Backend won't start: **`connection refused`** on port 5432 | PostgreSQL service not running | Windows: start service `postgresql-x64-18` (Services app); macOS/Linux: `brew services start postgresql` / `sudo systemctl start postgresql` |
| Frontend shows **"Cannot reach the server"** | Backend not running on port 8000 | Start `uvicorn app.main:app --port 8000` |
| Logged out unexpectedly | JWT expired (8 h) or the backend's `JWT_SECRET` changed | Log in again |
| Wrong answers after changing `articles.json` | Seed only runs on empty tables | Reset the database (see README → *Reset database*) |
| Backend error **`column tickets.analyst_question does not exist`** | The database was created before the clarifying-question feature (`create_all` never alters existing tables) | Reset the database (see README → *Reset database*) |
