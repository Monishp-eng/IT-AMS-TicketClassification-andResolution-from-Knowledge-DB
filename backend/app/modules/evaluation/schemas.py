"""Evaluation report schema (plan Section 9)."""
from pydantic import BaseModel


class EvaluationRow(BaseModel):
    id: str
    split: str  # test / holdout
    expected_category: str
    predicted_category: str | None = None
    expected_subcategory: str | None = None
    predicted_subcategory: str | None = None
    expected_article: str | None = None
    top3: list[str] = []
    top_score: float = 0.0
    decision: str  # MATCH / NO_MATCH
    correct: bool  # match decision correct (see EvaluationReport.match_decision_accuracy)


class EvaluationReport(BaseModel):
    evaluated: int
    category_accuracy: float
    subcategory_accuracy: float  # category AND subcategory both right
    top1_article_accuracy: float  # tickets with an expected article: it is ranked #1
    top3_article_hit_rate: float  # tickets with an expected article: it is in the top 3
    no_match_accuracy: float  # tickets with expected_article null: decided NO_MATCH
    match_decision_accuracy: float  # all tickets: (expected in top3 and MATCH) or (null and NO_MATCH)
    threshold: float
    results: list[EvaluationRow]
