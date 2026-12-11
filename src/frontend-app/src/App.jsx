import { useCallback, useEffect, useRef, useState } from "react";
import { generate, getFile, getHealth, getModels, isCancelled, predict } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import BrickTrail from "./components/BrickTrail.jsx";
import BuildPlayer from "./components/BuildPlayer.jsx";
import GeneratePanel, { GENERATE_ENGINES } from "./components/GeneratePanel.jsx";
import Loading from "./components/Loading.jsx";
import Manual from "./components/Manual.jsx";
import Picker from "./components/Picker.jsx";
import Summary from "./components/Summary.jsx";
import Viewer from "./components/Viewer.jsx";
import { API_BASE_URL } from "./config.js";
import { cropToContent } from "./viewer/crop.js";
import { massingToStudio } from "./viewer/massing.js";
import { inventory, manualPages, partsInRange } from "./viewer/steps.js";
import { buildStudio } from "./viewer/studio.js";

// A link can open the page on a build: /?engine=studio&building=harvard-hall&step=822 (step optional; target for
// massing). Read once, when the catalogue has loaded.
function linkedBuild() {
  const q = new URLSearchParams(window.location.search);
  if (!q.get("building")) return null;
  const step = q.get("step");
  return { engine: q.get("engine") || "studio", building: q.get("building"), target: Number(q.get("target")) || 1500,
           step: step == null ? null : Number(step) };
}

// What the page is doing while a build is in flight, for the message over the 3D view.
const PHASES = {
  compiling: "Compiling… the first build of a model takes a few seconds; repeats come from the cache.",
  generating: "Generating…",
  loading: "Downloading the model…",
  drawing: "Drawing the parts…",
};

// While generating, the job's stage says more than "Generating…" (GET /api/v1/jobs/{id}).
function generatingText(name, job) {
  const stage = {
    queued: "Waiting for a free slot on the API…",
    generating: `Designing ${name}: the agent is writing a brick program…`,
    compiling: `Compiling the program for ${name}…`,
  }[job?.status === "queued" ? "queued" : job?.stage] ?? `Generating ${name}…`;
  return job?.message ? `${stage} ${job.message}` : stage;
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [models, setModels] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [choice, setChoice] = useState({ engine: "studio", building: "", target: 1500 });
  const [result, setResult] = useState(null);
  const [scene, setScene] = useState(null);
  const [model, setModel] = useState(null);      // the model in studio shape, for the build player
  const [step, setStep] = useState(null);         // build player position: steps done (scene.total = finished)
  const [buildError, setBuildError] = useState(null);
  const [phase, setPhase] = useState(null);       // null when idle, else a key of PHASES
  const [startedAt, setStartedAt] = useState(null); // when the build in flight started, for the elapsed time
  const [gen, setGen] = useState({ name: "", engine: "studio" });   // the Generate panel's fields
  const [job, setJob] = useState(null);           // the running generation's latest state, null otherwise
  const [manual, setManual] = useState(null);     // the instruction manual being printed, null otherwise
  const stage = useRef(null);                     // the 3D stage, for "download a render"
  const cancelGeneration = useRef(null);          // aborts the running generation (and its job on the API)

  // Ask the API what it can build. Studio is the default engine when this deployment has it.
  const [connecting, setConnecting] = useState(false);
  const connect = useCallback(() => {
    // The error panel stays up (with "Retrying…") until an answer arrives.
    setConnecting(true);
    Promise.all([getHealth(), getModels()])
      .then(([h, m]) => {
        setLoadError(null);
        setHealth(h);
        setModels(m);
        if (!m.engines.studio?.available) setChoice(c => ({ ...c, engine: "massing" }));
      })
      .catch(err => setLoadError(err.message))
      .finally(() => setConnecting(false));
  }, []);
  useEffect(connect, [connect]);

  // Follow a link's build once the catalogue is in, if this deployment knows that building.
  const linked = useRef(linkedBuild());
  useEffect(() => {
    const want = linked.current;
    if (!models || !want) return;
    linked.current = null;
    const known = models.engines[want.engine]?.programs?.some(p => p.key === want.building);
    if (!known) {
      setBuildError(Object.assign(new Error(`The link asks for ${want.engine} building "${want.building}", which this API does not have.`),
                                  { title: "Can't open this link" }));
      return;
    }
    setChoice({ engine: want.engine, building: want.building, target: want.target });
    build(want, want.step);
    // Runs once, when the catalogue arrives; build() is a plain function redefined every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [models]);

  // /build#generate (the home page's button, the header's Generate link): put the cursor in the name field.
  useEffect(() => {
    const focusGenerate = () => { if (window.location.hash === "#generate") document.getElementById("gen-name")?.focus(); };
    if (models) focusGenerate();
    window.addEventListener("hashchange", focusGenerate);
    return () => window.removeEventListener("hashchange", focusGenerate);
  }, [models]);

  // A catalogue building: one POST /predict.
  function build(request = choice, openAt = null) {
    const body = { engine: request.engine, building: request.building };
    if (request.engine === "massing") body.target = request.target;
    return show("compiling", () => predict(body), openAt);
  }

  // Any building: a job on the API that the page polls until the agent and the compiler are done.
  function generateBuilding() {
    const control = new AbortController();
    cancelGeneration.current = control;
    const name = gen.name.trim();
    setJob({ status: "queued", name });
    return show("generating", () => generate({ name, engine: genEngine }, {
      signal: control.signal,
      onUpdate: update => setJob({ ...update, name }),
    }));
  }

  // Get a summary from the API, then download, convert and draw its model. Shared by both ways of building.
  async function show(firstPhase, getSummary, openAt = null) {
    setBuildError(null);
    setResult(null);
    setScene(null);
    setModel(null);
    setStartedAt(Date.now());
    try {
      setPhase(firstPhase);
      const summary = await getSummary();
      setResult(summary);
      // The summary has the scores; the parts themselves are in model.json (a few MB for a studio landmark).
      setPhase("loading");
      const json = await getFile(summary.files.model);
      // Massing models (Model 0, and Track A's BrickSpec builds) are converted to the studio shape, so both engines
      // share the renderer and the build player.
      setPhase("drawing");
      // Yield once so the message can paint before the (synchronous) build. A timeout, not requestAnimationFrame:
      // rAF never fires in a background tab, which would leave the page stuck here until the tab is shown.
      await new Promise(resolve => setTimeout(resolve, 30));
      const shaped = summary.engine === "studio" ? json : massingToStudio(json);
      const built = buildStudio(shaped);
      setModel(shaped);
      // Open on the finished model (the player rebuilds it from step 0), or on the step a link asked for.
      setStep(openAt == null ? built.total : Math.max(0, Math.min(built.total, openAt)));
      setScene(built);
    } catch (err) {
      setResult(null);
      // A cancel is the user's choice, not an error.
      if (!isCancelled(err)) setBuildError(Object.assign(err, { title: firstPhase === "generating" ? "Generation failed" : "Build failed" }));
    } finally {
      setPhase(null);
      setJob(null);
      cancelGeneration.current = null;
    }
  }

  // The instruction manual: one render per section from the current camera angle (that section's bricks in full
  // colour), then the browser's print dialog, where "Save as PDF" makes the file. The 3D view goes back to the step
  // it was on.
  async function printManual() {
    const s = stage.current;
    if (!s || !scene || !model || !result) return;
    const renders = manualPages(model).map(p => {
      scene.setStep(p.end, { animate: false, newFrom: p.start });
      return { n: p.n, name: p.name, image: s.snapshot(), parts: partsInRange(model, p.start, p.end) };
    });
    scene.setStep(scene.total, { animate: false });
    const cover = await cropToContent(s.snapshot());
    scene.setStep(step, { animate: false });
    const pages = await Promise.all(renders.map(async p => ({ ...p, image: await cropToContent(p.image) })));
    setManual({ name: result.name, pieces: result.pieces, score: result.validation?.score, cover, pages,
                inventory: inventory(model) });
  }

  // Print once the manual is on the page; drop it when the dialog closes.
  useEffect(() => {
    if (!manual) return;
    const done = () => setManual(null);
    window.addEventListener("afterprint", done, { once: true });
    const id = setTimeout(() => window.print(), 50);
    return () => { clearTimeout(id); window.removeEventListener("afterprint", done); };
  }, [manual]);

  function downloadRender() {
    if (!stage.current || !result) return;
    const link = document.createElement("a");
    link.href = stage.current.snapshot();
    link.download = `${result.key ?? result.building ?? "brickedup"}-${step >= (scene?.total ?? 0) ? "finished" : `step-${step}`}.png`;
    link.click();
  }

  // Engines this deployment can actually build from: available and with at least one building.
  const buildable = models ? Object.values(models.engines).filter(e => e.available && e.programs?.length) : [];
  const busy = phase !== null;
  const generating = job !== null;
  // Engines the agent can write for: the catalogue engines this API has, plus the student model when installed.
  const genEngines = models ? Object.keys(GENERATE_ENGINES).filter(key =>
    key === "brickspec" ? health?.engines?.brickspec : models.engines[key]?.available) : [];
  const genEngine = genEngines.includes(gen.engine) ? gen.engine : genEngines[0];
  let message = null;
  if (busy) {
    const text = phase === "generating" ? generatingText(job?.name ?? gen.name, job) : PHASES[phase];
    message = <Loading key="build" text={text} since={startedAt} />;
  }
  else if (!models && !loadError) message = <Loading key="connect" text="Connecting to the API…" />;
  else if (!result && !buildError && buildable.length > 0) message = "Pick a building and press Build, or name any building to generate it.";

  return (
    <div className="app">
      <BrickTrail />
      <header className="topbar">
        <h1><a href="/">BrickedUp</a></h1>
        <span className="tagline">Name a building, get a buildable brick model</span>
        <nav className="topnav" aria-label="Sections">
          <a href="#catalogue">Catalogue</a>
          <a href="#generate">Generate</a>
          <span className="topnav-sep" aria-hidden="true" />
          <a href={`${API_BASE_URL}/docs`}>API docs</a>
          <a href={`${API_BASE_URL}/api/v1/health`}>Status</a>
        </nav>
        <ApiStatus health={health} error={loadError} />
      </header>
      <main className="layout">
        {loadError && (
          <div className="panel error notice" role="alert">
            <h2>Can&apos;t reach the API</h2>
            <p>{loadError}</p>
            <p className="muted small">
              Is api-service running? From the repo root, <code>make up</code> starts it with the frontend. Then retry.
            </p>
            <button type="button" onClick={connect} disabled={connecting}>{connecting ? "Retrying…" : "Retry"}</button>
          </div>
        )}
        {models && buildable.length === 0 && (
          <div className="panel notice" role="status">
            <h2>Nothing to build</h2>
            <p>This API answered, but it has no buildings it can compile.</p>
            <ul className="messages">
              {Object.entries(models.engines).map(([key, e]) => (
                <li key={key}>{key}: {e.available ? "no buildings in its catalogue" : (e.reason ?? "not available")}</li>
              ))}
            </ul>
          </div>
        )}
        {models && (
          <div className="sidebar">
            {buildable.length > 0 && (
              <Picker models={models} {...choice} busy={busy}
                      onChange={change => setChoice(c => ({ ...c, ...change }))}
                      onBuild={() => build()} />
            )}
            <GeneratePanel enabled={Boolean(models.modes?.generate) && genEngines.length > 0}
                           reason={health?.generate_reason} engines={genEngines} name={gen.name} engine={genEngine ?? ""}
                           onChange={change => setGen(g => ({ ...g, ...change }))}
                           onGenerate={generateBuilding} onCancel={() => cancelGeneration.current?.abort()}
                           generating={generating} busy={busy} />
          </div>
        )}
        {(models || !loadError) && <section className="panel stage">
          {result && !busy && <h2 className="model-title">{result.name}</h2>}
          {buildError && (
            <div className="error build-error" role="alert">
              <div className="build-error-head">
                <strong>{buildError.title ?? "Build failed"}</strong>
                <button type="button" onClick={() => setBuildError(null)}>Dismiss</button>
              </div>
              <p>{buildError.message}</p>
              {buildError.requestId && <p className="muted small">Request id {buildError.requestId} (search for it in the API logs)</p>}
              {buildError.log && <pre className="log">{buildError.log}</pre>}
            </div>
          )}
          <Viewer scene={scene} step={step} message={message} onStage={s => { stage.current = s; }} />
          {model && scene && !busy && <BuildPlayer model={model} step={step} onStep={setStep} />}
        </section>}
        {result && !busy && <Summary result={result} onRender={scene ? downloadRender : null}
                                     onManual={scene && model ? printManual : null} />}
      </main>
      {manual && <Manual manual={manual} />}
      <footer className="footer">
        <span>BrickedUp · AC215 MLOps &amp; LLMOps, Harvard, Fall 2026 · Gianfranco, Josh, Lenny, Elvin, Nate</span>
        <nav aria-label="More">
          <a href="/">Home</a>
          <a href={`${API_BASE_URL}/docs`}>API docs</a>
        </nav>
      </footer>
    </div>
  );
}
