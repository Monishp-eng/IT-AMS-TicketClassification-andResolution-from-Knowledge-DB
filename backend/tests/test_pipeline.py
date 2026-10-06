"""Pipeline + data tests (plan Sections 4 and 6 acceptance). None of these call Groq.

Tests that need an unimplemented pipeline function skip themselves while it still
raises NotImplementedError, and start running automatically once it is implemented.
"""
import json
import re

import pytest

from app.core import config
from app.modules.pipeline.retrieve import WEIGHTS, RetrievalIndex

CATEGORIES = json.loads((config.DATA_DIR / "categories.json").read_text(encoding="utf-8"))
ARTICLES = json.loads((config.DATA_DIR / "articles.json").read_text(encoding="utf-8"))
TICKETS = json.loads((config.DATA_DIR / "tickets.json").read_text(encoding="utf-8"))
ARTICLE_IDS = {a["id"] for a in ARTICLES}
VALID_PAIRS = {(c["category"], s) for c in CATEGORIES for s in c["subcategories"]}

CLEAR_TICKETS = [t for t in TICKETS if t["app"] and t["error_text"] and t["expected_article"]]
NO_MATCH_TICKETS = [t for t in TICKETS if t["expected_article"] is None]


def _call(fn, *args):
    try:
        return fn(*args)
    except NotImplementedError:
        pytest.skip(f"TODO: {fn.__module__}.{fn.__qualname__} not implemented yet")


def _expected_classification(ticket: dict) -> dict:
    """Use the label as the classification so retrieval tests never call Groq."""
    return {"category": ticket["expected_category"], "subcategory": ticket["expected_subcategory"]}


@pytest.fixture(scope="module")
def index() -> RetrievalIndex:
    idx = RetrievalIndex()
    idx.build(ARTICLES)
    return idx


# --- Weights / schemas ---------------------------------------------------------

def test_weights_sum_to_one():
    assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9


def test_user_ticket_view_never_exposes_ai_draft_or_scores():
    from app.modules.analyst.schemas import AnalystTicketView
    from app.modules.tickets.schemas import TicketView, UserTicketView

    hidden = {"ai_draft", "evidence", "top_score", "contradiction", "steps",
              "classification_confidence", "classification_reason", "match_threshold"}
    assert not hidden & set(UserTicketView.model_fields)
    assert "ai_draft" not in TicketView.model_fields
    assert "ai_draft" in AnalystTicketView.model_fields


# --- Synthetic data (Section 4 acceptance) ---------------------------------------

def test_data_counts():
    assert len(CATEGORIES) == 5
    assert len(ARTICLES) == 15
    assert len(TICKETS) == 30


def test_split_counts():
    splits = [t["split"] for t in TICKETS]
    assert (splits.count("tuning"), splits.count("test"), splits.count("holdout")) == (20, 8, 2)


def test_ids_and_error_codes_are_unique():
    assert len(ARTICLE_IDS) == len(ARTICLES)
    assert len({t["id"] for t in TICKETS}) == len(TICKETS)
    codes = [c for a in ARTICLES for c in a["error_codes"]]
    assert len(set(codes)) == len(codes)


def test_articles_follow_schema():
    for a in ARTICLES:
        assert (a["category"], a["subcategory"]) in VALID_PAIRS, a["id"]
        assert a["app"] in config.APPS, a["id"]
        assert 1 <= len(a["error_codes"]) <= 2, a["id"]
        assert all(re.fullmatch(r"[A-Z]{2,6}-\d{3,5}", c) for c in a["error_codes"]), a["id"]
        assert 4 <= len(a["keywords"]) <= 8 and all(k == k.lower() for k in a["keywords"]), a["id"]
        assert 3 <= len(a["steps"]) <= 5, a["id"]


def test_tickets_reference_valid_labels():
    for t in TICKETS:
        assert t["expected_article"] is None or t["expected_article"] in ARTICLE_IDS, t["id"]
        assert (t["expected_category"], t["expected_subcategory"]) in VALID_PAIRS, t["id"]
        assert t["app"] is None or t["app"] in config.APPS, t["id"]


def test_no_match_ticket_in_test_split():
    assert any(t["split"] == "test" for t in NO_MATCH_TICKETS)


def test_spike_demo_set_exists():
    spike = [
        t for t in TICKETS
        if (t["expected_category"], t["expected_subcategory"], t["app"])
        == ("Batch Job", "Job failed", "PayFlow Payroll")
    ]
    assert len(spike) >= config.SPIKE_THRESHOLD


def test_index_builds_over_all_articles(index):
    assert index.is_built
    assert index.matrix.shape[0] == len(ARTICLES)


# --- Pipeline (auto-skip until implemented) --------------------------------------

def test_normalize_extracts_error_code():
    from app.modules.pipeline.normalize import normalize

    norm = _call(normalize, "Cannot login to hr portal, error auth-401 since 9am", None, None)
    assert norm["error_code"] == "AUTH-401"
    assert norm["app"] == "HR Portal"


@pytest.mark.parametrize("ticket", CLEAR_TICKETS, ids=lambda t: t["id"])
def test_clear_ticket_ranks_expected_article_in_top3(index, ticket):
    from app.modules.pipeline.normalize import normalize

    norm = _call(normalize, ticket["description"], ticket["app"], ticket["error_text"])
    results = _call(index.search, norm, _expected_classification(ticket))
    assert ticket["expected_article"] in [r["article_id"] for r in results[:3]]


@pytest.mark.parametrize("ticket", NO_MATCH_TICKETS, ids=lambda t: t["id"])
def test_no_match_ticket_scores_below_threshold(index, ticket):
    from app.modules.pipeline.normalize import normalize

    norm = _call(normalize, ticket["description"], ticket["app"], ticket["error_text"])
    results = _call(index.search, norm, _expected_classification(ticket))
    assert results[0]["r_total"] < config.MATCH_THRESHOLD


def test_strip_warning_prefix():
    from app.modules.pipeline.draft import WARNING_PREFIX
    from app.modules.pipeline.service import strip_warning_prefix

    assert strip_warning_prefix(f"{WARNING_PREFIX}\n\nHello") == "Hello"
    assert strip_warning_prefix("  Hello ") == "Hello"


def test_seed_index_ignores_live_index():
    from app.modules.pipeline.service import build_seed_index

    assert len(build_seed_index().articles) == len(ARTICLES)


@pytest.mark.parametrize(
    "expected, top3, score, correct",
    [("KB-001", ["KB-001"], 0.50, True), ("KB-001", ["KB-002"], 0.50, False),
     ("KB-001", ["KB-001"], 0.30, False), (None, ["KB-001"], 0.30, True), (None, ["KB-001"], 0.50, False)],
)
def test_match_decision_correctness(expected, top3, score, correct):
    from app.modules.evaluation.service import is_correct

    assert is_correct(expected, top3, score, threshold=0.45) is correct


def test_missing_info_flags_vague_ticket():
    from app.modules.pipeline.missing_info import detect_missing
    from app.modules.pipeline.normalize import normalize

    description = "a claim i created yesterday has disappeared, search says not found"
    norm = _call(normalize, description, None, None)
    missing = _call(detect_missing, norm, description)
    assert "Application name" in missing
    assert "Error code / error message" in missing
