// Small shared UI pieces: spinner, empty state, readable API errors, toast.
import { useCallback, useEffect, useRef, useState } from "react";

export function Spinner({ label }) {
  return (
    <span className="spinner-wrap" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      {label && <span>{label}</span>}
    </span>
  );
}

export function EmptyState({ title, children }) {
  return (
    <div className="empty-state">
      <div className="empty-title">{title}</div>
      {children && <div className="muted">{children}</div>}
    </div>
  );
}

/** Turns an axios error into a readable message; 502 = the language model service failed. */
export function ErrorMessage({ error, onRetry }) {
  if (!error) return null;
  const status = error.response?.status;
  const detail = error.response?.data?.detail;
  const detailText = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : "";

  let title = "Something went wrong";
  let text = detailText || error.message;
  let technical = null;
  if (!error.response) {
    title = "Cannot reach the server";
    text = "Check that the backend is running on port 8000, then try again.";
  } else if (status === 502) {
    title = "AI service unavailable";
    text = "The language model service could not be reached, so nothing was saved. Please try again in a minute.";
    technical = detailText;
  } else if (status === 403) {
    title = "Not allowed";
  } else if (status === 404) {
    title = "Not found";
  }

  return (
    <div className="error-box" role="alert">
      <div className="error-title">{title}</div>
      <div>{text}</div>
      {technical && (
        <details className="error-details">
          <summary>Technical details</summary>
          <code>{technical}</code>
        </details>
      )}
      {onRetry && (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

/** const [toast, showToast] = useToast(); … showToast("Saved"); … <Toast toast={toast} /> */
export function useToast(durationMs = 3500) {
  const [toast, setToast] = useState(null);
  const timer = useRef(null);
  const show = useCallback(
    (message) => {
      clearTimeout(timer.current);
      setToast({ message, key: Date.now() });
      timer.current = setTimeout(() => setToast(null), durationMs);
    },
    [durationMs]
  );
  useEffect(() => () => clearTimeout(timer.current), []);
  return [toast, show];
}

export function Toast({ toast }) {
  if (!toast) return null;
  return (
    <div key={toast.key} className="toast" role="status" aria-live="polite">
      {toast.message}
    </div>
  );
}
