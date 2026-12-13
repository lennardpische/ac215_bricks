// The gallery at /gallery: every landmark in the catalogue as a card. Opening one shows the model turning in 3D
// (a catalogue build: cached on the API, no AI, nothing to pay) next to a real photo you can wipe across.
// The card pictures, photos and numbers are made ahead of time (scripts/gallery/), so the page itself is static.
import { useEffect, useState } from "react";
import { getFile, predict } from "../api.js";
import { API_BASE_URL } from "../config.js";
import GALLERY from "../gallery.json";
import { buildStudio } from "../viewer/studio.js";
import BrickTrail from "./BrickTrail.jsx";
import CompareSlider from "./CompareSlider.jsx";
import Loading from "./Loading.jsx";
import Viewer from "./Viewer.jsx";

const img = (key, kind) => `/gallery/${key}-${kind}.webp`;
export const buildLink = key => `/build?engine=studio&building=${encodeURIComponent(key)}`;

export default function Gallery({ entries = GALLERY }) {
  const [open, setOpen] = useState(() => entries.find(e => e.key === new URLSearchParams(window.location.search).get("b")) ?? null);

  // ?b=<key> keeps the open card in the address, so it can be shared.
  useEffect(() => {
    const url = new URL(window.location.href);
    if (open) url.searchParams.set("b", open.key);
    else url.searchParams.delete("b");
    window.history.replaceState(null, "", url);
  }, [open]);

  return (
    <div className="app gallery-page">
      <BrickTrail />
      <header className="topbar">
        <h1><a href="/">BrickedUp</a></h1>
        <span className="tagline">Name a building, get a buildable brick model</span>
        <nav className="topnav" aria-label="Sections">
          <a href="/gallery" aria-current="page">Gallery</a>
          <a href="/build">Build</a>
          <a href="/build#generate">Generate</a>
          <span className="topnav-sep" aria-hidden="true" />
          <a href={`${API_BASE_URL}/docs`}>API docs</a>
        </nav>
      </header>
      <main className="gallery">
        <div className="gallery-intro">
          <h2>Gallery</h2>
          <p className="muted">{entries.length} landmarks, each one a real model you can build brick by brick. Open one to
            spin it in 3D and compare it with the real building.</p>
        </div>
        <ul className="gallery-grid">
          {entries.map((e, i) => (
            <li key={e.key} style={{ "--i": i }}>
              <button type="button" className="gallery-card" onClick={() => setOpen(e)}>
                <img src={img(e.key, "card")} alt="" loading="lazy" width="560" height="560" />
                <span className="gallery-card-text">
                  <strong>{e.title}</strong>
                  <span className="muted small">{e.city} · {e.pieces.toLocaleString("en-US")} pieces</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </main>
      {open && <Detail entry={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

function Detail({ entry, onClose }) {
  useEffect(() => {
    const onKey = e => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="gallery-overlay" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
      <section className="panel gallery-detail" role="dialog" aria-modal="true" aria-labelledby="gallery-detail-title">
        <header>
          <div>
            <h2 id="gallery-detail-title">{entry.title}</h2>
            <p className="muted small">{entry.city} · {entry.pieces.toLocaleString("en-US")} pieces · validator score {entry.score}/100</p>
          </div>
          <button type="button" className="gallery-close" onClick={onClose} aria-label="Close">×</button>
        </header>
        <div className="gallery-detail-body">
          <LiveModel entry={entry} />
          {entry.photo ? (
            <figure>
              <CompareSlider photo={img(entry.key, "photo")} lego={img(entry.key, "lego")} title={entry.title} />
              <figcaption className="muted small">
                Photo: <a href={entry.photo.url} target="_blank" rel="noreferrer">{entry.photo.author || "Wikimedia Commons"}</a>, {entry.photo.licence}
              </figcaption>
            </figure>
          ) : <img className="gallery-lego-only" src={img(entry.key, "lego")} alt={`${entry.title}: LEGO model`} />}
        </div>
        <footer>
          <a className="button primary" href={buildLink(entry.key)}>Build it step by step</a>
          <span className="muted small">Opens the builder with the building manual and the parts list.</span>
        </footer>
      </section>
    </div>
  );
}

// The model itself, turning slowly. Drag to look around.
function LiveModel({ entry }) {
  const [scene, setScene] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let live = true;
    setScene(null);
    setError(null);
    (async () => {
      try {
        const summary = await predict({ engine: "studio", building: entry.key });
        const json = await getFile(summary.files.model);
        await new Promise(resolve => setTimeout(resolve, 30));   // let "Loading" paint before the build
        if (live) setScene(buildStudio(json));
      } catch (err) {
        if (live) setError(err.message);
      }
    })();
    return () => { live = false; };
  }, [entry.key]);

  const spin = stage => {
    if (!stage || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    stage.controls.autoRotate = true;
    stage.controls.autoRotateSpeed = 1.6;
  };
  const message = error ? `Could not load the 3D model: ${error}` : !scene ? <Loading text="Loading the 3D model…" /> : null;
  return (
    <div className="gallery-live">
      <Viewer scene={scene} step={scene?.total} message={message} onStage={spin} />
    </div>
  );
}
