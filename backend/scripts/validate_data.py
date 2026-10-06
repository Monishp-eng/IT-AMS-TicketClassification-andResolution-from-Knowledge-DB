"""Validate backend/data against IMPLEMENTATION_PLAN.md §4 and print summary tables.

Usage (from backend/):  python scripts/validate_data.py [data_dir]

Also runs a standalone reference scorer (§6.5 formula, labeled classification,
no Groq) as a data-quality sanity check. It is independent of the app code on
purpose, so it validates the data, not the implementation.
Exit code 1 if any structural check fails.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data"
APPS = ["HR Portal", "PayFlow Payroll", "OrderHub", "InvenTrack", "ClaimDesk"]
CODE_RE = re.compile(r"^(AUTH|PERF|BATCH|API|DATA)-\d{3}$")
TICKET_CODE_RE = re.compile(r"\b[A-Z]{2,6}-\d{3,5}\b", re.I)

# Ticket type labels (not part of the §4.4 schema, so kept here). Update when tickets change.
TYPES = {
    **{f"T-{i:03d}": "clear" for i in list(range(1, 11)) + list(range(21, 25))},
    **{f"T-{i:03d}": "paraphrased" for i in [11, 12, 13, 14, 15, 16, 25, 26]},
    **{f"T-{i:03d}": "vague" for i in [17, 18, 27, 29]},
    **{f"T-{i:03d}": "no-match" for i in [19, 20, 28, 30]},
}

cats = json.load(open(DATA / "categories.json", encoding="utf-8"))
arts = json.load(open(DATA / "articles.json", encoding="utf-8"))
tix = json.load(open(DATA / "tickets.json", encoding="utf-8"))
valid = {(c["category"], s) for c in cats for s in c["subcategories"]}
errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


# --- Articles ---------------------------------------------------------------
check(len(arts) == 15, f"expected 15 articles, got {len(arts)}")
art_ids = [a["id"] for a in arts]
check(len(set(art_ids)) == len(art_ids), "duplicate article ids")
all_codes = [c for a in arts for c in a["error_codes"]]
check(len(set(all_codes)) == len(all_codes), f"duplicate error codes: {[c for c, n in Counter(all_codes).items() if n > 1]}")
for a in arts:
    i = a["id"]
    check((a["category"], a["subcategory"]) in valid, f"{i}: bad category/subcategory")
    check(a["app"] in APPS, f"{i}: unknown app {a['app']}")
    check(1 <= len(a["error_codes"]) <= 2, f"{i}: needs 1-2 error codes")
    check(all(CODE_RE.match(c) for c in a["error_codes"]), f"{i}: bad error code format {a['error_codes']}")
    check(4 <= len(a["keywords"]) <= 8, f"{i}: needs 4-8 keywords")
    check(all(k == k.lower() for k in a["keywords"]), f"{i}: keywords must be lowercase")
    check(3 <= len(a["steps"]) <= 5, f"{i}: needs 3-5 steps")
    owner = next(c["team"] for c in cats if c["category"] == a["category"])
    check(owner in a["escalation"], f"{i}: escalation must name {owner}")
    for f in ("title", "symptoms", "cause", "prerequisites", "escalation"):
        check(bool(a.get(f)), f"{i}: empty {f}")
per_cat = Counter(a["category"] for a in arts)
check(all(per_cat[c["category"]] == 3 for c in cats), f"need 3 articles per category: {dict(per_cat)}")

# --- Tickets ----------------------------------------------------------------
check(len(tix) == 30, f"expected 30 tickets, got {len(tix)}")
t_ids = [t["id"] for t in tix]
check(len(set(t_ids)) == len(t_ids), "duplicate ticket ids")
splits = Counter(t["split"] for t in tix)
check(splits == {"tuning": 20, "test": 8, "holdout": 2}, f"split counts {dict(splits)}")
for t in tix:
    i = t["id"]
    check(t["expected_article"] is None or t["expected_article"] in art_ids, f"{i}: unknown expected_article")
    check((t["expected_category"], t["expected_subcategory"]) in valid, f"{i}: bad category/subcategory")
    check(t["app"] is None or t["app"] in APPS, f"{i}: unknown app")
    check(i in TYPES, f"{i}: no type label")
    if t["expected_article"]:
        a = next(a for a in arts if a["id"] == t["expected_article"])
        check((a["category"], a["subcategory"]) == (t["expected_category"], t["expected_subcategory"]),
              f"{i}: category differs from its expected article")
    ty = TYPES.get(i)
    has_code = bool(t["error_text"] or TICKET_CODE_RE.search(t["description"]))
    if ty == "clear":
        check(t["app"] and t["error_text"], f"{i}: clear ticket needs app + error code")
    if ty == "vague":
        check(not t["app"] or not has_code, f"{i}: vague ticket must miss app or error code")
    if ty == "no-match":
        check(t["expected_article"] is None, f"{i}: no-match must have null expected_article")
check(any(t["split"] == "test" and t["expected_article"] is None for t in tix), "need a no-match ticket in test")
check(all(TYPES[t["id"]] in ("vague", "no-match") for t in tix if t["split"] == "holdout"), "holdout must be ambiguous/no-match")
spike = [t for t in tix if (t["expected_category"], t["expected_subcategory"], t["app"]) == ("Batch Job", "Job failed", "PayFlow Payroll")]
check(len(spike) >= 6, f"need >=6 spike tickets, got {len(spike)}")
check(len({t["split"] for t in spike}) == 3, "spike tickets should span all splits")
covered = {t["expected_article"] for t in tix if t["expected_article"]}


# --- Summary tables ---------------------------------------------------------
def table(title, rows_key, cols_key):
    rows = sorted({rows_key(t) for t in tix})
    cols = ["tuning", "test", "holdout"]
    print(f"\n{title:<34}" + "".join(f"{c:>9}" for c in cols) + f"{'total':>8}")
    for r in rows:
        counts = [sum(1 for t in tix if rows_key(t) == r and cols_key(t) == c) for c in cols]
        print(f"{r:<34}" + "".join(f"{n:>9}" for n in counts) + f"{sum(counts):>8}")


table("Category / subcategory", lambda t: f"{t['expected_category']} / {t['expected_subcategory']}", lambda t: t["split"])
table("Type", lambda t: TYPES[t["id"]], lambda t: t["split"])
table("App", lambda t: t["app"] or "(none)", lambda t: t["split"])
print(f"\nArticles per category: {dict(per_cat)}")
print(f"Articles per app:      {dict(Counter(a['app'] for a in arts))}")
print(f"Articles covered by a ticket: {len(covered)}/15  missing: {sorted(set(art_ids) - covered)}")
print(f"Spike set (Batch Job/Job failed/PayFlow): {len(spike)} -> {[t['id'] for t in spike]}")

# --- Reference retrieval sanity check (§6.5 formula, expected classification, no Groq) ---
W = dict(tfidf=0.35, kw=0.25, code=0.15, cat=0.15, app=0.10)
docs = [" ".join([a["title"], a["symptoms"], a["cause"], " ".join(a["keywords"]), " ".join(a["steps"])]) for a in arts]
vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
M = vec.fit_transform(docs)
print(f"\nReference scorer (threshold 0.45):\n{'id':<6}{'type':<12}{'expected':<9}{'top3':<24}{'top':>6}  verdict")
for t in tix:
    text = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\- ]", " ", t["description"].lower())).strip()
    m = TICKET_CODE_RE.search(t["error_text"] or "") or TICKET_CODE_RE.search(t["description"])
    code = m.group(0).upper() if m else None
    app = t["app"] or next((x for x in APPS if x.lower() in t["description"].lower()), None)
    sims = cosine_similarity(vec.transform([text]), M)[0]
    words = set(text.split())
    scored = []
    for a, s in zip(arts, sims):
        kw = sum(k in words for k in a["keywords"]) / len(a["keywords"])
        cat = 1.0 if (a["category"], a["subcategory"]) == (t["expected_category"], t["expected_subcategory"]) else 0.5 if a["category"] == t["expected_category"] else 0.0
        r = W["tfidf"] * s + W["kw"] * kw + W["code"] * (code in a["error_codes"]) + W["cat"] * cat + W["app"] * (app == a["app"])
        scored.append((r, a["id"]))
    scored.sort(reverse=True)
    top3 = [i for _, i in scored[:3]]
    top = scored[0][0]
    exp = t["expected_article"]
    ok = (exp in top3 and top >= 0.45) if exp else top < 0.45
    print(f"{t['id']:<6}{TYPES[t['id']]:<12}{str(exp):<9}{','.join(top3):<24}{top:>6.2f}  {'ok' if ok else 'MISS'}")

print("\n" + ("ALL CHECKS PASSED" if not errors else "ERRORS:\n  " + "\n  ".join(errors)))
sys.exit(1 if errors else 0)
