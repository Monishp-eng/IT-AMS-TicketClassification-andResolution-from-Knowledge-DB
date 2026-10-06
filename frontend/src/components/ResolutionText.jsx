// Renders a reply as paragraphs plus numbered steps: consecutive "1. …" lines become one <ol>.
const STEP_RE = /^\s*\d+[.)]\s+/;

export default function ResolutionText({ text }) {
  const blocks = [];
  for (const raw of (text || "").split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    if (STEP_RE.test(line)) {
      const last = blocks[blocks.length - 1];
      const step = line.replace(STEP_RE, "");
      if (last?.type === "ol") last.items.push(step);
      else blocks.push({ type: "ol", items: [step] });
    } else {
      blocks.push({ type: "p", text: line });
    }
  }
  return (
    <div className="resolution-text">
      {blocks.map((b, i) =>
        b.type === "ol" ? (
          <ol key={i} className="steps">
            {b.items.map((item, j) => <li key={j}>{item}</li>)}
          </ol>
        ) : (
          <p key={i}>{b.text}</p>
        )
      )}
    </div>
  );
}
