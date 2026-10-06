"""Threshold tuning CLI (plan Section 10). TUNING split only — never test/holdout.

Run from backend/:  python -m app.modules.evaluation.tune

Groq classifications are cached in data/tuning_cache.json (gitignored), so reruns are free.
Delete that file after changing the classification prompt. Set the printed best value as
MATCH_THRESHOLD in backend/.env by hand.
"""
import json

from app.core import config
from app.modules.evaluation.service import analyze, is_correct, load_labeled_tickets
from app.modules.pipeline import service as pipeline_service

CACHE_FILE = config.DATA_DIR / "tuning_cache.json"
THRESHOLDS = [round(0.25 + 0.05 * i, 2) for i in range(10)]  # 0.25 … 0.70


def _load_cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def tune() -> float:
    """Print match-decision accuracy per threshold on the tuning split; return the best threshold.

    Ties: the middle of the best-scoring range, leaning higher on an even count — a wrong
    auto-answer is worse than an extra analyst review.
    """
    tickets = load_labeled_tickets(("tuning",))
    cache = _load_cache()
    cached_before = len(cache)
    seed_index = pipeline_service.build_seed_index()

    scored = []  # (ticket, top3, top_score)
    try:
        for t in tickets:
            result = analyze(t, cache, seed_index)
            scored.append((t, [r["article_id"] for r in result["results"]], result["top_score"]))
    finally:
        CACHE_FILE.write_text(json.dumps(cache, indent=1), encoding="utf-8")

    n_match = sum(1 for t, _, _ in scored if t["expected_article"])
    n_none = len(scored) - n_match
    print(f"Tuning split: {len(scored)} tickets ({n_match} with an article, {n_none} no-match); "
          f"Groq calls: {len(cache) - cached_before} (cache: {CACHE_FILE.name})\n")

    print(f"{'threshold':>9}  {'accuracy':>8}  {'match ok':>9}  {'no-match ok':>11}")
    accuracy = {}
    for th in THRESHOLDS:
        ok = [is_correct(t["expected_article"], top3, s, th) for t, top3, s in scored]
        match_ok = sum(o for o, (t, _, _) in zip(ok, scored) if t["expected_article"])
        accuracy[th] = sum(ok) / len(ok)
        print(f"{th:>9.2f}  {accuracy[th]:>8.2%}  {match_ok:>4}/{n_match:<4}  {sum(ok) - match_ok:>6}/{n_none:<4}")

    best_acc = max(accuracy.values())
    tied = sorted(th for th, acc in accuracy.items() if acc == best_acc)
    best = tied[len(tied) // 2]  # middle of the tied range; upper middle on an even count

    print(f"\nBest accuracy {best_acc:.2%} at threshold(s) {', '.join(f'{t:.2f}' for t in tied)}")
    print(f"Recommended MATCH_THRESHOLD={best:.2f}  (current: {config.MATCH_THRESHOLD:.2f})")

    print("\nPer-ticket top scores:")
    for t, top3, s in sorted(scored, key=lambda x: x[2]):
        expected = t["expected_article"] or "none"
        hit = "in top3" if t["expected_article"] in top3 else ("-" if not t["expected_article"] else "NOT in top3")
        print(f"  {t['id']}  {s:.3f}  expected={expected:<7} {hit}")
    return best


if __name__ == "__main__":
    import sys

    from app.core.exceptions import GroqError

    try:
        tune()
    except GroqError as exc:
        sys.exit(f"Tuning stopped — {exc.detail} (classifications so far are cached; rerun to continue)")
