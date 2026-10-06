// AnalystView — plan Section 8: review UNDER_EVALUATION tickets, edit the AI draft, approve & send.
import { useEffect, useState } from "react";
import { approveTicket, getQueue } from "../api/analyst";
import EvidenceHeatmap from "../components/EvidenceHeatmap.jsx";
import { EmptyState, ErrorMessage, Spinner, Toast, useToast } from "../components/Feedback.jsx";
import { CATEGORIES, REFRESH_MS, WARNING_PREFIX, subcategoriesFor, teamFor } from "../constants";
import usePolling from "../hooks/usePolling";
import { formatTime, pct } from "../utils";

const stripPrefix = (text) => {
  const t = (text || "").trim();
  return t.startsWith(WARNING_PREFIX) ? t.slice(WARNING_PREFIX.length).trim() : t;
};

function QueueList({ tickets, selectedId, onSelect }) {
  return (
    <ul className="queue">
      {tickets.map((t) => (
        <li key={t.id}>
          <button
            type="button"
            className={`queue-item ${t.id === selectedId ? "selected" : ""}`}
            onClick={() => onSelect(t.id)}
            aria-current={t.id === selectedId}
          >
            <div className="queue-row">
              <strong>{t.id}</strong>
              <span className="muted small">{formatTime(t.created_at)}</span>
            </div>
            <div className="queue-row">
              <span className="small">{t.category} / {t.subcategory}</span>
              <span className="score-pill" title="Top retrieval score">{t.top_score.toFixed(2)}</span>
            </div>
            <div className="queue-desc small muted">{t.description}</div>
          </button>
        </li>
      ))}
    </ul>
  );
}

function ReviewPanel({ ticket, onApproved }) {
  // Form state is initialised once per ticket so the 5 s refresh never overwrites edits.
  const [category, setCategory] = useState(ticket.category);
  const [subcategory, setSubcategory] = useState(ticket.subcategory);
  const [reply, setReply] = useState(stripPrefix(ticket.ai_draft));
  const [feedback, setFeedback] = useState("");
  const [saveAsKb, setSaveAsKb] = useState(false);
  const [kbTitle, setKbTitle] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  function changeCategory(value) {
    setCategory(value);
    setSubcategory(subcategoriesFor(value)[0]);
  }

  async function approve(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await approveTicket(ticket.id, {
        final_reply: reply.trim(),
        analyst_feedback: feedback.trim(),
        category,
        subcategory,
        save_as_kb: saveAsKb,
        kb_title: saveAsKb ? kbTitle.trim() || null : null,
      });
      onApproved(ticket.id, saveAsKb);
    } catch (err) {
      setError(err);
      setSubmitting(false);
    }
  }

  const changed = category !== ticket.category || subcategory !== ticket.subcategory;

  return (
    <form className="card review" onSubmit={approve}>
      <div className="review-head">
        <h2>{ticket.id}</h2>
        <span className="muted small">Raised {formatTime(ticket.created_at)}</span>
      </div>
      <p className="ticket-desc">“{ticket.description}”</p>
      <div className="small muted">
        App: <strong>{ticket.app || "not given"}</strong> · Error code: <strong>{ticket.error_code || "not given"}</strong>
      </div>

      <h3>Classification</h3>
      <div className="field-row">
        <label className="field">
          <span>Category</span>
          <select value={category} onChange={(e) => changeCategory(e.target.value)} disabled={submitting}>
            {CATEGORIES.map((c) => (
              <option key={c.category}>{c.category}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Subcategory</span>
          <select value={subcategory} onChange={(e) => setSubcategory(e.target.value)} disabled={submitting}>
            {subcategoriesFor(category).map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="classification-meta">
        <span>Team: <strong>{teamFor(category)}</strong>{changed && <span className="badge badge-amber">changed</span>}</span>
        <span>AI confidence: <strong>{pct(ticket.classification_confidence)}</strong></span>
      </div>
      {ticket.classification_reason && <p className="muted small">AI reason: {ticket.classification_reason}</p>}

      {ticket.missing_info.length > 0 && (
        <div className="notice notice-info">
          <strong>Missing information:</strong> {ticket.missing_info.join(" · ")}
        </div>
      )}

      <details className="evidence-details">
        <summary>Evidence — why no article matched (top score {ticket.top_score.toFixed(2)})</summary>
        <EvidenceHeatmap evidence={ticket.evidence} threshold={ticket.match_threshold} />
      </details>

      <h3>Reply to the user</h3>
      <div className="warning-banner" role="note">{WARNING_PREFIX}</div>
      <label className="field">
        <span className="sr-only">Reply</span>
        <textarea rows={9} value={reply} onChange={(e) => setReply(e.target.value)} required disabled={submitting} />
      </label>
      <label className="field">
        <span>Analyst feedback (internal — sent to admin)</span>
        <textarea
          rows={2}
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          placeholder="e.g. No KB article covers this; asked user for the exact error."
          disabled={submitting}
        />
      </label>

      <div className="kb-option">
        <label className="checkbox">
          <input type="checkbox" checked={saveAsKb} onChange={(e) => setSaveAsKb(e.target.checked)} disabled={submitting} />
          <span>Save as new KB article</span>
        </label>
        {saveAsKb && (
          <input
            value={kbTitle}
            onChange={(e) => setKbTitle(e.target.value)}
            placeholder="Article title (defaults to the first line of the reply)"
            disabled={submitting}
          />
        )}
      </div>

      <ErrorMessage error={error} />
      <button className="btn btn-primary btn-block" disabled={submitting || !reply.trim()}>
        {submitting ? <Spinner label="Sending…" size="sm" /> : "Approve & Send"}
      </button>
    </form>
  );
}

export default function AnalystView() {
  const { data: queue, setData, error, loading, reload } = usePolling(getQueue, REFRESH_MS);
  const [selectedId, setSelectedId] = useState(null);
  const [toast, showToast] = useToast();

  // Keep the selection across refreshes; fall back to the oldest ticket if it disappeared.
  useEffect(() => {
    if (!queue) return;
    if (!queue.some((t) => t.id === selectedId)) setSelectedId(queue[0]?.id ?? null);
  }, [queue, selectedId]);

  const selected = queue?.find((t) => t.id === selectedId);

  function handleApproved(id, savedKb) {
    setData((prev) => (prev || []).filter((t) => t.id !== id));
    showToast(`${id} approved and sent to the user${savedKb ? " · saved as a new KB article" : ""}`);
  }

  return (
    <div className="analyst-layout">
      <section className="card queue-card">
        <div className="section-head">
          <h2>Evaluation queue</h2>
          {queue && <span className="count-badge">{queue.length}</span>}
        </div>
        <p className="muted small">Oldest first · refreshes every 5 s</p>
        {error && <ErrorMessage error={error} onRetry={reload} />}
        {loading && !queue ? (
          <Spinner label="Loading queue…" />
        ) : queue?.length ? (
          <QueueList tickets={queue} selectedId={selectedId} onSelect={setSelectedId} />
        ) : (
          <EmptyState icon="🎉" title="Queue is empty">No tickets are waiting for review.</EmptyState>
        )}
      </section>

      {selected ? (
        <ReviewPanel key={selected.id} ticket={selected} onApproved={handleApproved} />
      ) : (
        <section className="card">
          <EmptyState icon="🗂️" title="Nothing selected">Pick a ticket from the queue to review it.</EmptyState>
        </section>
      )}
      <Toast toast={toast} />
    </div>
  );
}
