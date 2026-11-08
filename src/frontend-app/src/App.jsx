import { useCallback, useEffect, useRef, useState } from "react";
import { getFile, getHealth, getModels, predict } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import BuildPlayer from "./components/BuildPlayer.jsx";
import Picker from "./components/Picker.jsx";
import Summary from "./components/Summary.jsx";
import Viewer from "./components/Viewer.jsx";
import { massingToStudio } from "./viewer/massing.js";
import { buildStudio } from "./viewer/studio.js";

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
  const stage = useRef(null);                     // the 3D stage, for "download a render"

  // Ask the API what it can build. Studio is the default engine when this deployment has it.
  const connect = useCallback(() => {
    setLoadError(null);
    Promise.all([getHealth(), getModels()])
      .then(([h, m]) => {
        setHealth(h);
        setModels(m);
        if (!m.engines.studio?.available) setChoice(c => ({ ...c, engine: "massing" }));
      })
      .catch(err => setLoadError(err.message));
  }, []);
  useEffect(connect, [connect]);

  async function build() {
    setBuildError(null);
    setScene(null);
    setModel(null);
    try {
      setPhase("compiling");
      const body = { engine: choice.engine, building: choice.building };
      if (choice.engine === "massing") body.target = choice.target;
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
      setStep(built.total);             // open on the finished model; the player rebuilds it from step 0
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

  const busy = phase !== null;
  let message = null;
  if (busy) message = PHASES[phase];
  else if (!result && !buildError) message = models ? "Pick a building and press Build." : null;

  return (
    <div className="app">
      <header className="topbar">
        <h1>BrickedUp</h1>
        <span className="tagline">Name a building, get a buildable brick model</span>
        <ApiStatus health={health} error={loadError} />
      </header>
      <main className="layout">
        {loadError && (
          <div className="panel error">
            <p>{loadError}</p>
            <button type="button" onClick={connect}>Retry</button>
          </div>
        )}
        {models && (
          <Picker models={models} {...choice} busy={busy}
                  onChange={change => setChoice(c => ({ ...c, ...change }))}
                  onBuild={build} />
        )}
        <section className="panel stage">
          {result && !busy && <h2 className="model-title">{result.name}</h2>}
          {buildError && (
            <div className="error" role="alert">
              <p>{buildError.message}</p>
              {buildError.requestId && <p className="muted small">Request id {buildError.requestId} (search it in the API's logs)</p>}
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
