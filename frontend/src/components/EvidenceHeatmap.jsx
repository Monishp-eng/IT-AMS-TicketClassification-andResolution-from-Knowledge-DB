// "Why this answer?" — top-3 retrieval evidence with every hybrid score component (plan Section 8).
// Weights mirror backend/app/modules/pipeline/retrieve.py WEIGHTS.
const COMPONENTS = [
  { key: "s_tfidf", label: "TF-IDF", weight: 0.35 },
  { key: "s_keyword", label: "Keyword", weight: 0.25 },
  { key: "s_errorcode", label: "Error code", weight: 0.15 },
  { key: "s_category", label: "Category", weight: 0.15 },
  { key: "s_app", label: "App", weight: 0.1 },
];

const pct = (v) => `${Math.round(Math.max(0, Math.min(1, v || 0)) * 100)}%`;

function ScoreBar({ label, value, weight }) {
  // Color intensity grows with the score.
  const alpha = 0.25 + 0.75 * Math.max(0, Math.min(1, value || 0));
  return (
    <div className="score-row">
      <span className="score-label">
        {label} <span className="muted">×{weight}</span>
      </span>
      <div className="bar-track">
        <div className="bar-fill" style={{ width: pct(value), opacity: alpha }} />
      </div>
      <span className="score-value">{(value || 0).toFixed(2)}</span>
    </div>
  );
}

// `threshold` comes from the API (ticket.match_threshold or the evaluation report's threshold),
// never hardcoded here — it is tuned in backend/.env (MATCH_THRESHOLD).
export default function EvidenceHeatmap({ evidence = [], threshold }) {
  if (!evidence.length) return <p className="muted">No retrieval evidence for this ticket.</p>;

  const hasThreshold = typeof threshold === "number";
  const top = evidence[0]?.r_total ?? 0;
  const passed = hasThreshold && top >= threshold;

  return (
    <div className="heatmap">
      {hasThreshold ? (
        <div className={`threshold-summary ${passed ? "pass" : "fail"}`}>
          Top score <strong>{top.toFixed(2)}</strong> {passed ? "≥" : "<"} threshold{" "}
          <strong>{threshold.toFixed(2)}</strong> → {passed ? "reliable KB match" : "no reliable match"}
        </div>
      ) : (
        <div className="threshold-summary">
          Top score <strong>{top.toFixed(2)}</strong> (threshold unavailable)
        </div>
      )}

      {evidence.map((item, i) => {
        const itemPassed = hasThreshold && item.r_total >= threshold;
        return (
          <div className="evidence-card" key={item.article_id}>
            <div className="evidence-head">
              <span className="muted">#{item.rank ?? i + 1}</span>
              <strong>{item.article_id}</strong>
              <span className="evidence-title">{item.title}</span>
              {hasThreshold && (
                <span className={`badge ${itemPassed ? "badge-green" : "badge-gray"}`}>
                  {itemPassed ? "pass" : "below"}
                </span>
              )}
            </div>

            <div className="score-row total">
              <span className="score-label">
                <strong>Total R</strong>
              </span>
              <div className="bar-track">
                <div className="bar-fill total" style={{ width: pct(item.r_total) }} />
                {hasThreshold && (
                  <div className="threshold-line" style={{ left: pct(threshold) }} title={`threshold ${threshold}`} />
                )}
              </div>
              <span className="score-value">
                <strong>{item.r_total.toFixed(2)}</strong>
              </span>
            </div>

            {COMPONENTS.map((c) => (
              <ScoreBar key={c.key} label={c.label} value={item[c.key]} weight={c.weight} />
            ))}

            <div className="chips">
              {(item.matched_terms || []).length ? (
                item.matched_terms.map((t) => (
                  <span className="chip chip-match" key={t}>
                    {t}
                  </span>
                ))
              ) : (
                <span className="muted small">No matched terms</span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
