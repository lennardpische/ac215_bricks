import { useEffect, useState } from "react";
import { getHealth, getModels, predict } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import Picker from "./components/Picker.jsx";
import Summary from "./components/Summary.jsx";

export default function App() {
  const [health, setHealth] = useState(null);
  const [models, setModels] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [choice, setChoice] = useState({ engine: "studio", building: "", target: 1500 });
  const [result, setResult] = useState(null);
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
    try {
      const body = { engine: choice.engine, building: choice.building };
      if (choice.engine === "massing") body.target = choice.target;
      setResult(await predict(body));
    } catch (err) {
      setBuildError(err);
    } finally {
      setBusy(false);
    }
  }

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
          {busy && <p className="muted">Building… (a studio landmark takes a few seconds the first time)</p>}
          {buildError && (
            <div className="error">
              <p>{buildError.message}</p>
              {buildError.log && <pre className="log">{buildError.log}</pre>}
            </div>
          )}
          {!busy && !buildError && result && <h2 className="model-title">{result.name}</h2>}
          {!busy && !buildError && !result && <p className="muted">Pick a building and press Build.</p>}
        </section>
        {result && !busy && <Summary result={result} />}
      </main>
    </div>
  );
}
