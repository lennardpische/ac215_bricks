// A small badge in the top bar: is the API reachable, and which revision answered (Cloud Run sets K_REVISION).
export default function ApiStatus({ health, error }) {
  if (error) return <span className="badge bad" title={error}>API unreachable</span>;
  if (!health) return <span className="badge">Connecting…</span>;
  const ok = health.status === "ok";
  return (
    <span className={`badge ${ok ? "ok" : "warn"}`} title={`node ${health.node ?? "missing"}`}>
      API {ok ? "online" : health.status}{health.revision ? ` · ${health.revision}` : ""}
    </span>
  );
}
