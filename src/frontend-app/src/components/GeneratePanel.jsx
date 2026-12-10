// The "any building" panel: type a name and the API's agent designs it (POST /api/v1/jobs). Shown under the
// catalogue picker. When this deployment has generate turned off, the panel says why instead of offering a
// button that can only fail.

export const GENERATE_ENGINES = {
  studio: "Brick Studio (detailed)",
  massing: "Massing (Model 0)",
  brickspec: "Fine-tuned student (BrickSpec)",
};

export default function GeneratePanel({ enabled, reason, engines, name, engine, onChange, onGenerate, onCancel,
                                        generating, busy }) {
  const ready = enabled && name.trim().length > 0 && !busy;
  return (
    <form id="generate" className="panel picker generate" aria-label="Generate a building"
          onSubmit={e => { e.preventDefault(); if (ready) onGenerate(); }}>
      <h2>Any building</h2>
      {!enabled && (
        <div className="muted small" role="note">
          <p>Generating is off on this API. The catalogue above still works.</p>
          {reason && <details><summary>Why?</summary>{reason}</details>}
        </div>
      )}

      <label htmlFor="gen-name">Building name</label>
      <input id="gen-name" type="text" maxLength={200} placeholder="e.g. Lowell House" autoComplete="off"
             value={name} disabled={!enabled || busy} onChange={e => onChange({ name: e.target.value })} />

      <label htmlFor="gen-engine">Engine</label>
      <select id="gen-engine" value={engine} disabled={!enabled || busy} onChange={e => onChange({ engine: e.target.value })}>
        {engines.map(key => <option key={key} value={key}>{GENERATE_ENGINES[key] ?? key}</option>)}
      </select>

      {/* Separate keys: React must not turn the clicked Cancel button into the submit button while the click is
          still being handled, or the click would also submit the form and start a new generation. */}
      {generating ? (
        <button key="cancel" type="button" className="primary secondary" onClick={onCancel}>Cancel</button>
      ) : (
        <button key="generate" type="submit" className="primary" disabled={!ready}>Generate</button>
      )}
      {enabled && <p className="muted small hint">An AI agent designs it, then the compiler builds it. Takes about a minute.</p>}
    </form>
  );
}
