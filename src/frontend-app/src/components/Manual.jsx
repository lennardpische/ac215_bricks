// The building manual for the model on screen: a cover, numbered steps with the parts each needs, sub-build chapters,
// attach steps and the parts list, one page at a time. Each page's 3D view is live (drag to turn it): the model so
// far, with the step's new parts in full colour and the earlier ones dimmed. The pages come from viewer/manual.js
// (a port of Brick Studio's manual); the 3D stage is the same as the model view's (viewer/scene.js).
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { cropToContent } from "../viewer/crop.js";
import { colourOf } from "../viewer/parts.js";
import { BrickStage } from "../viewer/scene.js";
import { buildManualScene } from "../viewer/studio.js";
import { buildManual, calloutOf, colourName, coverStats, pageView, rebrickableCSV, sectionOfPage } from "../viewer/manual.js";

const fmt = n => Number(n).toLocaleString("en-US");
const toBox3 = f => new THREE.Box3(new THREE.Vector3(...f.min), new THREE.Vector3(...f.max));

export default function Manual({ model, title, fileKey = "model" }) {
  const manual = useMemo(() => buildManual(model), [model]);
  const { pages, sections } = manual;
  const [index, setIndex] = useState(0);
  const page = pages[Math.min(index, pages.length - 1)];
  const go = i => setIndex(Math.max(0, Math.min(pages.length - 1, i)));

  // The 3D stage: created once per model; each page sets which parts show and, when it changes, what is framed.
  const holder = useRef(null);
  const view3d = useRef(null);     // {stage, scene, framed: what the camera frames, shown: page index}
  useEffect(() => {
    const stage = new BrickStage(holder.current);
    const scene = buildManualScene(model);
    stage.show(scene.object, scene.box);
    stage.onFrame = scene.tick;
    view3d.current = { stage, scene, framed: "full", shown: -1 };
    return () => { view3d.current = null; stage.dispose(); };
  }, [model]);
  useEffect(() => {
    const v = view3d.current;
    const view = pageView(manual, page.index);
    if (!v || !view) return;
    // turning to the next page drops its new parts in; any other move (back, a jump) just shows the page
    v.scene.apply(view.state, { animate: page.index === v.shown + 1 });
    v.shown = page.index;
    const key = view.frame ? view.frame.min.concat(view.frame.max).join(",") : "full";
    if (key !== v.framed) {
      v.stage.frame(view.frame ? toBox3(view.frame) : v.scene.box);
      v.framed = key;
    }
  }, [manual, page]);

  // Keyboard: ← → (and Page Up / Down) turn pages, Home / End go to the cover / the last page.
  useEffect(() => {
    function onKey(e) {
      if (e.target.closest?.("input, select, textarea")) return;
      const to = { ArrowRight: index + 1, PageDown: index + 1, ArrowLeft: index - 1, PageUp: index - 1, Home: 0, End: pages.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      go(to);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  // Save as PDF: every page rendered from the same 3D view (cropped to the model), laid out one per printed sheet,
  // then the browser's print dialog, where "Save as PDF" makes the file. The view goes back to the page it was on.
  const [pdf, setPdf] = useState(null);       // [{page, image}] while printing, null otherwise
  async function savePdf() {
    const v = view3d.current;
    if (!v) return;
    const shots = pages.map(p => {
      const view = pageView(manual, p.index);
      if (!view) return { page: p, image: null };
      v.scene.apply(view.state);
      v.stage.frame(view.frame ? toBox3(view.frame) : v.scene.box);
      return { page: p, image: v.stage.snapshot() };
    });
    const back = pageView(manual, page.index);
    v.scene.apply(back.state);
    v.stage.frame(back.frame ? toBox3(back.frame) : v.scene.box);
    setPdf(await Promise.all(shots.map(async s => ({ ...s, image: s.image && await cropToContent(s.image) }))));
  }
  useEffect(() => {
    if (!pdf) return;
    const done = () => setPdf(null);
    window.addEventListener("afterprint", done, { once: true });
    const id = setTimeout(() => window.print(), 50);
    return () => { clearTimeout(id); window.removeEventListener("afterprint", done); };
  }, [pdf]);

  const csv = useMemo(() => rebrickableCSV(model), [model]);
  const bomPieces = manual.bom.reduce((n, r) => n + r.n, 0);

  return (
    <section className="manual" aria-label="Building manual">
      <div className="manual-toolbar">
        <button type="button" aria-label="Previous page" title="Previous page (←)" onClick={() => go(index - 1)} disabled={index === 0}>‹</button>
        <span className="manual-counter" aria-live="polite">Page <b>{page.index + 1}</b> of {pages.length}</span>
        <button type="button" aria-label="Next page" title="Next page (→)" onClick={() => go(index + 1)} disabled={index >= pages.length - 1}>›</button>
        <select aria-label="Go to section" value={sectionOfPage(sections, page.index)}
                onChange={e => go(sections[Number(e.target.value)].page)}>
          {sections.map((s, k) => <option key={s.page} value={k}>{s.label}</option>)}
        </select>
        <span className="manual-actions">
          <a className="button" download={`${fileKey}-rebrickable.csv`} title="Part,Color,Quantity: import it into a part supplier's cart (Rebrickable format)"
             href={`data:text/csv;charset=utf-8,${encodeURIComponent(csv.csv)}`}>Rebrickable CSV</a>
          <button type="button" onClick={() => window.print()}>Print parts list</button>
          <button type="button" className="primary" onClick={savePdf} disabled={page.kind === "bom"}
                  title={page.kind === "bom" ? "Turn to a page with the 3D view first" : "The whole manual, one page per sheet"}>Save as PDF</button>
        </span>
      </div>

      <div className={`manual-page kind-${page.kind}`} data-page={page.index + 1} data-kind={page.kind}>
        {page.kind !== "bom" && (
          <div className="manual-text">
            <PageText manual={manual} page={page} title={title} />
          </div>
        )}
        <div className="manual-view" ref={holder} hidden={page.kind === "bom"} />
        {page.kind === "bom" && <BomGrid items={page.items} first={page.first} />}
      </div>
      <div className="manual-foot">
        <span><b>{title}</b>{page.kind !== "cover" && <> · {page.label}</>}</span>
        <span className="muted">← → turn pages · drag to turn the model</span>
      </div>
      <div className="manual-progress"><div style={{ width: `${((page.index + 1) / pages.length) * 100}%` }} /></div>
      {csv.missing > 0 && (
        <p className="muted small">{fmt(csv.missing)} parts have no Rebrickable id and are not in the .csv (they are in the parts list).</p>
      )}

      {pdf && (
        <div className="manual-pdf">
          {pdf.map(({ page: p, image }) => (
            <article key={p.index} className={`pdf-page kind-${p.kind}`}>
              {p.kind === "bom" ? <BomGrid items={p.items} first={p.first} /> : (
                <>
                  <div className="pdf-text"><PageText manual={manual} page={p} title={title} /></div>
                  {image && <img src={image} alt="" />}
                </>
              )}
              <footer>{title}{p.kind !== "cover" && ` · ${p.label}`} · page {p.index + 1} of {pages.length}</footer>
            </article>
          ))}
        </div>
      )}

      <div className="manual-print">
        <h1>{title}: parts list</h1>
        <p>{fmt(bomPieces)} pieces in {manual.bom.length} lots</p>
        <table>
          <thead><tr><th>Qty</th><th>Part</th><th>ID</th><th>Colour</th></tr></thead>
          <tbody>
            {manual.bom.map(r => (
              <tr key={`${r.id}|${r.name}|${r.c}`}>
                <td>{r.n}</td><td>{r.name}</td><td>{r.id}</td>
                <td><span className="swatch" style={{ background: colourOf(r.c).hex }} /> {colourName(r.c)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function PageText({ manual, page, title }) {
  const { model } = manual;
  const group = g => model.groups?.[g] ?? {};
  if (page.kind === "cover") {
    const s = coverStats(model, manual.pages);
    return (
      <>
        <h3 className="manual-title">{title}</h3>
        {model.description && <p className="manual-desc">{model.description}</p>}
        <div className="manual-stats">
          <div><b>{fmt(s.pieces)}</b><small>pieces</small></div>
          <div><b>{fmt(s.steps)}</b><small>steps</small></div>
          <div><b>{s.subBuilds}</b><small>sub-builds</small></div>
        </div>
        <div className="manual-stats one">
          <div><b>{s.size[0]} × {s.size[1]} × {s.size[2]} <em>cm</em></b><small>Size (W × D × H)</small></div>
        </div>
        <small className="manual-label">{s.colours.length} colours</small>
        <div className="manual-swatches">
          {s.colours.map(c => <i key={c} className="swatch" title={colourName(c)} style={{ background: colourOf(c).hex }} />)}
        </div>
      </>
    );
  }
  if (page.kind === "chapter") {
    const n = manual.pages.slice(0, page.index + 1).filter(p => p.kind === "chapter").length;
    return (
      <>
        <small className="manual-label">Chapter {n}</small>
        <h3 className="manual-title">{group(page.group).name ?? page.label}</h3>
        <p className="muted">
          {fmt(page.pieces)} pieces{page.count > 1 && ` · build ×${page.count}`}{page.sub && " · built on its own, then attached"}
        </p>
        <p className="muted small">The highlighted parts are this chapter&apos;s.</p>
      </>
    );
  }
  const g = group(page.step.group);
  return (
    <>
      <div className="manual-num">{page.n}</div>
      {page.kind === "sub" && (
        <div className="manual-tag">Sub-build <span>{g.name}{page.count > 1 && ` · make ×${page.count}`}</span></div>
      )}
      {page.kind === "step" && page.step.label && <div className="muted">{page.step.label}</div>}
      {page.kind === "attach" ? (
        <p className="manual-attach">
          <b>{page.count > 1 ? `×${page.count}` : "+1"}</b>
          Attach the {String(g.name ?? "").toLowerCase()} {page.count > 1 ? "sub-builds" : "sub-build"} you made.
        </p>
      ) : (
        <Callout lots={calloutOf(manual, page)} />
      )}
    </>
  );
}

function Callout({ lots }) {
  return (
    <div className="manual-callout">
      <small className="manual-label">Parts for this step</small>
      <ul aria-label="Parts for this step">
        {lots.map(l => (
          <li key={`${l.type}|${l.colour}`}>
            <span className="swatch" style={{ background: colourOf(l.colour).hex }} />
            <b>{l.count}×</b>
            <span>{l.size || l.name}</span>
            <span className="muted small" title={l.name}>{l.size ? l.name : ""} · {colourName(l.colour)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function BomGrid({ items, first }) {
  return (
    <div className="manual-bom">
      <h3>{first ? "Parts list" : "Parts list, continued"}</h3>
      <ul aria-label="Parts list">
        {items.map(r => (
          <li key={`${r.id}|${r.name}|${r.c}`}>
            <span className="swatch big" style={{ background: colourOf(r.c).hex }} />
            <b>{r.n}×</b>
            <span>{r.name}</span>
            <small className="muted">{r.id} · {colourName(r.c)}</small>
          </li>
        ))}
      </ul>
    </div>
  );
}
