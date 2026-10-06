// KB article origin badge (Admin → Knowledge Base tab). Backend values: seed / analyst / admin.
const SOURCES = {
  seed: { label: "Seed", title: "Original knowledge base" },
  analyst: { label: "Analyst", title: "Saved by an analyst from an approved reply" },
  admin: { label: "Admin", title: "Added by an admin" },
};

export default function SourceBadge({ source }) {
  const s = SOURCES[source] || { label: source || "unknown", title: source };
  return (
    <span className={`badge source-${SOURCES[source] ? source : "unknown"}`} title={s.title}>
      {s.label}
    </span>
  );
}
