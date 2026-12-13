// "Your builds": this browser's last generated buildings (buildHistory.js). Clicking one opens it again from the
// API's stored files: no new generation, nothing counted against the daily limits.
const GENERATOR = { brickspec: "Qwen + RAG" };

function ago(ms, now) {
  const min = Math.max(0, Math.round((now - ms) / 60000));
  if (min < 1) return "just now";
  if (min < 60) return `${min} min ago`;
  const h = Math.round(min / 60);
  return h < 24 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}

export default function MyBuilds({ builds, onOpen, busy, now = Date.now() }) {
  if (!builds?.length) return null;
  return (
    <section className="panel my-builds" aria-label="Your builds">
      <h2>Your builds</h2>
      <ul>
        {builds.map(b => (
          <li key={b.run_id}>
            <button type="button" onClick={() => onOpen(b)} disabled={busy}>
              <span className="my-build-name">{(b.name ?? b.key).replace(/\s+1:\d+$/, "")}</span>
              <span className="muted small">
                {GENERATOR[b.engine] ?? "Claude"} · {b.score ?? "–"}/100 · {b.pieces?.toLocaleString()} pieces · {ago(b.savedAt, now)}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <p className="muted small">Kept in this browser; open one again without waiting.</p>
    </section>
  );
}
