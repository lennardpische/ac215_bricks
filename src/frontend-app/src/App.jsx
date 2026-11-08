import { useEffect, useState } from "react";
import { getFile, getHealth, getModels, predict } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import BuildPlayer from "./components/BuildPlayer.jsx";
import Picker from "./components/Picker.jsx";
import Summary from "./components/Summary.jsx";
import Viewer from "./components/Viewer.jsx";
import { massingToStudio } from "./viewer/massing.js";
import { buildStudio } from "./viewer/studio.js";

export default function App() {
  const [health, setHealth] = useState(null);
  const [models, setModels] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [choice, setChoice] = useState({ engine: "studio", building: "", target: 1500 });
  const [result, setResult] = useState(null);
  const [scene, setScene] = useState(null);
  const [model, setModel] = useState(null);      // the studio model.json, for the build player
  const [step, setStep] = useState(null);         // build player position: steps done (scene.total = finished)
  const [buildError, setBuildError] = useState(null);
  const [busy, setBusy] = useState(false);

  // On load: ask the API what it can build. Studio is the default engine when this deployment has it.
  useEffect(() => {
    Promise.all([getHealth(), getModels()])
      .then(([h, m]) => {
        setHealth(h);
        setModels(m);
        if (!m.engines.studio?.available) setChoice(c => ({ ...c, engine: "massing" }));
      })
      .catch(err => setLoadError(err.message));
  }, []);

  async function build() {
    setBusy(true);
    setBuildError(null);
    setScene(null);
    setModel(null);
    try {
      const body = { engine: choice.engine, building: choice.building };
      if (choice.engine === "massing") body.target = choice.target;
      const summary = await predict(body);
      setResult(summary);
      // The summary has the scores; the parts themselves are in model.json (a few MB for a studio landmark).
      // Massing models (Model 0, and Track A's BrickSpec builds) are converted to the studio shape, so both engines
      // share the renderer and the build player.
      const json = await getFile(summary.files.model);
      const shaped = summary.engine === "studio" ? json : massingToStudio(json);
      const built = buildStudio(shaped);
      setModel(shaped);
      setStep(built.total);             // open on the finished model; the player rebuilds it from step 0
      setScene(built);
    } catch (err) {
      setBuildError(err);
    } finally {
      setBusy(false);
    }
  }

  let message = null;
  if (busy) message = "Building… (a studio landmark takes a few seconds the first time)";
  else if (!result && !buildError) message = "Pick a building and press Build.";

  return (
    <div className="app">
      <header className="topbar">
        <h1>BrickedUp</h1>
        <span className="tagline">Name a building, get a buildable brick model</span>
        <ApiStatus health={health} error={loadError} />
      </header>
      <main className="layout">
        {loadError && <p className="panel error">{loadError}</p>}
        {models && (
          <Picker models={models} {...choice} busy={busy}
                  onChange={change => setChoice(c => ({ ...c, ...change }))}
                  onBuild={build} />
        )}
        <section className="panel stage">
          {result && !busy && <h2 className="model-title">{result.name}</h2>}
          {buildError && (
            <div className="error">
              <p>{buildError.message}</p>
              {buildError.log && <pre className="log">{buildError.log}</pre>}
            </div>
          )}
          <Viewer scene={scene} step={step} message={message} />
          {model && scene && !busy && <BuildPlayer model={model} step={step} onStep={setStep} />}
        </section>
        {result && !busy && <Summary result={result} />}
      </main>
    </div>
  );
}
