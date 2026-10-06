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
| user1 | user123 | user | User view (own tickets only) |
| tester1 | tester123 | user | User view (own tickets only) |
| analyst1 | analyst123 | analyst | Analyst view |
| admin1 | admin123 | admin | Admin view |

These are fictional demo credentials for the prototype only. Your login decides which view you get; there's no role switcher.

![Login](screenshots/01-login.png)

---

## 3. User: raise a ticket and get an answer

1. **Describe the problem** in your own words. Pick the **application** (or "Not sure") and paste the **error message** if you have one.
2. Click **Submit ticket**. The spinner shows "Analyzing your ticket…" while the assistant classifies the ticket, searches the KB and drafts an answer (a few seconds).
3. The ticket appears at the top of **My tickets**:
   - **Resolved (green):** a short reply plus numbered steps. Each step has a **source chip** such as `KB-001 §Steps`. This is the *resolution lineage*: you can see exactly which article every instruction came from.

     ![Auto-resolved ticket](screenshots/02-user-auto-resolved.png)

   - **Under evaluation (amber):** no KB article matched well enough. You'll see *"Ticket raised – Under evaluation. Our support analyst will respond soon."* The page refreshes every 5 seconds, so the analyst's reply shows up on its own.

     ![Under evaluation](screenshots/05-under-evaluation.png)

4. **"To help us faster, please add: …"** lists what your ticket is missing (error code, application, when it started, how many users are affected, more detail). This is the *missing-information detective*.

   ![Missing info](screenshots/04-missing-info.png)

5. **"Why this answer?"** opens the *evidence heatmap*. It shows the top 3 articles, the five score components (TF-IDF, keyword, error code, category, app), the matched words, and whether the top score passed the threshold.

   ![Evidence heatmap](screenshots/03-evidence-heatmap.png)

6. Rate resolved answers with **👍 / 👎**. If two KB articles disagree, an amber **"Heads-up — the sources disagree"** box explains the conflict.

---

## 4. Analyst: review tickets the KB couldn't answer

1. The **Evaluation queue** (left) lists all *Under evaluation* tickets, oldest first, with each one's top retrieval score. It refreshes every 5 s and keeps your selection.
2. Click a ticket to open the review panel (right):
   - **Classification:** change the category/subcategory if the AI got it wrong. The owning team updates and a **changed** tag appears. The AI's confidence and reason are shown below.
   - **Missing information** and the **Evidence** heatmap, which shows why no article matched.
   - **⚠️ AI-suggested — not from Knowledge Base. Verify before sending.** The reply box is prefilled with the AI draft (without this warning). Edit it freely.
   - **Analyst feedback** is an internal note that goes to the admin.
   - **Save as new KB article** (optional title) turns your reply into a KB article. The next similar ticket will then be **auto-resolved** from it (the *learning loop*).
3. Click **Approve & Send**. A confirmation toast appears and the ticket leaves the queue. The user immediately sees your reply, and the admin gets a copy with the team.

> **Tip:** set the correct **subcategory** before saving a KB article. The new article inherits it, and matching tickets score higher when category *and* subcategory agree.

![Analyst review](screenshots/06-analyst-review.png)

---

## 5. Admin: alerts, escalations, knowledge base, evaluation

| Tab | What you do |
|---|---|
| **Spike Alerts** | When **6+ tickets of the same category/subcategory arrive within 30 minutes**, a red **OPEN** alert appears: "something may be broken". The tab shows a red count badge. Check the ticket ids and the owning team, then click **Mark <team> notified**; the card turns grey. |
| **Escalations** | Every analyst-approved ticket, with category, team, the analyst's feedback, who approved it and when. |
| **Knowledge Base** | All articles with a source badge (**Seed** = original, **Analyst** = saved from an approved reply, **Admin** = added here). Click an article to expand its steps. Use the form on the right to add an article; the search index is rebuilt immediately. |
| **Evaluation** | Click **Run evaluation** (about 15 s) to measure accuracy on the labeled **test + holdout** tickets, which were never used for tuning. It shows metric cards and a per-ticket table with a split column and ✅/❌. |

![Spike alert](screenshots/08-spike-alert.png)
![Escalations](screenshots/09-escalations.png)
![Knowledge base](screenshots/10-knowledge-base.png)
![Evaluation](screenshots/11-evaluation.png)

---

## 6. Demo script (3 minutes)

Use two browser windows (one normal, one incognito) so two roles stay logged in at once.

| # | Who | Do | Show |
|---|---|---|---|
| 0 | user1 | Log in | The login decides the view |
| 1 | user1 | Submit *"Since morning I can't log into HR Portal, it keeps saying invalid session AUTH-401"* · app **HR Portal** · error **AUTH-401** | Instantly **Resolved**, steps cite `KB-001 §Steps`; open **Why this answer?** |
| 2 | user1 | Submit *"a claim i created yesterday has disappeared, search says not found"* · app **Not sure** | **To help us faster, please add: …** |
| 3 | user1 | Submit *"Outlook keeps asking for my password every few minutes since this morning, even after I type it correctly"* | **Under evaluation** |
| 4 | analyst1 | Open the Outlook ticket; set subcategory **Login failure**; edit the reply into clear steps; tick **Save as new KB article**; **Approve & Send** | ⚠️ banner, evidence showing why nothing matched, toast |
| 5 | user1 | Wait ≤ 5 s, then submit *"Outlook is prompting me for my password over and over since this morning"* | First ticket now resolved by the analyst; the new one **auto-resolves citing KB-016** (learning loop) |
| 6 | user1 → admin1 | Submit 6 *PayFlow Payroll* batch-job failures (e.g. *"PayFlow nightly payroll job failed again with BATCH-210"*) · log in as admin1 | Red **OPEN** spike alert + tab badge → **Mark Batch Operations Team notified** |
| 7 | admin1 | **Escalations**, **Knowledge Base**, **Evaluation → Run evaluation** | Approver + feedback; KB-016 with the Analyst badge; metrics on unseen tickets |

![Learning loop](screenshots/07-learning-loop-auto-resolved.png)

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
