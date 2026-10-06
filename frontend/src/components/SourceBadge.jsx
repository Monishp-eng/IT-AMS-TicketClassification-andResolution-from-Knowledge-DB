// KB article origin (Admin → Knowledge base). Backend values: seed / analyst / admin.
const SOURCES = {
  seed: { label: "Seed", title: "Original knowledge base" },
  analyst: { label: "Analyst", title: "Saved by an analyst from an approved reply" },
  admin: { label: "Admin", title: "Added by an administrator" },
};

export default function SourceBadge({ source }) {
  const s = SOURCES[source] || { label: source || "Unknown", title: source };
  return (
    <span className={`tag ${source === "seed" ? "" : "tag-accent"}`} title={s.title}>
      {s.label}
    </span>
  );
}
