// A real photo and the LEGO render, one over the other: drag (or use the arrow keys) to move the divider.
import { useState } from "react";

export default function CompareSlider({ photo, lego, title }) {
  const [at, setAt] = useState(50);
  return (
    <div className="compare" style={{ "--at": `${at}%` }}>
      <img src={photo} alt={`${title}: photo`} draggable="false" />
      <img className="compare-lego" src={lego} alt={`${title}: LEGO model`} draggable="false" />
      <span className="compare-line" aria-hidden="true" />
      <span className="compare-tag left" aria-hidden="true">LEGO</span>
      <span className="compare-tag right" aria-hidden="true">Photo</span>
      <input type="range" min="0" max="100" value={at} aria-label="Photo or LEGO: move the divider"
             onChange={e => setAt(Number(e.target.value))} />
    </div>
  );
}
