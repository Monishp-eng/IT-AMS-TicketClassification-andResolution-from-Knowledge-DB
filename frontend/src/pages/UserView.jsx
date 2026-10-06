// UserView: raise a ticket, follow its status, read the resolution, answer the analyst's question.
// The API sends this role a reduced view: no scores, evidence, KB ids or drafts.
import { useState } from "react";
import { createTicket, listTickets, replyToQuestion, sendFeedback } from "../api/tickets";
import ResolutionText from "../components/ResolutionText.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { EmptyState, ErrorMessage, Spinner, Toast, useToast } from "../components/Feedback.jsx";
import { APPS, REFRESH_MS } from "../constants";
import { useAuth } from "../context/AuthContext.jsx";
import usePolling from "../hooks/usePolling";
import { formatTime, readStorage, writeStorage } from "../utils";

const NOT_SURE = "Not sure";
const RESOLVED = ["RESOLVED_AUTO", "RESOLVED_ANALYST"];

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
    <form className="panel form-panel" onSubmit={handleSubmit}>
      <h2 className="panel-title">New ticket</h2>
      <label className="field">
        <span>Describe the problem</span>
        <textarea
          rows={5}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="What happened, in which application, since when, and who is affected."
          required
          disabled={submitting}
        />
      </label>
      <label className="field">
        <span>Application</span>
        <select value={app} onChange={(e) => setApp(e.target.value)} disabled={submitting}>
          {APPS.map((a) => <option key={a}>{a}</option>)}
          <option>{NOT_SURE}</option>
        </select>
      </label>
      <label className="field">
        <span>Error message <span className="muted">(optional)</span></span>
        <input value={errorText} onChange={(e) => setErrorText(e.target.value)} placeholder="e.g. AUTH-401" disabled={submitting} />
      </label>

      <ErrorMessage error={error} />

      <button className="btn btn-primary btn-block" disabled={submitting || !description.trim()}>
        {submitting ? <Spinner label="Submitting…" /> : "Submit ticket"}
      </button>
    </form>
  );
}

function ReplyForm({ ticket, onReplied }) {
  const [reply, setReply] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);

  async function submit(e) {
    e.preventDefault();
    setSending(true);
    setError(null);
    try {
      onReplied(await replyToQuestion(ticket.id, reply.trim()));
    } catch (err) {
      setError(err);
      setSending(false);
    }
  }

  return (
    <form className="reply-form" onSubmit={submit}>
      <label className="field">
        <span>Your answer</span>
        <textarea rows={3} value={reply} onChange={(e) => setReply(e.target.value)} required disabled={sending} />
      </label>
      <ErrorMessage error={error} />
      <button className="btn btn-primary" disabled={sending || !reply.trim()}>
        {sending ? <Spinner label="Sending…" /> : "Send answer"}
      </button>
    </form>
  );
}

function Thread({ ticket, onReplied }) {
  if (!ticket.analyst_question) return null;
  return (
    <section className="thread" aria-label="Question from the support team">
      <div className="thread-item">
        <div className="thread-meta">Question from the support team · {formatTime(ticket.asked_at)}</div>
        <p>{ticket.analyst_question}</p>
      </div>
      {ticket.user_reply ? (
        <div className="thread-item">
          <div className="thread-meta">Your answer · {formatTime(ticket.replied_at)}</div>
          <p className="prewrap">{ticket.user_reply}</p>
        </div>
      ) : (
        ticket.status === "AWAITING_USER" && <ReplyForm ticket={ticket} onReplied={onReplied} />
      )}
    </section>
  );
}

function Helpful({ ticket, rating, onRate }) {
  const [error, setError] = useState(null);

  async function rate(value) {
    setError(null);
    try {
      await sendFeedback(ticket.id, value);
      onRate(ticket.id, value);
    } catch (err) {
      setError(err);
    }
  }

  return (
    <div className="helpful">
      <span className="muted">Was this helpful?</span>
      <button type="button" className={`link-btn ${rating === "up" ? "selected" : ""}`} aria-pressed={rating === "up"} onClick={() => rate("up")}>
        Yes
      </button>
      <span className="muted" aria-hidden="true">·</span>
      <button type="button" className={`link-btn ${rating === "down" ? "selected" : ""}`} aria-pressed={rating === "down"} onClick={() => rate("down")}>
        No
      </button>
      {rating && <span className="muted">Thank you for the feedback.</span>}
      <ErrorMessage error={error} />
    </div>
  );
}

function TicketCard({ ticket, rating, onRate, onReplied, highlight }) {
  const resolved = RESOLVED.includes(ticket.status);
  return (
    <article className={`ticket ${highlight ? "ticket-new" : ""}`} data-ticket-id={ticket.id}>
      <header className="ticket-head">
        <span className="ticket-id">{ticket.id}</span>
        <span className="muted">{formatTime(ticket.created_at)}</span>
        <StatusBadge status={ticket.status} audience="user" />
      </header>

      <dl className="meta">
        <div>
          <dt>Category</dt>
          <dd>{ticket.category}{ticket.subcategory && ` · ${ticket.subcategory}`}</dd>
        </div>
        <div>
          <dt>Assigned team</dt>
          <dd>{ticket.team}</dd>
        </div>
      </dl>
      <p className="ticket-desc">{ticket.description}</p>

      {resolved && (
        <section className="resolution">
          <h3 className="section-label">Resolution</h3>
          <ResolutionText text={ticket.resolution} />
          {ticket.kb_article_title && <p className="source-line">Based on knowledge article: {ticket.kb_article_title}</p>}
        </section>
      )}

      {ticket.status === "UNDER_EVALUATION" && (
        <div className="notice">
          {ticket.user_reply
            ? "Thank you. A support analyst is reviewing your answer."
            : "Your ticket is being reviewed by a support analyst. The reply will appear here."}
        </div>
      )}

      <Thread ticket={ticket} onReplied={onReplied} />

      {ticket.missing_info.length > 0 && (
        <div className="notice">
          To help us resolve this faster, please add: {ticket.missing_info.join(", ").toLowerCase()}.
        </div>
      )}

      {resolved && <Helpful ticket={ticket} rating={rating} onRate={onRate} />}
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

  const upsert = (ticket) => setData((prev) => [ticket, ...(prev || []).filter((t) => t.id !== ticket.id)]);

  function handleCreated(ticket) {
    upsert(ticket);
    setNewId(ticket.id);
    showToast(RESOLVED.includes(ticket.status) ? `${ticket.id} resolved` : `${ticket.id} submitted for review`);
  }

  function handleReplied(ticket) {
    setData((prev) => (prev || []).map((t) => (t.id === ticket.id ? ticket : t)));
    showToast(`Answer sent on ${ticket.id}`);
  }

  function handleRate(id, value) {
    const next = { ...ratings, [id]: value };
    setRatings(next);
    writeStorage(ratingsKey, next);
  }

  const waiting = (tickets || []).filter((t) => t.status === "AWAITING_USER").length;

  return (
    <>
      <div className="page-head">
        <h1>My tickets</h1>
        {tickets && (
          <span className="muted">
            {tickets.length} {tickets.length === 1 ? "ticket" : "tickets"}
            {waiting > 0 && ` · ${waiting} waiting for your answer`}
          </span>
        )}
      </div>
      <div className="user-layout">
        <TicketForm onCreated={handleCreated} />
        <section>
          {error && <ErrorMessage error={error} onRetry={reload} />}
          {loading && !tickets ? (
            <div className="panel"><Spinner label="Loading…" /></div>
          ) : tickets?.length ? (
            <div className="ticket-list">
              {tickets.map((t) => (
                <TicketCard
                  key={t.id}
                  ticket={t}
                  rating={ratings[t.id]}
                  onRate={handleRate}
                  onReplied={handleReplied}
                  highlight={t.id === newId}
                />
              ))}
            </div>
          ) : (
            <div className="panel">
              <EmptyState title="No tickets yet">Use the form to raise your first ticket.</EmptyState>
            </div>
          )}
        </section>
      </div>
      <Toast toast={toast} />
    </>
  );
}
