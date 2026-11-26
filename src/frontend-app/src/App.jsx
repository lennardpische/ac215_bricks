import { useCallback, useEffect, useRef, useState } from "react";
import { getFile, getHealth, getModels, predict } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import BuildPlayer from "./components/BuildPlayer.jsx";
import Loading from "./components/Loading.jsx";
import Picker from "./components/Picker.jsx";
import Summary from "./components/Summary.jsx";
import Viewer from "./components/Viewer.jsx";
import { massingToStudio } from "./viewer/massing.js";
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
  compiling: "Compiling… a studio landmark takes a few seconds the first time; repeats come from the cache.",
  loading: "Downloading the model…",
  drawing: "Drawing the parts…",
};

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
  const stage = useRef(null);                     // the 3D stage, for "download a render"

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
    if (!known) { setBuildError(new Error(`The link asks for ${want.engine} building "${want.building}", which this API does not have.`)); return; }
    setChoice({ engine: want.engine, building: want.building, target: want.target });
    build(want, want.step);
    // Runs once, when the catalogue arrives; build() is a plain function redefined every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [models]);

  async function build(request = choice, openAt = null) {
    setBuildError(null);
    setScene(null);
    setModel(null);
    setStartedAt(Date.now());
    try {
      setPhase("compiling");
      const body = { engine: request.engine, building: request.building };
      if (request.engine === "massing") body.target = request.target;
      const summary = await predict(body);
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
      setBuildError(err);
    } finally {
      setPhase(null);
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
  let message = null;
  if (busy) message = <Loading key="build" text={PHASES[phase]} since={startedAt} />;
  else if (!models && !loadError) message = <Loading key="connect" text="Connecting to the API…" />;
  else if (!result && !buildError && buildable.length > 0) message = "Pick a building and press Build.";

  return (
    <div className="app">
      <header className="topbar">
        <h1>BrickedUp</h1>
        <span className="tagline">Name a building, get a buildable brick model</span>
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
        {models && buildable.length > 0 && (
          <Picker models={models} {...choice} busy={busy}
                  onChange={change => setChoice(c => ({ ...c, ...change }))}
                  onBuild={() => build()} />
        )}
        <section className="panel stage">
          {result && !busy && <h2 className="model-title">{result.name}</h2>}
          {buildError && (
            <div className="error build-error" role="alert">
              <div className="build-error-head">
                <strong>Build failed</strong>
                <button type="button" onClick={() => setBuildError(null)}>Dismiss</button>
              </div>
              <p>{buildError.message}</p>
              {buildError.requestId && <p className="muted small">Request id {buildError.requestId} (search for it in the API logs)</p>}
              {buildError.log && <pre className="log">{buildError.log}</pre>}
            </div>
          )}
          <Viewer scene={scene} step={step} message={message} onStage={s => { stage.current = s; }} />
          {model && scene && !busy && <BuildPlayer model={model} step={step} onStep={setStep} />}
        </section>
        {result && !busy && <Summary result={result} onRender={scene ? downloadRender : null} />}
      </main>
    </div>
  );
}
