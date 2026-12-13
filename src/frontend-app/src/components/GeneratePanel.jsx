// The "any building" panel: type a name, pick who designs it, and the API builds it (POST /api/v1/jobs). Shown
// under the catalogue picker. When this deployment has generate turned off, the panel says why instead of offering
// a button that can only fail.
import { useState } from "react";
import { shrinkPhoto } from "../photo.js";
import LimitNotice from "./LimitNotice.jsx";
import QuotaLine from "./QuotaLine.jsx";

// Claude writes programs for these engines; Qwen + RAG (our fine-tuned student) always uses brickspec.
export const GENERATE_ENGINES = {
  studio: "Brick Studio (detailed)",
  massing: "Massing (Model 0)",
};

// Who designs the building. The API counts each one's daily builds separately (GET /api/v1/limits).
export const GENERATOR_INFO = {
  claude: {
    label: "Claude",
    blurb: "Detailed Model Designs.",
  },
  "qwen-rag": {
    label: "Qwen + RAG",
    blurb: "Our own fine-tuned (LoRA) model, trained on our GPU.",
  },
};

export default function GeneratePanel({ enabled, reason, generators, generator, engines, name, engine, onChange,
                                        onGenerate, onCancel, generating, busy, quotas = {}, photo = null,
                                        shrink = shrinkPhoto }) {
  const [photoError, setPhotoError] = useState(null);
  const chosen = generators.find(g => g.key === generator);
  const quota = quotas[generator] ?? null;
  const usedUp = Boolean(quota?.exhausted);
  const ready = enabled && Boolean(chosen?.available) && !usedUp && name.trim().length > 0 && !busy;
  // Where to send the visitor when this generator's day is used up: another one that is running and has builds.
  const other = generators.find(g => g.key !== generator && g.available && !quotas[g.key]?.exhausted);
  const labelOf = key => GENERATOR_INFO[key]?.label ?? key;
  const locked = !enabled || busy;
  // Only Claude's designer (engine studio) looks at photos; Qwen reads text only.
  const photoOk = generator === "claude" && engines.includes("studio") && !usedUp;

  async function pickPhoto(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setPhotoError(null);
    try {
      onChange({ photo: { url: await shrink(file), name: file.name } });
    } catch (err) {
      setPhotoError(err.message);
    }
  }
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
      <input id="gen-name" type="text" maxLength={200} placeholder={generator === "qwen-rag" ? "e.g. Washington Monument" : "e.g. Lowell House"} autoComplete="off"
             value={name} disabled={locked} onChange={e => onChange({ name: e.target.value })} />

      <fieldset className="generators" disabled={locked}>
        <legend>Designed by</legend>
        {generators.map(g => {
          const info = GENERATOR_INFO[g.key] ?? { label: g.key, blurb: "" };
          return (
            <label key={g.key} className={`generator${g.available ? "" : " unavailable"}`}>
              <input type="radio" name="generator" value={g.key} checked={generator === g.key}
                     disabled={!g.available} onChange={() => onChange({ generator: g.key })} />
              <span>
                <strong>{info.label}</strong>
                <span className="muted small">{g.available ? info.blurb : g.reason}</span>
              </span>
            </label>
          );
        })}
      </fieldset>

      {generator === "qwen-rag" && chosen?.available && (
        <div className="limit-notice qwen-tip" role="note">
          <p><strong>Keep it simple for Qwen.</strong> It does best with one compact, standalone building: a tower, a
            monument, a church. Courtyard houses and campus complexes (Lowell House, say) come out as a flat block;
            use Claude for those.</p>
        </div>
      )}

      {generator === "claude" && engines.length > 1 && !usedUp && !photo && (
        <>
          <label htmlFor="gen-engine">Engine</label>
          <select id="gen-engine" value={engine} disabled={locked} onChange={e => onChange({ engine: e.target.value })}>
            {engines.map(key => <option key={key} value={key}>{GENERATE_ENGINES[key] ?? key}</option>)}
          </select>
        </>
      )}

      {photoOk && (
        <div className="photo">
          <label htmlFor="gen-photo">Your photo <span className="muted small">(optional)</span></label>
          {photo ? (
            <div className="photo-chosen">
              <img src={photo.url} alt="Your photo of the building" />
              <span className="muted small">Claude builds from your photo, in Brick Studio. It is deleted after the build.</span>
              <button type="button" className="link" disabled={locked} onClick={() => onChange({ photo: null })}>Remove</button>
            </div>
          ) : (
            <input id="gen-photo" type="file" accept="image/*" disabled={locked} onChange={pickPhoto} />
          )}
          {photoError && <p className="small error" role="alert">{photoError}</p>}
        </div>
      )}

      {enabled && chosen?.available && !generating && (usedUp
        ? <LimitNotice quota={quota} label={labelOf(generator)} other={other && { key: other.key, label: labelOf(other.key) }}
                       onSwitch={() => onChange({ generator: other.key })} />
        : <QuotaLine quota={quota} label={labelOf(generator)} />)}

      {/* Separate keys: React must not turn the clicked Cancel button into the submit button while the click is
          still being handled, or the click would also submit the form and start a new generation. */}
      {generating ? (
        <button key="cancel" type="button" className="primary secondary" onClick={onCancel}>Cancel</button>
      ) : (
        <button key="generate" type="submit" className="primary" disabled={!ready}>Generate</button>
      )}
    </form>
  );
}
