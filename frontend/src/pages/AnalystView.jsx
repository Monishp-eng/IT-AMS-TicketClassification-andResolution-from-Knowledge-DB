// AnalystView: review queue (user replies first) + ticket detail with two options:
//   Resolve: edit the draft (optionally regenerate it for the chosen category), approve & send.
//   Ask the user: one clarifying question → AWAITING_USER until the user answers.
import { useEffect, useState } from "react";
import { approveTicket, askUser, getQueue, regenerateDraft } from "../api/analyst";
import EvidenceHeatmap from "../components/EvidenceHeatmap.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { EmptyState, ErrorMessage, Spinner, Toast, useToast } from "../components/Feedback.jsx";
import { CATEGORIES, REFRESH_MS, WARNING_PREFIX, subcategoriesFor, teamFor } from "../constants";
import usePolling from "../hooks/usePolling";
import { formatTime, pct } from "../utils";

const stripPrefix = (text) => {
  const t = (text || "").trim();
  return t.startsWith(WARNING_PREFIX) ? t.slice(WARNING_PREFIX.length).trim() : t;
};

const userReplied = (t) => t.status === "UNDER_EVALUATION" && Boolean(t.user_reply);

function QueueTable({ tickets, selectedId, onSelect }) {
  return (
    <div className="table-wrap">
      <table className="table table-select">
        <thead>
          <tr>
            <th>Ticket</th>
            <th>Category</th>
            <th className="num">Score</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {tickets.map((t) => (
            <tr
              key={t.id}
              className={`queue-item ${t.id === selectedId ? "selected" : ""}`}
              onClick={() => onSelect(t.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect(t.id))}
              tabIndex={0}
              aria-selected={t.id === selectedId}
            >
              <td>
                <span className="mono">{t.id}</span>
                <div className="muted clamp">{t.description}</div>
              </td>
              <td>
                {t.category}
                <div className="muted">{t.subcategory}</div>
              </td>
              <td className="num">{t.top_score.toFixed(2)}</td>
              <td>
                {userReplied(t) ? <span className="pill pill-info">User replied</span> : <StatusBadge status={t.status} />}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Thread({ ticket }) {
  if (!ticket.analyst_question) return null;
  return (
    <section className="thread">
      <div className="thread-item">
        <div className="thread-meta">Question from {ticket.asked_by_name || "analyst"} · {formatTime(ticket.asked_at)}</div>
        <p>{ticket.analyst_question}</p>
      </div>
      <div className="thread-item">
        {ticket.user_reply ? (
          <>
            <div className="thread-meta">Answer from {ticket.created_by_name || "user"} · {formatTime(ticket.replied_at)}</div>
            <p className="prewrap">{ticket.user_reply}</p>
          </>
        ) : (
          <div className="thread-meta">Waiting for the user's answer.</div>
        )}
      </div>
    </section>
  );
}

function DraftSource({ ticket }) {
  if (!ticket.draft_is_grounded) {
    return <div className="notice notice-strong" role="note">{WARNING_PREFIX}</div>;
  }
  const sources = [...new Set(ticket.steps.map((s) => s.source))];
  return (
    <div className="notice" role="note">
      Draft grounded in the knowledge base. Sources: {sources.map((s) => <span className="tag mono" key={s}>{s}</span>)}
    </div>
  );
}

function ResolvePanel({ ticket, category, subcategory, onTicket, onApproved, busy, setBusy }) {
  const [reply, setReply] = useState(stripPrefix(ticket.ai_draft));
  const [note, setNote] = useState("");
  const [saveAsKb, setSaveAsKb] = useState(false);
  const [kbTitle, setKbTitle] = useState("");
  const [working, setWorking] = useState(null); // "regenerate" | "approve"
  const [error, setError] = useState(null);

  async function regenerate() {
    setWorking("regenerate");
    setBusy(true);
    setError(null);
    try {
      const updated = await regenerateDraft(ticket.id, { category, subcategory });
      setReply(stripPrefix(updated.ai_draft));
      onTicket(updated, "Draft regenerated");
    } catch (err) {
      setError(err);
    } finally {
      setWorking(null);
      setBusy(false);
    }
  }

  async function approve(e) {
    e.preventDefault();
    setWorking("approve");
    setBusy(true);
    setError(null);
    try {
      await approveTicket(ticket.id, {
        final_reply: reply.trim(),
        analyst_feedback: note.trim(),
        category,
        subcategory,
        save_as_kb: saveAsKb,
        kb_title: saveAsKb ? kbTitle.trim() || null : null,
      });
      onApproved(ticket.id, saveAsKb);
    } catch (err) {
      setError(err);
      setWorking(null);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={approve} className="action-body">
      <div className="draft-head">
        <h3 className="section-label">Draft reply</h3>
        <button type="button" className="btn btn-secondary btn-sm" onClick={regenerate} disabled={busy}>
          {working === "regenerate" ? <Spinner label="Regenerating…" /> : "Regenerate draft"}
        </button>
      </div>
      <DraftSource ticket={ticket} />
      {ticket.contradiction && (
        <div className="notice notice-strong" role="note">Sources disagree: {ticket.contradiction}</div>
      )}
      <label className="field">
        <span className="sr-only">Reply to the user</span>
        <textarea rows={9} value={reply} onChange={(e) => setReply(e.target.value)} required disabled={busy} />
      </label>
      <label className="field">
        <span>Internal note for admin</span>
        <textarea
          rows={2}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="e.g. No article covers this; reply saved as a new article."
          disabled={busy}
        />
      </label>
      <div className="kb-option">
        <label className="checkbox">
          <input type="checkbox" checked={saveAsKb} onChange={(e) => setSaveAsKb(e.target.checked)} disabled={busy} />
          <span>Save as new knowledge article</span>
        </label>
        {saveAsKb && (
          <input
            value={kbTitle}
            onChange={(e) => setKbTitle(e.target.value)}
            placeholder="Article title (defaults to the first line of the reply)"
            aria-label="Article title"
            disabled={busy}
          />
        )}
      </div>
      <ErrorMessage error={error} />
      <div className="actions-row">
        <button className="btn btn-primary" disabled={busy || !reply.trim()}>
          {working === "approve" ? <Spinner label="Sending…" /> : "Approve & send"}
        </button>
      </div>
    </form>
  );
}

function AskPanel({ ticket, onTicket, busy, setBusy }) {
  const [question, setQuestion] = useState("");
  const [error, setError] = useState(null);

  async function ask(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onTicket(await askUser(ticket.id, question.trim()), `Question sent on ${ticket.id}`);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={ask} className="action-body">
      <label className="field">
        <span>Question to the user</span>
        <textarea
          rows={3}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. Which application shows the message, and what is the exact error text?"
          required
          disabled={busy}
        />
      </label>
      <p className="muted">
        One question per ticket. The ticket waits for the user's answer, then returns to the top of this queue with a refreshed draft.
      </p>
      <ErrorMessage error={error} />
      <div className="actions-row">
        <button className="btn btn-primary" disabled={busy || !question.trim()}>
          {busy ? <Spinner label="Sending…" /> : "Send question"}
        </button>
      </div>
    </form>
  );
}

function ReviewPanel({ ticket, onTicket, onApproved }) {
  // Form state is initialised once per ticket so the 5 s refresh never overwrites edits.
  const [category, setCategory] = useState(ticket.category);
  const [subcategory, setSubcategory] = useState(ticket.subcategory);
  const [mode, setMode] = useState("resolve");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setCategory(ticket.category);
    setSubcategory(ticket.subcategory);
  }, [ticket.category, ticket.subcategory]);

  function changeCategory(value) {
    setCategory(value);
    setSubcategory(subcategoriesFor(value)[0]);
  }

  const changed = category !== ticket.category || subcategory !== ticket.subcategory;
  const waiting = ticket.status === "AWAITING_USER";
  const canAsk = !ticket.analyst_question;

  return (
    <section className="panel review" data-ticket-id={ticket.id}>
      <header className="review-head">
        <h2>{ticket.id}</h2>
        <StatusBadge status={ticket.status} />
        <span className="muted review-raised">
          Raised by {ticket.created_by_name || "user"} · {formatTime(ticket.created_at)}
        </span>
      </header>
      <p className="ticket-desc">{ticket.description}</p>
      <dl className="meta">
        <div><dt>Application</dt><dd>{ticket.app || "Not given"}</dd></div>
        <div><dt>Error code</dt><dd>{ticket.error_code || "Not given"}</dd></div>
        <div><dt>Top score</dt><dd>{ticket.top_score.toFixed(2)} <span className="muted">(threshold {ticket.match_threshold.toFixed(2)})</span></dd></div>
      </dl>

      <Thread ticket={ticket} />

      <h3 className="section-label">Classification</h3>
      <div className="field-row">
        <label className="field">
          <span>Category</span>
          <select value={category} onChange={(e) => changeCategory(e.target.value)} disabled={busy || waiting}>
            {CATEGORIES.map((c) => <option key={c.category}>{c.category}</option>)}
          </select>
        </label>
        <label className="field">
          <span>Subcategory</span>
          <select value={subcategory} onChange={(e) => setSubcategory(e.target.value)} disabled={busy || waiting}>
            {subcategoriesFor(category).map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
      </div>
      <dl className="meta">
        <div><dt>Team</dt><dd>{teamFor(category)}{changed && <span className="tag">changed</span>}</dd></div>
        <div><dt>Confidence</dt><dd>{pct(ticket.classification_confidence)}</dd></div>
      </dl>
      {ticket.classification_reason && <p className="muted">Reason: {ticket.classification_reason}</p>}

      {ticket.missing_info.length > 0 && (
        <div className="notice">Missing information: {ticket.missing_info.join(", ")}</div>
      )}

      <details className="evidence">
        <summary>Retrieval evidence</summary>
        <EvidenceHeatmap evidence={ticket.evidence} threshold={ticket.match_threshold} />
      </details>

      {waiting ? (
        <div className="notice">Waiting for the user's answer. This ticket returns to the top of the queue when they reply.</div>
      ) : (
        <div className="actions">
          <div className="segmented" role="tablist" aria-label="Action">
            <button type="button" role="tab" aria-selected={mode === "resolve"} className={mode === "resolve" ? "active" : ""} onClick={() => setMode("resolve")} disabled={busy}>
              Resolve
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "ask"}
              className={mode === "ask" ? "active" : ""}
              onClick={() => setMode("ask")}
              disabled={busy || !canAsk}
              title={canAsk ? "" : "A question was already asked on this ticket"}
            >
              Ask the user
            </button>
          </div>
          {mode === "resolve" || !canAsk ? (
            <ResolvePanel
              ticket={ticket}
              category={category}
              subcategory={subcategory}
              onTicket={onTicket}
              onApproved={onApproved}
              busy={busy}
              setBusy={setBusy}
            />
          ) : (
            <AskPanel ticket={ticket} onTicket={onTicket} busy={busy} setBusy={setBusy} />
          )}
        </div>
      )}
    </section>
  );
}

export default function AnalystView() {
  const { data: queue, setData, error, loading, reload } = usePolling(getQueue, REFRESH_MS);
  const [selectedId, setSelectedId] = useState(null);
  const [toast, showToast] = useToast();

  // Keep the selection across refreshes; fall back to the first ticket if it disappeared.
  useEffect(() => {
    if (!queue) return;
    if (!queue.some((t) => t.id === selectedId)) setSelectedId(queue[0]?.id ?? null);
  }, [queue, selectedId]);

  const selected = queue?.find((t) => t.id === selectedId);

  function handleTicket(updated, message) {
    setData((prev) => (prev || []).map((t) => (t.id === updated.id ? updated : t)));
    if (message) showToast(message);
  }

  function handleApproved(id, savedKb) {
    setData((prev) => (prev || []).filter((t) => t.id !== id));
    showToast(`${id} approved and sent${savedKb ? "; saved as a knowledge article" : ""}`);
  }

  const replied = (queue || []).filter(userReplied).length;

  return (
    <>
      <div className="page-head">
        <h1>Review queue</h1>
        {queue && (
          <span className="muted">
            {queue.length} open{replied > 0 && ` · ${replied} with a user reply`}
          </span>
        )}
      </div>
      <div className="analyst-layout">
        <section className="panel queue-panel">
          {error && <ErrorMessage error={error} onRetry={reload} />}
          {loading && !queue ? (
            <Spinner label="Loading…" />
          ) : queue?.length ? (
            <QueueTable tickets={queue} selectedId={selectedId} onSelect={setSelectedId} />
          ) : (
            <EmptyState title="Queue is empty">No tickets are waiting for review.</EmptyState>
          )}
        </section>

        {selected ? (
          <ReviewPanel
            key={`${selected.id}|${selected.status}|${selected.replied_at || ""}`}
            ticket={selected}
            onTicket={handleTicket}
            onApproved={handleApproved}
          />
        ) : (
          <section className="panel">
            <EmptyState title="No ticket selected">Select a ticket in the queue to review it.</EmptyState>
          </section>
        )}
      </div>
      <Toast toast={toast} />
    </>
  );
}
