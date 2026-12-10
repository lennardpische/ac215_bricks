// The left panel: which engine, which building, and (massing only) the piece budget.
// Filled from GET /api/v1/models, so it only ever offers what this API deployment can build.

const ENGINE_LABELS = {
  studio: "Brick Studio (detailed)",
  massing: "Massing (Model 0)",
};

export default function Picker({ models, engine, building, target, onChange, onBuild, busy }) {
  // Studio first (the product), then massing (Model 0), then anything newer the API adds.
  const order = Object.keys(ENGINE_LABELS);
  const rank = key => (order.includes(key) ? order.indexOf(key) : order.length);
  const engines = Object.entries(models.engines).filter(([, info]) => info.available)
    .sort(([a], [b]) => rank(a) - rank(b));
  const programs = models.engines[engine]?.programs ?? [];
  const { target_min: min = 60, target_max: max = 20000 } = models.limits;

  return (
    <form id="catalogue" className="panel picker" aria-label="Build from the catalogue" onSubmit={e => { e.preventDefault(); onBuild(); }}>
      <h2>From the catalogue</h2>

      <label htmlFor="engine">Engine</label>
      <select id="engine" value={engine} onChange={e => onChange({ engine: e.target.value, building: "" })}>
        {engines.map(([key]) => <option key={key} value={key}>{ENGINE_LABELS[key] ?? key}</option>)}
      </select>

      <label htmlFor="building">Landmark</label>
      <select id="building" value={building} onChange={e => onChange({ building: e.target.value })} required>
        <option value="" disabled>Choose a building…</option>
        {programs.map(p => (
          <option key={p.key} value={p.key}>{p.city ? `${p.name} (${p.city})` : p.name}</option>
        ))}
      </select>
      {programs.length === 0 && <p className="muted small">This API has no {ENGINE_LABELS[engine] ?? engine} buildings.</p>}

      {/* Only massing takes a budget: studio programs are full landmark sets designed at a fixed scale. */}
      {engine === "massing" && (
        <>
          <label htmlFor="target">Piece budget</label>
          <input id="target" type="number" min={min} max={max} step="10" value={target}
                 onChange={e => onChange({ target: Number(e.target.value) })} />
        </>
      )}

      <button type="submit" className="primary" disabled={!building || busy}>
        {busy ? "Building…" : "Build"}
      </button>
    </form>
  );
}
