// The printable instruction manual: a cover with the finished model, one page per section of the build (the model
// after that section, its new bricks in full colour, and the parts it needs), then the whole parts inventory.
// It is only visible when printing (styles.css, @media print), so "Save as PDF" in the print dialog makes the PDF.
import { createPortal } from "react-dom";
import { Parts, colourOf } from "../viewer/parts.js";

export function PartsList({ parts, label }) {
  return (
    <ul className="manual-parts" aria-label={label}>
      {parts.map(p => (
        <li key={`${p.type}|${p.colour}`}>
          <span className="swatch" style={{ background: colourOf(p.colour).hex }} />
          <strong>{p.count}×</strong> {Parts.TYPES[p.type]?.name ?? p.type}
          <span className="manual-colour"> {Parts.COLORS[colourOf(p.colour).key]?.name}</span>
        </li>
      ))}
    </ul>
  );
}

// manual: {name, pieces, score, cover (image), pages: [{n, name, image, parts}], inventory}
export default function Manual({ manual }) {
  const total = manual.pages.length;
  return createPortal(
    <div className="manual" aria-label={`Building instructions: ${manual.name}`}>
      <section className="manual-page manual-cover">
        <p className="manual-eyebrow">BrickedUp · building instructions</p>
        <h1>{manual.name}</h1>
        <p className="manual-meta">
          {manual.pieces.toLocaleString()} pieces · {total} {total === 1 ? "section" : "sections"}
          {manual.score != null && ` · validator score ${manual.score}/100`}
        </p>
        <img src={manual.cover} alt={`${manual.name}, finished`} />
      </section>

      {manual.pages.map(page => (
        <section className="manual-page" key={page.n}>
          <header className="manual-head">
            <span className="manual-num">{page.n}</span>
            <div>
              <h2>{page.name}</h2>
              <p>Section {page.n} of {total}: add the bricks shown in full colour</p>
            </div>
          </header>
          <img src={page.image} alt={`${manual.name} after section ${page.n}, ${page.name}`} />
          <PartsList parts={page.parts} label={`Parts for section ${page.n}`} />
        </section>
      ))}

      <section className="manual-page">
        <header className="manual-head"><div><h2>Parts inventory</h2><p>Everything you need for {manual.name}</p></div></header>
        <PartsList parts={manual.inventory} label="Parts inventory" />
      </section>
    </div>,
    document.body,
  );
}
