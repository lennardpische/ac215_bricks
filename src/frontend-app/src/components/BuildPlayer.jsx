// The step-by-step build player under the 3D view: back / next, jump a section, play at a chosen speed, a scrubber,
// and the parts the current step places. Position k = steps done (0 = nothing placed, total = finished model).
import { useEffect, useMemo, useState } from "react";
import { Parts, colourOf } from "../viewer/parts.js";
import { nextBoundary, partsOfStep, prevBoundary, sectionAt, sections } from "../viewer/steps.js";

const SPEEDS = [1, 4, 16, 64];      // steps per second

export default function BuildPlayer({ model, step, onStep }) {
  const total = model.steps.length;
  const secs = useMemo(() => sections(model), [model]);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(4);

  const go = k => onStep(Math.max(0, Math.min(total, k)));

  // Play: one step every 1/speed seconds; stops at the end. Starting from the finished model restarts the build.
  useEffect(() => {
    if (!playing) return;
    if (step >= total) { setPlaying(false); return; }
    const id = setTimeout(() => onStep(step + 1), 1000 / speed);
    return () => clearTimeout(id);
  }, [playing, step, speed, total, onStep]);

  function togglePlay() {
    if (!playing && step >= total) onStep(0);
    setPlaying(p => !p);
  }

  // Keyboard: arrows step, shift+arrows jump a section, space plays/pauses (not while typing in a form field).
  useEffect(() => {
    function onKey(e) {
      if (e.target.closest("input, select, textarea")) return;
      if (e.key === "ArrowRight") { e.preventDefault(); setPlaying(false); go(e.shiftKey ? nextBoundary(secs, step, total) : step + 1); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); setPlaying(false); go(e.shiftKey ? prevBoundary(secs, step) : step - 1); }
      else if (e.key === " ") { e.preventDefault(); togglePlay(); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const section = sectionAt(secs, step);
  const placed = partsOfStep(model, step);
  const pause = fn => () => { setPlaying(false); fn(); };

  return (
    <div className="player">
      <div className="player-controls">
        <button title="Start (empty)" aria-label="Start" onClick={pause(() => go(0))}>⏮</button>
        <button title="Previous section (shift+←)" aria-label="Previous section" onClick={pause(() => go(prevBoundary(secs, step)))}>«</button>
        <button title="Previous step (←)" aria-label="Previous step" onClick={pause(() => go(step - 1))}>‹</button>
        <button className="play" title="Play / pause (space)" onClick={togglePlay}>{playing ? "Pause" : step >= total ? "Replay" : "Play"}</button>
        <button title="Next step (→)" aria-label="Next step" onClick={pause(() => go(step + 1))}>›</button>
        <button title="Next section (shift+→)" aria-label="Next section" onClick={pause(() => go(nextBoundary(secs, step, total)))}>»</button>
        <button title="Finished model" aria-label="Finished model" onClick={pause(() => go(total))}>⏭</button>
        <label className="speed">
          <select value={speed} onChange={e => setSpeed(Number(e.target.value))} aria-label="Speed">
            {SPEEDS.map(s => <option key={s} value={s}>{s} step{s > 1 ? "s" : ""}/s</option>)}
          </select>
        </label>
      </div>

      <input className="scrubber" type="range" min="0" max={total} value={step} aria-label="Build step"
             onChange={e => { setPlaying(false); go(Number(e.target.value)); }} />

      <div className="player-status">
        <strong>{step === 0 ? "Before step 1" : step >= total ? "Finished model" : `Step ${step} of ${total}`}</strong>
        {section && step < total && <span className="muted"> · {section.name}</span>}
        <span className="muted"> · {secs.length} sections, {total.toLocaleString()} steps</span>
      </div>

      {step > 0 && step < total && (
        <ul className="step-parts" aria-label="Parts in this step">
          {placed.map(p => (
            <li key={`${p.type}|${p.colour}`}>
              <span className="swatch" style={{ background: colourOf(p.colour).hex }} />
              <span>{p.count}×</span> {Parts.TYPES[p.type]?.name ?? p.type}
              <span className="muted"> {Parts.COLORS[colourOf(p.colour).key]?.name}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
