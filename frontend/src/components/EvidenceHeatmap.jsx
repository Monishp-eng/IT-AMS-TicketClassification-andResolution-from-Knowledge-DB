// Retrieval evidence for analysts and admins: top-3 articles with every hybrid score component.
// Weights mirror backend/app/modules/pipeline/retrieve.py WEIGHTS.
const COMPONENTS = [
  { key: "s_tfidf", label: "TF-IDF", weight: 0.35 },
  { key: "s_keyword", label: "Keyword", weight: 0.25 },
  { key: "s_errorcode", label: "Error code", weight: 0.15 },
  { key: "s_category", label: "Category", weight: 0.15 },
  { key: "s_app", label: "Application", weight: 0.1 },
];

const clamp = (v) => Math.max(0, Math.min(1, v || 0));
const pct = (v) => `${Math.round(clamp(v) * 100)}%`;

function ScoreBar({ label, value, weight }) {
  return (
    <div className="score-row">
      <span className="score-label">
        {label} <span className="muted">×{weight}</span>
      </span>
      <div className="bar-track">
        <div className="bar-fill" style={{ width: pct(value), opacity: 0.35 + 0.65 * clamp(value) }} />
      </div>
      <span className="score-value">{(value || 0).toFixed(2)}</span>
    </div>
  );
}

// `threshold` comes from the API (ticket.match_threshold), never hardcoded here.
export default function EvidenceHeatmap({ evidence = [], threshold }) {
  if (!evidence.length) return <p className="muted">No retrieval evidence for this ticket.</p>;

  const hasThreshold = typeof threshold === "number";
  const top = evidence[0]?.r_total ?? 0;
  const passed = hasThreshold && top >= threshold;

  return (
    <div className="heatmap">
      <p className="threshold-summary">
        Top score <strong>{top.toFixed(2)}</strong>
        {hasThreshold && (
          <>
            {" "}is {passed ? "at or above" : "below"} the match threshold <strong>{threshold.toFixed(2)}</strong>:{" "}
            {passed ? "reliable knowledge base match." : "no reliable match."}
          </>
        )}
      </p>

      {evidence.map((item, i) => {
        const itemPassed = hasThreshold && item.r_total >= threshold;
        return (
          <div className="evidence-card" key={item.article_id}>
            <div className="evidence-head">
              <span className="muted">#{item.rank ?? i + 1}</span>
              <span className="mono">{item.article_id}</span>
              <span className="evidence-title">{item.title}</span>
              {hasThreshold && (
                <span className={`pill ${itemPassed ? "pill-ok" : "pill-neutral"}`}>{itemPassed ? "Above threshold" : "Below threshold"}</span>
              )}
            </div>

            <div className="score-row total">
              <span className="score-label">Total R</span>
              <div className="bar-track">
                <div className="bar-fill total" style={{ width: pct(item.r_total) }} />
                {hasThreshold && <div className="threshold-line" style={{ left: pct(threshold) }} title={`Threshold ${threshold}`} />}
              </div>
              <span className="score-value"><strong>{item.r_total.toFixed(2)}</strong></span>
            </div>

            {COMPONENTS.map((c) => (
              <ScoreBar key={c.key} label={c.label} value={item[c.key]} weight={c.weight} />
            ))}

            <div className="terms">
              <span className="muted">Matched terms:</span>{" "}
              {(item.matched_terms || []).length ? (
                item.matched_terms.map((t) => <span className="tag" key={t}>{t}</span>)
              ) : (
                <span className="muted">none</span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
