const STATUS = {
  RESOLVED_AUTO: { label: "Resolved", className: "badge-green", title: "Resolved from the Knowledge Base" },
  RESOLVED_ANALYST: { label: "Resolved", className: "badge-green", title: "Resolved by a support analyst" },
  UNDER_EVALUATION: { label: "Under evaluation", className: "badge-amber", title: "Waiting for a support analyst" },
};

export default function StatusBadge({ status }) {
  const s = STATUS[status] || { label: status, className: "badge-gray", title: status };
  return (
    <span className={`badge ${s.className}`} title={s.title}>
      {s.label}
    </span>
  );
}
