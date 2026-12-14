import { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { generate, getFile, getHealth, getModels, isCancelled, predict } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import BrickTrail from "./components/BrickTrail.jsx";
import BuildPlayer from "./components/BuildPlayer.jsx";
import GeneratePanel, { GENERATE_ENGINES } from "./components/GeneratePanel.jsx";
import Loading from "./components/Loading.jsx";
import MyBuilds from "./components/MyBuilds.jsx";
import Picker from "./components/Picker.jsx";
import Summary from "./components/Summary.jsx";
import Viewer from "./components/Viewer.jsx";
import { addBuild, loadBuilds } from "./buildHistory.js";
import { API_BASE_URL } from "./config.js";
import { quotaFor } from "./limits.js";
import useLimits from "./useLimits.js";
import { massingToStudio } from "./viewer/massing.js";
import { buildStudio } from "./viewer/studio.js";

// The building manual is loaded when first opened: it brings the engine's compiler (parts list, Rebrickable export).
const Manual = lazy(() => import("./components/Manual.jsx"));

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

// "40 seconds", "3 minutes": how long a busy API asked us to wait (Retry-After).
function waitText(seconds) {
  return seconds < 90 ? `${Math.max(1, Math.round(seconds))} seconds` : `${Math.round(seconds / 60)} minutes`;
}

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
  const [view, setView] = useState("model");      // what the stage shows: "model" (3D + player) or "manual"
  const [buildError, setBuildError] = useState(null);
  const [phase, setPhase] = useState(null);       // null when idle, else a key of PHASES
  const [startedAt, setStartedAt] = useState(null); // when the build in flight started, for the elapsed time
  const [gen, setGen] = useState({ name: "", generator: "claude", engine: "studio", photo: null });   // the Generate panel's fields
  const [job, setJob] = useState(null);           // the running generation's latest state, null otherwise
  const [builds, setBuilds] = useState(loadBuilds);   // "Your builds": this browser's last generated buildings
  const stage = useRef(null);                     // the 3D stage, for "download a render"
  const { limits, refresh: refreshLimits, noteLimitHit } = useLimits(Boolean(models?.modes?.generate));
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
    // Qwen + RAG is engine brickspec; the API counts it against the Qwen budget either way. A photo goes to
    // Claude's designer, which is engine studio.
    const photo = genGenerator === "claude" ? gen.photo?.url : undefined;
    const engine = genGenerator === "qwen-rag" ? "brickspec" : photo ? "studio" : genEngine;
    return show("generating", () => generate({ name, engine, ...(photo ? { photo } : {}) }, {
      signal: control.signal,
      onUpdate: update => setJob({ ...update, name }),
    }));
  }

  // A building from "Your builds": its summary is kept in the browser, its files on the API. Nothing is generated.
  function openSaved(summary) {
    return show("loading", () => Promise.resolve(summary));
  }

  // Get a summary from the API, then download, convert and draw its model. Shared by both ways of building.
  async function show(firstPhase, getSummary, openAt = null) {
    setBuildError(null);
    setResult(null);
    setScene(null);
    setModel(null);
    setView("model");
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
      if (firstPhase === "generating") setBuilds(addBuild(summary));
    } catch (err) {
      setResult(null);
      if (err.limit) noteLimitHit(err.limit);   // the Generate panel says so, and offers the other generator
      else if (err.status === 429) setBuildError(Object.assign(err, { title: "Too busy right now",
        message: `${err.message}${err.retryAfter ? ` Try again in about ${waitText(err.retryAfter)}.` : ""}` }));
      // A cancel is the user's choice, not an error.
      else if (!isCancelled(err)) setBuildError(Object.assign(err, { title: firstPhase === "generating" ? "Generation failed"
        : firstPhase === "loading" ? "Can't open this build (the API keeps builds for 7 days)" : "Build failed" }));
    } finally {
      setPhase(null);
      setJob(null);
      cancelGeneration.current = null;
      if (firstPhase === "generating") refreshLimits();   // the count changed (or a limit was hit)
    }
  }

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
  const showManual = view === "manual" && Boolean(model && scene) && !busy;
  const generating = job !== null;
  // Engines the agent can write for: the catalogue engines this API has, plus the student model when installed.
  const genEngines = models ? Object.keys(GENERATE_ENGINES).filter(key => models.engines[key]?.available) : [];
  const genEngine = genEngines.includes(gen.engine) ? gen.engine : genEngines[0];
  // Who can design a building on this deployment: Claude needs an engine, Qwen + RAG its server (engine brickspec).
  const generators = [
    { key: "claude", available: genEngines.length > 0, reason: "No engine for Claude on this deployment." },
    { key: "qwen-rag", available: Boolean(health?.engines?.brickspec), reason: "Not running on this deployment yet." },
  ];
  const genGenerator = generators.find(g => g.key === gen.generator)?.available ? gen.generator
    : (generators.find(g => g.available)?.key ?? gen.generator);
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
          <a href="/gallery">Gallery</a>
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
            <GeneratePanel enabled={Boolean(models.modes?.generate) && generators.some(g => g.available)}
                           reason={health?.generate_reason} generators={generators} generator={genGenerator}
                           engines={genEngines} name={gen.name} engine={genEngine ?? ""} photo={gen.photo}
                           onChange={change => setGen(g => ({ ...g, ...change }))}
                           onGenerate={generateBuilding} onCancel={() => cancelGeneration.current?.abort()}
                           generating={generating} busy={busy} quotas={{ claude: quotaFor(limits, "claude"), "qwen-rag": quotaFor(limits, "qwen-rag") }} />
            <MyBuilds builds={builds} onOpen={openSaved} busy={busy} />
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
          {model && scene && !busy && (
            <div className="view-tabs" role="group" aria-label="View">
              <button type="button" aria-pressed={view === "model"} onClick={() => setView("model")}>3D model</button>
              <button type="button" aria-pressed={view === "manual"} onClick={() => setView("manual")}>Building manual</button>
            </div>
          )}
          {/* The model view stays mounted (hidden) while the manual is open, so its scene and camera are kept. */}
          <div className="model-view" hidden={showManual}>
            <Viewer scene={scene} step={step} message={message} onStage={s => { stage.current = s; }} />
            {model && scene && !busy && !showManual && <BuildPlayer model={model} step={step} onStep={setStep} />}
          </div>
          {showManual && (
            <Suspense fallback={<div className="viewer"><div className="viewer-msg"><Loading text="Opening the manual…" /></div></div>}>
              <Manual model={model} title={result?.name ?? model.title ?? model.name ?? "Model"} fileKey={result?.key ?? "model"} />
            </Suspense>
          )}
        </section>}
        {result && !busy && <Summary result={result} onRender={scene ? downloadRender : null} />}
      </main>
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
