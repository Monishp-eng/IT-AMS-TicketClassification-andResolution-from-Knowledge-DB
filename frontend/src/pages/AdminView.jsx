// AdminView: Spike alerts, Escalations, Knowledge base, Evaluation.
import { Fragment, useState } from "react";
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

// ---------------------------------------------------------------- Spike alerts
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

  if (loading && !alerts) return <Spinner label="Loading…" />;
  return (
    <>
      <p className="muted tab-intro">An alert opens when 6 or more tickets of the same category and subcategory arrive within 30 minutes.</p>
      {(error || actionError) && <ErrorMessage error={actionError || error} onRetry={reload} />}
      {alerts?.length ? (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Category</th>
                <th>Owning team</th>
                <th className="num">Tickets</th>
                <th>Ticket IDs</th>
                <th>Raised</th>
                <th aria-label="Action" />
              </tr>
            </thead>
            <tbody>
              {alerts.map((a) => {
                const open = a.status === "OPEN";
                return (
                  <tr key={a.id} className={open ? "spike-open" : "spike-done"}>
                    <td><span className={`pill ${open ? "pill-danger" : "pill-neutral"}`}>{open ? "Open" : "Team notified"}</span></td>
                    <td>{a.category}<div className="muted">{a.subcategory}</div></td>
                    <td>{a.team}</td>
                    <td className="num">{a.ticket_count}</td>
                    <td className="ids">{a.ticket_ids.map((id) => <span className="tag mono" key={id}>{id}</span>)}</td>
                    <td className="nowrap">{formatTime(a.created_at)}</td>
                    <td className="nowrap">
                      {open && (
                        <button className="btn btn-primary btn-sm" onClick={() => notify(a)} disabled={busyId === a.id}>
                          {busyId === a.id ? <Spinner label="Saving…" /> : `Mark ${a.team} notified`}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No spike alerts" />
      )}
    </>
  );
}

// ---------------------------------------------------------------- Escalations
function EscalationsTab() {
  const { data, error, loading, reload } = usePolling(getEscalations, REFRESH_MS);
  if (loading && !data) return <Spinner label="Loading…" />;
  return (
    <>
      <p className="muted tab-intro">Tickets resolved by an analyst, copied here with the owning team.</p>
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {data?.length ? (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Category</th>
                <th>Team</th>
                <th>Analyst note</th>
                <th>Approved by</th>
                <th>Approved</th>
              </tr>
            </thead>
            <tbody>
              {data.map((e) => (
                <tr key={e.id}>
                  <td>
                    <span className="mono">{e.id}</span>
                    <div className="muted clamp" title={e.description}>{e.description}</div>
                  </td>
                  <td>{e.category}<div className="muted">{e.subcategory}</div></td>
                  <td>{e.team}</td>
                  <td className="prewrap">{e.analyst_feedback || <span className="muted">None</span>}</td>
                  <td title={e.approved_by_username || ""}>{e.approved_by_name || e.approved_by_username || "Unknown"}</td>
                  <td className="nowrap">{formatTime(e.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No escalations yet" />
      )}
    </>
  );
}

// ---------------------------------------------------------------- Knowledge base
const splitList = (text, sep) => text.split(sep).map((s) => s.trim()).filter(Boolean);
const EMPTY_ARTICLE = {
  title: "", category: CATEGORIES[0].category, subcategory: CATEGORIES[0].subcategories[0], app: "",
  error_codes: "", keywords: "", symptoms: "", cause: "", prerequisites: "", steps: "", escalation: "",
};

function ArticleForm({ onCreated, onCancel }) {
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
    <form className="subpanel article-form" onSubmit={submit}>
      <h3 className="section-label">New article</h3>
      <label className="field"><span>Title</span><input value={form.title} onChange={set("title")} required /></label>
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
        <label className="field">
          <span>Application</span>
          <select value={form.app} onChange={set("app")}>
            <option value="">Any application</option>
            {APPS.map((a) => <option key={a}>{a}</option>)}
          </select>
        </label>
      </div>
      <div className="field-row">
        <label className="field"><span>Error codes (comma-separated)</span><input value={form.error_codes} onChange={set("error_codes")} placeholder="PERF-777" /></label>
        <label className="field"><span>Keywords (comma-separated)</span><input value={form.keywords} onChange={set("keywords")} placeholder="vpn, disconnect, timeout" /></label>
      </div>
      <div className="field-row">
        <label className="field"><span>Symptoms</span><textarea rows={2} value={form.symptoms} onChange={set("symptoms")} /></label>
        <label className="field"><span>Cause</span><textarea rows={2} value={form.cause} onChange={set("cause")} /></label>
      </div>
      <label className="field"><span>Prerequisites</span><input value={form.prerequisites} onChange={set("prerequisites")} /></label>
      <label className="field"><span>Steps (one per line)</span><textarea rows={4} value={form.steps} onChange={set("steps")} required /></label>
      <label className="field"><span>Escalation</span><input value={form.escalation} onChange={set("escalation")} placeholder="Escalate to … if …" /></label>
      <ErrorMessage error={error} />
      <div className="actions-row">
        <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={saving}>Cancel</button>
        <button className="btn btn-primary" disabled={saving}>{saving ? <Spinner label="Saving…" /> : "Add article"}</button>
      </div>
    </form>
  );
}

function KnowledgeBaseTab({ showToast }) {
  const { data, setData, error, loading, reload } = usePolling(getArticles, 0);
  const [openId, setOpenId] = useState(null);
  const [adding, setAdding] = useState(false);

  function handleCreated(article) {
    setData((prev) => [...(prev || []), article]);
    setAdding(false);
    showToast(`${article.id} added; the search index was rebuilt`);
  }

  const counts = (data || []).reduce((acc, a) => ({ ...acc, [a.source]: (acc[a.source] || 0) + 1 }), {});
  const toggle = (id) => setOpenId((cur) => (cur === id ? null : id));

  return (
    <>
      <div className="tab-toolbar">
        <span className="muted">
          {data ? `${data.length} articles` : ""}
          {data && ` (${Object.entries(counts).map(([s, n]) => `${n} ${s}`).join(", ")})`}
        </span>
        {!adding && <button className="btn btn-secondary btn-sm" onClick={() => setAdding(true)}>New article</button>}
      </div>
      {adding && <ArticleForm onCreated={handleCreated} onCancel={() => setAdding(false)} />}
      {error && <ErrorMessage error={error} onRetry={reload} />}
      {loading && !data ? (
        <Spinner label="Loading…" />
      ) : data?.length ? (
        <div className="table-wrap">
          <table className="table table-select">
            <thead>
              <tr>
                <th>ID</th>
                <th>Title</th>
                <th>Category</th>
                <th>Application</th>
                <th>Error codes</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {data.map((a) => (
                <Fragment key={a.id}>
                  <tr
                    className={`kb-item ${openId === a.id ? "selected" : ""}`}
                    onClick={() => toggle(a.id)}
                    onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), toggle(a.id))}
                    tabIndex={0}
                    aria-expanded={openId === a.id}
                  >
                    <td className="mono nowrap">{a.id}</td>
                    <td>{a.title}</td>
                    <td>{a.category}<div className="muted">{a.subcategory}</div></td>
                    <td>{a.app || <span className="muted">Any</span>}</td>
                    <td className="mono">{a.error_codes.join(", ") || <span className="muted">None</span>}</td>
                    <td><SourceBadge source={a.source} /></td>
                  </tr>
                  {openId === a.id && (
                    <tr className="detail-row">
                      <td colSpan={6}>
                        <div className="kb-body">
                          {a.symptoms && <p><strong>Symptoms.</strong> {a.symptoms}</p>}
                          {a.cause && <p><strong>Cause.</strong> {a.cause}</p>}
                          {a.prerequisites && <p><strong>Prerequisites.</strong> {a.prerequisites}</p>}
                          <ol className="steps">{a.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
                          {a.escalation && <p><strong>Escalation.</strong> {a.escalation}</p>}
                          <p className="muted">Keywords: {a.keywords.join(", ") || "none"}</p>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <EmptyState title="No articles" />
      )}
    </>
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
      <div className="tab-toolbar">
        <p className="muted">
          Runs the pipeline on the labeled test and holdout tickets (never the tuning split) against the original
          knowledge base. Nothing is saved.
        </p>
        <button className="btn btn-primary" onClick={run} disabled={running}>
          {running ? <Spinner label="Running…" /> : report ? "Run again" : "Run evaluation"}
        </button>
      </div>
      <ErrorMessage error={error} />

      {report && (
        <>
          <div className="stat-row">
            {METRICS.map(([key, label]) => (
              <div className="stat metric-card" key={key}>
                <div className="stat-value">{pct(report[key])}</div>
                <div className="stat-label">{label}</div>
              </div>
            ))}
            <div className="stat">
              <div className="stat-value">{report.threshold.toFixed(2)}</div>
              <div className="stat-label">Match threshold, {report.evaluated} tickets</div>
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
                      <td className="mono">{r.id}</td>
                      <td>{r.split}</td>
                      <td>{r.expected_category}<div className="muted">{r.expected_subcategory}</div></td>
                      <td className={catOk ? "" : "cell-bad"}>{r.predicted_category}<div className="muted">{r.predicted_subcategory}</div></td>
                      <td className="mono">{r.expected_article || <span className="muted">None</span>}</td>
                      <td className="mono">
                        {r.top3.map((id, i) => (
                          <span key={id} className={id === r.expected_article ? "strong" : ""}>{i > 0 && ", "}{id}</span>
                        ))}
                      </td>
                      <td className="num">{r.top_score.toFixed(2)}</td>
                      <td>{r.decision === "MATCH" ? "Match" : "No match"}</td>
                      <td className={r.correct ? "" : "cell-bad"}>{r.correct ? "Yes" : "No"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
      {!report && !running && !error && <EmptyState title="No evaluation run yet" />}
    </>
  );
}

// ---------------------------------------------------------------- Shell
const TABS = [
  { id: "alerts", label: "Spike alerts" },
  { id: "escalations", label: "Escalations" },
  { id: "kb", label: "Knowledge base" },
  { id: "evaluation", label: "Evaluation" },
];

export default function AdminView() {
  const [active, setActive] = useState("alerts");
  const [toast, showToast] = useToast();
  const [report, setReport] = useState(null); // kept here so it survives tab switches
  // Alerts poll on every tab so the open-alert count stays live.
  const alerts = usePolling(getAlerts, REFRESH_MS);
  const openCount = (alerts.data || []).filter((a) => a.status === "OPEN").length;

  return (
    <>
      <div className="page-head">
        <h1>Administration</h1>
      </div>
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
            {t.id === "alerts" && openCount > 0 && <span className="count" aria-label={`${openCount} open`}>{openCount}</span>}
          </button>
        ))}
      </nav>
      <section className="panel tab-panel">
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
    </>
  );
}
