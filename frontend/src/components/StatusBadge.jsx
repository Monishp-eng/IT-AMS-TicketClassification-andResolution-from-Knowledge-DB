// Status pill. `audience` = "user" (ticket owner wording) or "staff" (analyst / admin).
const LABELS = {
  user: {
    RESOLVED_AUTO: "Resolved",
    RESOLVED_ANALYST: "Resolved",
    UNDER_EVALUATION: "Under evaluation",
    AWAITING_USER: "Awaiting your reply",
  },
  staff: {
    RESOLVED_AUTO: "Resolved (auto)",
    RESOLVED_ANALYST: "Resolved (analyst)",
    UNDER_EVALUATION: "Under evaluation",
    AWAITING_USER: "Awaiting user",
  },
};

const TONES = {
  RESOLVED_AUTO: "ok",
  RESOLVED_ANALYST: "ok",
  UNDER_EVALUATION: "warn",
  AWAITING_USER: "info",
};

export default function StatusBadge({ status, audience = "staff" }) {
  const label = LABELS[audience]?.[status] ?? status;
  return <span className={`pill pill-${TONES[status] ?? "neutral"}`}>{label}</span>;
}
