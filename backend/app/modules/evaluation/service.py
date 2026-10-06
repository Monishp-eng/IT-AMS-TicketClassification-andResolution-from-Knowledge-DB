"""Evaluation on test + holdout tickets (plan Section 9). Never writes to the database.

Shared by the API (run_evaluation) and the tuning CLI (load_labeled_tickets, analyze, is_correct).
"""
import json

from app.core import config
from app.modules.evaluation.schemas import EvaluationReport, EvaluationRow
from app.modules.pipeline import service as pipeline_service

EVAL_SPLITS = ("test", "holdout")
MATCH, NO_MATCH = "MATCH", "NO_MATCH"


def load_labeled_tickets(splits: tuple[str, ...]) -> list[dict]:
    with open(config.DATA_DIR / "tickets.json", encoding="utf-8") as f:
        return [t for t in json.load(f) if t["split"] in splits]


def analyze(ticket: dict, cache: dict, retrieval_index) -> dict:
    """Retrieval-only pipeline run (no draft, no DB). Fills `cache` with the Groq classification."""
    result = pipeline_service.run_pipeline(
        ticket["description"],
        ticket["app"],
        ticket["error_text"],
        classification=cache.get(ticket["id"]),
        with_draft=False,
        retrieval_index=retrieval_index,
    )
    cache[ticket["id"]] = result["classification"]
    return result


def is_correct(expected_article: str | None, top3: list[str], top_score: float, threshold: float) -> bool:
    """Match-decision correctness (plan Section 10 definition)."""
    if expected_article is None:
        return top_score < threshold
    return expected_article in top3 and top_score >= threshold


def _rate(hits: list[bool]) -> float:
    return round(sum(hits) / len(hits), 4) if hits else 0.0


def run_evaluation() -> EvaluationReport:
    """Run the pipeline over test + holdout (never tuning) against the seed KB only."""
    threshold = config.MATCH_THRESHOLD
    seed_index = pipeline_service.build_seed_index()  # analyst/admin articles can't change scores
    cache: dict[str, dict] = {}  # Groq classifications, for this run only

    rows: list[EvaluationRow] = []
    for t in load_labeled_tickets(EVAL_SPLITS):
        result = analyze(t, cache, seed_index)
        cls = result["classification"]
        top3 = [r["article_id"] for r in result["results"]]
        top_score = result["top_score"]
        rows.append(EvaluationRow(
            id=t["id"],
            split=t["split"],
            expected_category=t["expected_category"],
            predicted_category=cls["category"],
            expected_subcategory=t["expected_subcategory"],
            predicted_subcategory=cls["subcategory"],
            expected_article=t["expected_article"],
            top3=top3,
            top_score=round(top_score, 4),
            decision=MATCH if top_score >= threshold else NO_MATCH,
            correct=is_correct(t["expected_article"], top3, top_score, threshold),
        ))

    with_article = [r for r in rows if r.expected_article]
    without_article = [r for r in rows if not r.expected_article]
    return EvaluationReport(
        evaluated=len(rows),
        category_accuracy=_rate([r.predicted_category == r.expected_category for r in rows]),
        subcategory_accuracy=_rate([
            (r.predicted_category, r.predicted_subcategory) == (r.expected_category, r.expected_subcategory)
            for r in rows
        ]),
        top1_article_accuracy=_rate([r.top3[:1] == [r.expected_article] for r in with_article]),
        top3_article_hit_rate=_rate([r.expected_article in r.top3 for r in with_article]),
        no_match_accuracy=_rate([r.decision == NO_MATCH for r in without_article]),
        match_decision_accuracy=_rate([r.correct for r in rows]),
        threshold=threshold,
        results=rows,
    )
