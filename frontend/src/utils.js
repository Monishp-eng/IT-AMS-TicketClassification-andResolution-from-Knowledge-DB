// The backend stores UTC; SQLite returns it without a timezone suffix, so treat a bare
// ISO string as UTC before formatting it in the viewer's local time.
export function parseServerDate(value) {
  if (!value) return null;
  const hasZone = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value);
  return new Date(hasZone ? value : `${value}Z`);
}

export function formatTime(value) {
  const d = parseServerDate(value);
  if (!d || Number.isNaN(d.getTime())) return "";
  const sameDay = d.toDateString() === new Date().toDateString();
  const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return sameDay ? `Today ${time}` : `${d.toLocaleDateString([], { day: "numeric", month: "short" })} ${time}`;
}

/** Grounded final_reply is "reply\n\n1. step [KB-001 §Steps]\n2. …" — return just the reply part. */
export function replyIntro(finalReply) {
  if (!finalReply) return "";
  const lines = finalReply.split("\n");
  const firstStep = lines.findIndex((l) => /^\s*1[.)]\s/.test(l));
  return (firstStep === -1 ? lines : lines.slice(0, firstStep)).join("\n").trim();
}

export const pct = (v) => `${Math.round((v ?? 0) * 100)}%`;

export function readStorage(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

export function writeStorage(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage unavailable — keep in memory only */
  }
}
