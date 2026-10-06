// UserView — plan Section 8: raise a ticket, follow its status, read the cited answer.
import { useState } from "react";
import { createTicket, listTickets, sendFeedback } from "../api/tickets";
import EvidenceHeatmap from "../components/EvidenceHeatmap.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { EmptyState, ErrorMessage, Spinner, Toast, useToast } from "../components/Feedback.jsx";
import { APPS, REFRESH_MS } from "../constants";
import { useAuth } from "../context/AuthContext.jsx";
import usePolling from "../hooks/usePolling";
import { formatTime, readStorage, replyIntro, writeStorage } from "../utils";

const NOT_SURE = "Not sure";

function TicketForm({ onCreated }) {
  const [description, setDescription] = useState("");
  const [app, setApp] = useState(NOT_SURE);
  const [errorText, setErrorText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const ticket = await createTicket({
        description: description.trim(),
        app: app === NOT_SURE ? null : app,
        error_text: errorText.trim() || null,
      });
      onCreated(ticket);
      setDescription("");
      setApp(NOT_SURE);
      setErrorText("");
    } catch (err) {
      setError(err);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="card form-card" onSubmit={handleSubmit}>
      <h2>Raise a ticket</h2>
      <label className="field">
        <span>What is the problem? *</span>
        <textarea
          rows={5}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="e.g. Since 9am I can't log into HR Portal, it says invalid session AUTH-401. The whole team is blocked."
          required
          disabled={submitting}
        />
      </label>
      <div className="field-row">
        <label className="field">
          <span>Application</span>
          <select value={app} onChange={(e) => setApp(e.target.value)} disabled={submitting}>
            {APPS.map((a) => (
              <option key={a}>{a}</option>
            ))}
            <option>{NOT_SURE}</option>
          </select>
        </label>
        <label className="field">
          <span>Error message (optional)</span>
          <input
            value={errorText}
            onChange={(e) => setErrorText(e.target.value)}
            placeholder="e.g. AUTH-401"
            disabled={submitting}
          />
        </label>
      </div>

      <ErrorMessage error={error} />

      <button className="btn btn-primary btn-block" disabled={submitting || !description.trim()}>
        {submitting ? <Spinner label="Analyzing your ticket…" size="sm" /> : "Submit ticket"}
      </button>
      {submitting && (
        <p className="muted small center-text">Classifying, searching the knowledge base and drafting an answer.</p>
      )}
    </form>
  );
}

function ResolvedAnswer({ ticket }) {
  if (ticket.status === "RESOLVED_ANALYST") {
    return (
      <div className="answer">
        <div className="answer-label">Reply from our support analyst</div>
        <p className="prewrap">{ticket.final_reply}</p>
      </div>
    );
  }
  return (
    <div className="answer">
      <p className="prewrap">{replyIntro(ticket.final_reply)}</p>
      <div className="answer-label">Resolution lineage — every step cites its knowledge-base source</div>
      <ol className="steps">
        {ticket.steps.map((s, i) => (
          <li key={i}>
            <span>{s.text}</span> <span className="chip chip-source">{s.source}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function TicketCard({ ticket, rating, onRate, highlight }) {
  const [showWhy, setShowWhy] = useState(false);
  const [rateError, setRateError] = useState(null);
  const resolved = ticket.status !== "UNDER_EVALUATION";

  async function rate(value) {
    setRateError(null);
    try {
      await sendFeedback(ticket.id, value);
      onRate(ticket.id, value);
    } catch (err) {
      setRateError(err);
    }
  }

  return (
    <article className={`ticket-card ${highlight ? "ticket-new" : ""} status-${ticket.status.toLowerCase()}`}>
      <header className="ticket-head">
        <strong className="ticket-id">{ticket.id}</strong>
        <span className="muted small">{formatTime(ticket.created_at)}</span>
        <StatusBadge status={ticket.status} />
      </header>
      <div className="ticket-route">
        {ticket.category} / {ticket.subcategory} <span className="arrow">→</span> <strong>{ticket.team}</strong>
      </div>
      <p className="ticket-desc">“{ticket.description}”</p>

      {ticket.contradiction && (
        <div className="notice notice-amber">
          <strong>Heads-up — the sources disagree:</strong> {ticket.contradiction}
        </div>
      )}

      {resolved ? (
        <ResolvedAnswer ticket={ticket} />
      ) : (
        <div className="notice notice-amber">
          <strong>Ticket raised – Under evaluation.</strong> Our support analyst will respond soon.
        </div>
      )}

      {ticket.missing_info.length > 0 && (
        <div className="notice notice-info">
          <strong>To help us faster, please add:</strong> {ticket.missing_info.join(" · ")}
        </div>
      )}

      <footer className="ticket-foot">
        {resolved && (
          <div className="rating" role="group" aria-label="Was this helpful?">
            <span className="muted small">Was this helpful?</span>
            <button
              type="button"
              className={`btn-rate ${rating === "up" ? "selected" : ""}`}
              aria-pressed={rating === "up"}
              onClick={() => rate("up")}
              title="Helpful"
              aria-label="Helpful"
            >
              👍
            </button>
            <button
              type="button"
              className={`btn-rate ${rating === "down" ? "selected down" : ""}`}
              aria-pressed={rating === "down"}
              onClick={() => rate("down")}
              title="Not helpful"
              aria-label="Not helpful"
            >
              👎
            </button>
          </div>
        )}
        <button type="button" className="link" onClick={() => setShowWhy((v) => !v)} aria-expanded={showWhy}>
          {showWhy ? "Hide" : "Why this answer?"} {showWhy ? "▴" : "▾"}
        </button>
      </footer>
      <ErrorMessage error={rateError} />
      {showWhy && <EvidenceHeatmap evidence={ticket.evidence} threshold={ticket.match_threshold} />}
    </article>
  );
}

export default function UserView() {
  const { user } = useAuth();
  const ratingsKey = `tra_ratings_${user.id}`;
  const [ratings, setRatings] = useState(() => readStorage(ratingsKey, {}));
  const [newId, setNewId] = useState(null);
  const [toast, showToast] = useToast();
  const { data: tickets, setData, error, loading, reload } = usePolling(listTickets, REFRESH_MS);

  function handleCreated(ticket) {
    setData((prev) => [ticket, ...(prev || []).filter((t) => t.id !== ticket.id)]);
    setNewId(ticket.id);
    showToast(
      ticket.status === "UNDER_EVALUATION"
        ? `${ticket.id} raised — an analyst will review it`
        : `${ticket.id} resolved from the knowledge base`
    );
  }

  function handleRate(id, value) {
    const next = { ...ratings, [id]: value };
    setRatings(next);
    writeStorage(ratingsKey, next);
  }

  return (
    <div className="user-layout">
      <TicketForm onCreated={handleCreated} />
      <section>
        <div className="section-head">
          <h2>My tickets</h2>
          {tickets && <span className="muted small">{tickets.length} total · refreshes every 5 s</span>}
        </div>
        {error && <ErrorMessage error={error} onRetry={reload} />}
        {loading && !tickets ? (
          <div className="card"><Spinner label="Loading your tickets…" /></div>
        ) : tickets?.length ? (
          <div className="ticket-list">
            {tickets.map((t) => (
              <TicketCard key={t.id} ticket={t} rating={ratings[t.id]} onRate={handleRate} highlight={t.id === newId} />
            ))}
          </div>
        ) : (
          <div className="card">
            <EmptyState icon="🎫" title="No tickets yet">
              Describe your problem on the left — we'll search the knowledge base instantly.
            </EmptyState>
          </div>
        )}
      </section>
      <Toast toast={toast} />
    </div>
  );
}
