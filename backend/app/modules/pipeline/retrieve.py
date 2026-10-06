"""Hybrid retrieval (plan Section 6.5).

R = 0.35·S_tfidf + 0.25·S_keyword + 0.15·S_errorcode + 0.15·S_category + 0.10·S_app

`index` is the global singleton: built at startup and rebuilt whenever a KB
article is added (via pipeline.service.rebuild_index).
"""
import re
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

WEIGHTS: dict[str, float] = {
    "s_tfidf": 0.35,
    "s_keyword": 0.25,
    "s_errorcode": 0.15,
    "s_category": 0.15,
    "s_app": 0.10,
}
assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9, "Retrieval weights must sum to 1.0"

ARTICLE_FIELDS = (
    "id", "title", "category", "subcategory", "app", "error_codes", "keywords",
    "symptoms", "cause", "prerequisites", "steps", "escalation",
)


def _to_dict(article: Any) -> dict:
    """Accept an ORM Article or a plain dict; return a detached plain dict."""
    if isinstance(article, dict):
        return {f: article.get(f) for f in ARTICLE_FIELDS}
    return {f: getattr(article, f, None) for f in ARTICLE_FIELDS}


def article_doc(article: Any) -> str:
    """Text indexed by TF-IDF: title + symptoms + cause + keywords + steps."""
    a = _to_dict(article)
    parts = [
        a["title"] or "",
        a["symptoms"] or "",
        a["cause"] or "",
        " ".join(a["keywords"] or []),
        " ".join(a["steps"] or []),
    ]
    return " ".join(p for p in parts if p)


class RetrievalIndex:
    def __init__(self) -> None:
        self.articles: list[dict] = []
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None  # sparse (n_articles × n_terms)

    @property
    def is_built(self) -> bool:
        return self.vectorizer is not None and bool(self.articles)

    def build(self, articles: list[Any]) -> None:
        """Fit TF-IDF over all articles. Safe to call again after adding articles."""
        self.articles = [_to_dict(a) for a in articles]
        if not self.articles:
            self.vectorizer, self.matrix = None, None
            return
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.matrix = self.vectorizer.fit_transform([article_doc(a) for a in self.articles])

    def search(self, norm: dict, classification: dict, top_k: int = 3) -> list[dict]:
        """Score every article with the hybrid formula and return the top_k (plan Section 6.5).

        Args:
            norm: output of normalize() — {"text", "error_code", "app"}
            classification: output of classify() — {"category", "subcategory", ...}

        Returns: list of dicts sorted by r_total desc, each with
            article_id, title, r_total, s_tfidf, s_keyword, s_errorcode,
            s_category, s_app, matched_terms (keywords + error code that matched).
        Never calls Groq.
        """
        if not self.is_built:
            return []

        text = norm.get("text") or ""
        error_code = norm.get("error_code")
        app = norm.get("app")
        category = classification.get("category")
        subcategory = classification.get("subcategory")
        tfidf = cosine_similarity(self.vectorizer.transform([text]), self.matrix)[0]

        results = []
        for article, s_tfidf in zip(self.articles, tfidf):
            keywords = article["keywords"] or []
            matched = [k for k in keywords if _contains_term(text, k)]
            scores = {
                "s_tfidf": float(s_tfidf),
                "s_keyword": len(matched) / len(keywords) if keywords else 0.0,
                "s_errorcode": 1.0 if error_code and error_code in (article["error_codes"] or []) else 0.0,
                "s_category": (
                    1.0 if article["category"] == category and article["subcategory"] == subcategory
                    else 0.5 if article["category"] == category
                    else 0.0
                ),
                "s_app": 1.0 if app and app == article["app"] else 0.0,
            }
            if scores["s_errorcode"]:
                matched.append(error_code)
            r_total = sum(WEIGHTS[k] * v for k, v in scores.items())
            results.append({
                "article_id": article["id"],
                "title": article["title"],
                "r_total": round(r_total, 4),
                **{k: round(v, 4) for k, v in scores.items()},
                "matched_terms": matched,
            })

        results.sort(key=lambda r: r["r_total"], reverse=True)
        return results[:top_k]

    def get_articles(self, article_ids: list[str]) -> list[dict]:
        """Full article dicts for the given ids, in the same order."""
        by_id = {a["id"]: a for a in self.articles}
        return [by_id[i] for i in article_ids if i in by_id]


def _contains_term(text: str, term: str) -> bool:
    """Whole-word match on cleaned text; a trailing plural "s" also counts."""
    return re.search(rf"\b{re.escape(term.lower())}s?\b", text) is not None


index = RetrievalIndex()
