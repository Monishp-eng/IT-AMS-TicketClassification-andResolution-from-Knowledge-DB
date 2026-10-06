// AdminView — plan Section 8: Spike Alerts, Escalations, Knowledge Base, Evaluation.
import { useState } from "react";
import {
  createArticle,
  getAlerts,
  getArticles,
  getEscalations,
  notifyAlert,
  runEvaluation,
} from "../api/admin";
import { EmptyState, ErrorMessage, Spinner, Toast, useToast } from "../components/Feedback.jsx";
import SourceBadge from "../components/SourceBadge.jsx";
import { APPS, CATEGORIES, REFRESH_MS, subcategoriesFor } from "../constants";
import usePolling from "../hooks/usePolling";
import { formatTime, pct } from "../utils";

// ---------------------------------------------------------------- Spike Alerts
function AlertsTab({ alerts, error, loading, reload, setAlerts, showToast }) {
  const [busyId, setBusyId] = useState(null);
  const [actionError, setActionError] = useState(null);

  async function notify(alert) {
    setBusyId(alert.id);
    setActionError(null);
    try {
      const updated = await notifyAlert(alert.id);
      setAlerts((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      showToast(`${alert.team} marked as notified`);
    } catch (err) {
      setActionError(err);
    } finally {
      setBusyId(null);
    }
  }

  if (loading && !alerts) return <Spinner label="Loading alerts…" />;
  return (
    <>
      {(error || actionError) && <ErrorMessage error={actionError || error} onRetry={reload} />}
      {alerts?.length ? (
        <div className="alert-grid">
          {alerts.map((a) => {
            const open = a.status === "OPEN";
            return (
              <article key={a.id} className={`spike-card ${open ? "spike-open" : "spike-done"}`}>
                <header className="spike-head">
                  <span className={`badge ${open ? "badge-red" : "badge-gray"}`}>
                    {open ? "OPEN" : "TEAM NOTIFIED"}
                  </span>
                  <span className="muted small">{formatTime(a.created_at)}</span>
                </header>
                <div className="spike-title">
                  {open && "🚨 "}
                  {a.category} / {a.subcategory}
                </div>
                <div className="spike-count">
                  <strong>{a.ticket_count}</strong> tickets in 30 min — something may be broken
                </div>
                <div className="small">Owning team: <strong>{a.team}</strong></div>
                <div className="chips">
                  {a.ticket_ids.map((id) => (
                    <span className="chip" key={id}>{id}</span>
                  ))}
                </div>
                {open && (
                  <button className="btn btn-danger" onClick={() => notify(a)} disabled={busyId === a.id}>
                    {busyId === a.id ? <Spinner label="Notifying…" size="sm" /> : `Mark ${a.team} notified`}
                  </button>
                )}
              </article>
            );
          })}
        </div>
      ) : (
        <EmptyState icon="✅" title="No spike alerts">
          An alert appears when 6+ tickets of the same type arrive within 30 minutes.
        </EmptyState>
      )}
    </>
  );
}

// ---------------------------------------------------------------- Escalations
function EscalationsTab() {
  const { data, error, loading, reload } = usePolling(getEscalations, REFRESH_MS);
  if (loading && !data) return <Spinner label="Loading escalations…" />;
  return (
    <>
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {data?.length ? (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Category</th>
                <th>Team</th>
                <th>Analyst feedback</th>
                <th>Approved by</th>
                <th>Approved</th>
              </tr>
            </thead>
            <tbody>
              {data.map((e) => (
                <tr key={e.id}>
                  <td>
                    <strong>{e.id}</strong>
                    <div className="muted small clamp" title={e.description}>{e.description}</div>
                  </td>
                  <td>{e.category}<div className="muted small">{e.subcategory}</div></td>
                  <td><strong>{e.team}</strong></td>
                  <td className="prewrap">{e.analyst_feedback || <span className="muted">—</span>}</td>
                  <td title={e.approved_by_username || ""}>{e.approved_by_name || e.approved_by_username || "—"}</td>
                  <td className="nowrap">{formatTime(e.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState icon="📨" title="No escalations yet">Tickets approved by an analyst appear here with their team.</EmptyState>
      )}
    </>
  );
}

// ---------------------------------------------------------------- Knowledge Base
const splitList = (text, sep) => text.split(sep).map((s) => s.trim()).filter(Boolean);
const EMPTY_ARTICLE = {
  title: "", category: CATEGORIES[0].category, subcategory: CATEGORIES[0].subcategories[0], app: "",
  error_codes: "", keywords: "", symptoms: "", cause: "", prerequisites: "", steps: "", escalation: "",
};

function ArticleForm({ onCreated }) {
  const [form, setForm] = useState(EMPTY_ARTICLE);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const article = await createArticle({
        ...form,
        app: form.app || null,
        error_codes: splitList(form.error_codes, ","),
        keywords: splitList(form.keywords, ","),
        steps: splitList(form.steps, "\n"),
      });
      setForm(EMPTY_ARTICLE);
      onCreated(article);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="card article-form" onSubmit={submit}>
      <h3>Add a KB article</h3>
      <label className="field"><span>Title *</span><input value={form.title} onChange={set("title")} required /></label>
      <div className="field-row">
        <label className="field">
          <span>Category</span>
          <select
            value={form.category}
            onChange={(e) => setForm((f) => ({ ...f, category: e.target.value, subcategory: subcategoriesFor(e.target.value)[0] }))}
          >
            {CATEGORIES.map((c) => <option key={c.category}>{c.category}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Subcategory</span>
          <select value={form.subcategory} onChange={set("subcategory")}>
            {subcategoriesFor(form.category).map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
      </div>
      <div className="field-row">
        <label className="field">
          <span>Application</span>
          <select value={form.app} onChange={set("app")}>
            <option value="">Any app</option>
            {APPS.map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
        <label className="field"><span>Error codes (comma-separated)</span><input value={form.error_codes} onChange={set("error_codes")} placeholder="PERF-777" /></label>
      </div>
      <label className="field"><span>Keywords (comma-separated)</span><input value={form.keywords} onChange={set("keywords")} placeholder="vpn, disconnect, timeout" /></label>
      <label className="field"><span>Symptoms</span><textarea rows={2} value={form.symptoms} onChange={set("symptoms")} /></label>
      <label className="field"><span>Cause</span><textarea rows={2} value={form.cause} onChange={set("cause")} /></label>
      <label className="field"><span>Prerequisites</span><input value={form.prerequisites} onChange={set("prerequisites")} /></label>
      <label className="field"><span>Steps * (one per line)</span><textarea rows={4} value={form.steps} onChange={set("steps")} required /></label>
      <label className="field"><span>Escalation</span><input value={form.escalation} onChange={set("escalation")} placeholder="Escalate to … if …" /></label>
      <ErrorMessage error={error} />
      <button className="btn btn-primary" disabled={saving}>
        {saving ? <Spinner label="Saving…" size="sm" /> : "Add article"}
      </button>
    </form>
  );
}

function KnowledgeBaseTab({ showToast }) {
  const { data, setData, error, loading, reload } = usePolling(getArticles, 0);

  function handleCreated(article) {
    setData((prev) => [...(prev || []), article]);
    showToast(`${article.id} added — the retrieval index was rebuilt`);
  }

  const counts = (data || []).reduce((acc, a) => ({ ...acc, [a.source]: (acc[a.source] || 0) + 1 }), {});

  return (
    <div className="kb-layout">
      <section>
        <div className="section-head">
          <h3>{data ? `${data.length} articles` : "Articles"}</h3>
          <span className="muted small">
            {Object.entries(counts).map(([s, n]) => `${n} ${s}`).join(" · ")}
          </span>
        </div>
        {error && <ErrorMessage error={error} onRetry={reload} />}
        {loading && !data ? (
          <Spinner label="Loading articles…" />
        ) : data?.length ? (
          <div className="kb-list">
            {data.map((a) => (
              <details key={a.id} className="kb-item">
                <summary>
                  <strong>{a.id}</strong>
                  <span className="kb-title">{a.title}</span>
                  <SourceBadge source={a.source} />
                </summary>
                <div className="kb-body">
                  <div className="small muted">
                    {a.category} / {a.subcategory} · {a.app || "Any app"}
                    {a.error_codes.length > 0 && ` · ${a.error_codes.join(", ")}`}
                  </div>
                  {a.symptoms && <p><strong>Symptoms:</strong> {a.symptoms}</p>}
                  <ol className="steps">{a.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
                  {a.escalation && <p className="small"><strong>Escalation:</strong> {a.escalation}</p>}
                  <div className="chips">{a.keywords.map((k) => <span className="chip" key={k}>{k}</span>)}</div>
                </div>
              </details>
            ))}
          </div>
        ) : (
          <EmptyState icon="📚" title="No articles" />
        )}
      </section>
      <ArticleForm onCreated={handleCreated} />
    </div>
  );
}

// ---------------------------------------------------------------- Evaluation
const METRICS = [
  ["category_accuracy", "Category accuracy"],
  ["subcategory_accuracy", "Subcategory accuracy"],
  ["top1_article_accuracy", "Top-1 article accuracy"],
  ["top3_article_hit_rate", "Top-3 article hit rate"],
  ["no_match_accuracy", "No-match accuracy"],
  ["match_decision_accuracy", "Match-decision accuracy"],
];

function EvaluationTab({ report, setReport }) {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState(null);

  async function run() {
    setRunning(true);
    setError(null);
    try {
      setReport(await runEvaluation());
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  }

  return (
    <>
      <div className="eval-bar">
        <p className="muted">
          Runs the pipeline on the labeled <strong>test + holdout</strong> tickets only (never the tuning split),
          against the original knowledge base. Nothing is saved.
        </p>
        <button className="btn btn-primary" onClick={run} disabled={running}>
          {running ? <Spinner label="Evaluating… (~15 s)" size="sm" /> : report ? "Run again" : "Run evaluation"}
        </button>
      </div>
      <ErrorMessage error={error} />

      {report && (
        <>
          <div className="metric-grid">
            {METRICS.map(([key, label]) => (
              <div className="metric-card" key={key}>
                <div className="metric-value">{pct(report[key])}</div>
                <div className="metric-label">{label}</div>
              </div>
            ))}
            <div className="metric-card metric-neutral">
              <div className="metric-value">{report.threshold.toFixed(2)}</div>
              <div className="metric-label">Match threshold · {report.evaluated} tickets</div>
            </div>
          </div>

          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Ticket</th><th>Split</th><th>Expected category</th><th>Predicted</th>
                  <th>Expected article</th><th>Top 3</th><th className="num">Score</th><th>Decision</th><th>Correct</th>
                </tr>
              </thead>
              <tbody>
                {report.results.map((r) => {
                  const catOk = r.predicted_category === r.expected_category && r.predicted_subcategory === r.expected_subcategory;
                  return (
                    <tr key={r.id}>
                      <td><strong>{r.id}</strong></td>
                      <td><span className={`badge ${r.split === "holdout" ? "badge-amber" : "badge-gray"}`}>{r.split}</span></td>
                      <td>{r.expected_category}<div className="muted small">{r.expected_subcategory}</div></td>
                      <td className={catOk ? "" : "cell-bad"}>{r.predicted_category}<div className="muted small">{r.predicted_subcategory}</div></td>
                      <td>{r.expected_article || <span className="muted">none</span>}</td>
                      <td className="small">
                        {r.top3.map((id) => (
                          <span key={id} className={`chip ${id === r.expected_article ? "chip-match" : ""}`}>{id}</span>
                        ))}
                      </td>
                      <td className="num">{r.top_score.toFixed(2)}</td>
                      <td>{r.decision === "MATCH" ? "Match" : "No match"}</td>
                      <td className="center-text" aria-label={r.correct ? "correct" : "wrong"}>{r.correct ? "✅" : "❌"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      {!report && !running && !error && (
        <EmptyState icon="📊" title="No evaluation run yet">Click “Run evaluation” to measure accuracy.</EmptyState>
      )}
    </>
  );
}

// ---------------------------------------------------------------- Shell
const TABS = [
  { id: "alerts", label: "Spike Alerts" },
  { id: "escalations", label: "Escalations" },
  { id: "kb", label: "Knowledge Base" },
  { id: "evaluation", label: "Evaluation" },
];

export default function AdminView() {
  const [active, setActive] = useState("alerts");
  const [toast, showToast] = useToast();
  const [report, setReport] = useState(null); // kept here so it survives tab switches
  // Alerts poll on every tab so the red count badge stays live.
  const alerts = usePolling(getAlerts, REFRESH_MS);
  const openCount = (alerts.data || []).filter((a) => a.status === "OPEN").length;

  return (
    <div>
      <nav className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={t.id === active}
            className={`tab ${t.id === active ? "active" : ""}`}
            onClick={() => setActive(t.id)}
          >
            {t.label}
            {t.id === "alerts" && openCount > 0 && <span className="tab-badge" aria-label={`${openCount} open`}>{openCount}</span>}
          </button>
        ))}
      </nav>
      <section className="card tab-panel">
        {active === "alerts" && (
          <AlertsTab
            alerts={alerts.data}
            error={alerts.error}
            loading={alerts.loading}
            reload={alerts.reload}
            setAlerts={alerts.setData}
            showToast={showToast}
          />
        )}
        {active === "escalations" && <EscalationsTab />}
        {active === "kb" && <KnowledgeBaseTab showToast={showToast} />}
        {active === "evaluation" && <EvaluationTab report={report} setReport={setReport} />}
      </section>
      <Toast toast={toast} />
    </div>
  );
}
