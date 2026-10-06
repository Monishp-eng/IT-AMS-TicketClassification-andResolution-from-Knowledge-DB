"""Public API of the pipeline module — other modules import ONLY from here.

  process_ticket()        full pipeline for one live ticket (saves to DB)
  run_pipeline()          analysis + drafts with NO DB writes (process_ticket, evaluation, tuning)
  rebuild_index()         reload articles from DB into the live retrieval index
  build_seed_index()      separate index over data/articles.json only (evaluation, tuning)
  get_categories()        contents of data/categories.json
  team_for()              owning team of a category+subcategory (None if invalid)
  next_article_id()       next free KB-NNN id
  extract_keywords()      top TF-IDF terms of a text, for new KB articles
  strip_warning_prefix()  remove the analyst-only ⚠️ prefix from a draft
"""
import json
from functools import lru_cache

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import config
from app.core.models import Article, RetrievalResult, Ticket, User
from app.modules.pipeline.classify import classify
from app.modules.pipeline.draft import (
    NO_RELIABLE_MATCH,
    WARNING_PREFIX,
    format_grounded_reply,
    grounded_draft,
    suggested_draft,
)
from app.modules.pipeline.missing_info import detect_missing
from app.modules.pipeline.normalize import normalize
from app.modules.pipeline.retrieve import RetrievalIndex, article_doc, index
from app.modules.pipeline.spike import check_spike

# Support-chat filler that says nothing about the problem itself.
_KEYWORD_STOP_WORDS = sorted(ENGLISH_STOP_WORDS | {
    "please", "thanks", "thank", "hello", "regards", "kindly", "issue", "problem",
    "help", "support", "analyst", "user", "users", "able", "let", "know", "try", "sure",
})


@lru_cache
def get_categories() -> list[dict]:
    with open(config.DATA_DIR / "categories.json", encoding="utf-8") as f:
        return json.load(f)


def team_for(category: str | None, subcategory: str | None) -> str | None:
    for c in get_categories():
        if c["category"] == category and subcategory in c["subcategories"]:
            return c["team"]
    return None


def rebuild_index(db: Session) -> int:
    """Rebuild the global retrieval index from the articles table. Returns article count."""
    articles = db.scalars(select(Article).order_by(Article.id)).all()
    index.build(articles)
    return len(articles)


def build_seed_index() -> RetrievalIndex:
    """Index over data/articles.json only, so analyst/admin-added articles can't move scores."""
    with open(config.DATA_DIR / "articles.json", encoding="utf-8") as f:
        articles = json.load(f)
    seed_index = RetrievalIndex()
    seed_index.build(articles)
    return seed_index


def next_article_id(db: Session) -> str:
    ids = db.scalars(select(Article.id).where(Article.id.like("KB-%"))).all()
    numbers = [int(i.split("-")[1]) for i in ids if i.split("-")[1].isdigit()]
    return f"KB-{max(numbers, default=0) + 1:03d}"


def extract_keywords(text: str, top_n: int = 6) -> list[str]:
    """Top TF-IDF terms of `text`, with IDF from the current KB so generic words rank low."""
    vectorizer = TfidfVectorizer(stop_words=_KEYWORD_STOP_WORDS, token_pattern=r"(?u)\b[a-z]{3,}\b")
    try:
        matrix = vectorizer.fit_transform([article_doc(a) for a in index.articles] + [text])
    except ValueError:  # text has no usable terms
        return []
    row = matrix[matrix.shape[0] - 1].toarray()[0]
    terms = vectorizer.get_feature_names_out()
    ranked = sorted((-row[i], terms[i]) for i in row.nonzero()[0])
    return [term for _, term in ranked[:top_n]]


def strip_warning_prefix(text: str) -> str:
    text = (text or "").strip()
    if text.startswith(WARNING_PREFIX):
        text = text[len(WARNING_PREFIX):].strip()
    return text


def run_pipeline(
    description: str,
    app: str | None,
    error_text: str | None,
    classification: dict | None = None,
    with_draft: bool = True,
    retrieval_index: RetrievalIndex | None = None,
) -> dict:
    """normalize → classify → missing info → search → decision → draft. NO DB writes (plan 6.1–6.9).

    Args:
        classification: a cached classify() result, to skip Groq call #1 (evaluation/tuning).
        with_draft: False skips Groq call #2 and returns the retrieval-only decision.
        retrieval_index: search this index instead of the live one (e.g. build_seed_index()).

    Returns {"norm", "classification", "missing_info", "results", "top_score",
             "is_match", "status", "draft"} where draft is:
        matched   → {"grounded": True, "reply", "steps", "contradiction", "text"}
        no match  → {"grounded": False, "text": WARNING_PREFIX + suggested reply}
        with_draft=False → None
    Raises GroqError if Groq fails (nothing has been written).
    """
    idx = index if retrieval_index is None else retrieval_index
    norm = normalize(description, app, error_text)
    cls = classification or classify(norm["text"], norm["app"], norm["error_code"], get_categories())
    missing = detect_missing(norm, description)
    results = idx.search(norm, cls)
    top_score = results[0]["r_total"] if results else 0.0
    is_match = bool(results) and top_score >= config.MATCH_THRESHOLD

    out = {
        "norm": norm,
        "classification": cls,
        "missing_info": missing,
        "results": results,
        "top_score": top_score,
        "is_match": is_match,
        "status": config.STATUS_RESOLVED_AUTO if is_match else config.STATUS_UNDER_EVALUATION,
        "draft": None,
    }
    if not with_draft:
        return out

    if is_match:
        top_articles = idx.get_articles([r["article_id"] for r in results])
        d = grounded_draft(description, top_articles)
        if d["status"] != NO_RELIABLE_MATCH:
            out["draft"] = {"grounded": True, **d, "text": format_grounded_reply(d)}
            return out
        # The LLM judged the articles irrelevant → treat as no-match (plan 6.6).
        out["is_match"] = False
        out["status"] = config.STATUS_UNDER_EVALUATION

    out["draft"] = {"grounded": False, "text": suggested_draft(description, cls, missing)}
    return out


def _next_ticket_id(db: Session) -> str:
    last = db.scalar(select(func.max(Ticket.id)).where(Ticket.id.like("T-%")))
    number = int(last.split("-")[1]) + 1 if last else 1
    return f"T-{number:04d}"


def process_ticket(db: Session, body, user: User) -> Ticket:
    """Run the full pipeline for one new ticket and persist it (plan Section 6.9).

    Args:
        body: any object with description, app, error_text (e.g. tickets' TicketCreate).
        user: the token user — created_by always comes from here, never the body.
    """
    # Groq calls happen first: if they fail, nothing is written.
    result = run_pipeline(body.description, body.app, body.error_text)
    norm, cls, draft = result["norm"], result["classification"], result["draft"]
    grounded = draft["grounded"]

    ticket = Ticket(
        id=_next_ticket_id(db),
        created_by=user.id,
        description=body.description,
        app=norm["app"],
        error_code=norm["error_code"],
        normalized_text=norm["text"],
        category=cls["category"],
        subcategory=cls["subcategory"],
        team=cls["team"],
        classification_confidence=cls["confidence"],
        classification_reason=cls["reason"],
        missing_info=result["missing_info"],
        status=result["status"],
        top_score=result["top_score"],
        ai_draft=draft["text"],
        draft_is_grounded=grounded,
        draft_steps=draft["steps"] if grounded else [],
        contradiction=draft.get("contradiction") if grounded else None,
        final_reply=draft["text"] if grounded else None,
    )
    ticket.retrieval_results = [
        RetrievalResult(
            article_id=r["article_id"],
            rank=rank,
            r_total=r["r_total"],
            s_tfidf=r["s_tfidf"],
            s_keyword=r["s_keyword"],
            s_errorcode=r["s_errorcode"],
            s_category=r["s_category"],
            s_app=r["s_app"],
            matched_terms=r["matched_terms"],
        )
        for rank, r in enumerate(result["results"], 1)
    ]
    db.add(ticket)
    db.flush()
    check_spike(db, ticket)
    db.commit()
    db.refresh(ticket)
    return ticket
