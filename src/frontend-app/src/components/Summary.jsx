// The right panel: the validator's verdict on the model the API just built, and its downloads.
import { apiUrl } from "../api.js";

const CHECKS = [
  ["collisions", "Collisions"],
  ["floating", "Floating parts"],
  ["disconnected", "Disconnected"],
  ["weak", "Weak joints"],
];

export default function Summary({ result, onRender, onManual }) {
  const v = result.validation;
  return (
    <section className="panel summary">
      <h2>Validator</h2>
      <div className="score">{v.score ?? "–"}<span className="of">/100</span></div>
      <div className={`status ${v.valid ? "ok" : "bad"}`}>{v.valid ? "Valid: buildable" : "Invalid"}</div>

      <dl>
        {result.mode === "generate" && <><dt>Designed by</dt><dd>AI agent</dd></>}
        <dt>Pieces</dt><dd>{result.pieces.toLocaleString()}</dd>
        {result.scale && <><dt>Scale</dt><dd>{result.scale}</dd></>}
        {result.engine === "massing" && <><dt>Dropped cells</dt><dd className={result.dropped_cells ? "warn" : ""}>{result.dropped_cells}</dd></>}
        {CHECKS.map(([key, label]) => <FragmentRow key={key} label={label} value={v[key]} />)}
      </dl>

      {(v.errors.length > 0 || v.warnings.length > 0) && (
        <ul className="messages">
          {v.errors.map(m => <li key={m} className="bad">{m}</li>)}
          {v.warnings.map(m => <li key={m}>{m}</li>)}
        </ul>
      )}

      <h2>Download</h2>
      <div className="downloads">
        {onManual && <button type="button" className="button manual-button" onClick={onManual}>Instructions (PDF)</button>}
        <a className="button" href={apiUrl(result.files.ldr)} download>LDraw model (.ldr)</a>
        <a className="button" href={apiUrl(result.files.parts)} download>Parts list (.csv)</a>
        {result.program_source && (
          <a className="button" download={`${result.key ?? "program"}.js`}
             href={`data:text/javascript;charset=utf-8,${encodeURIComponent(result.program_source)}`}>
            The agent&apos;s program (.js)
          </a>
        )}
        {onRender && <button type="button" className="button" onClick={onRender}>Render of this view (.png)</button>}
      </div>
      <p className="muted small">
        {result.cached ? "Cached result" : `Compiled in ${result.compile_seconds.toFixed(1)} s`} · run {result.run_id}
      </p>
    </section>
  );
}

function FragmentRow({ label, value }) {
  return <><dt>{label}</dt><dd>{value ?? "–"}</dd></>;
}
