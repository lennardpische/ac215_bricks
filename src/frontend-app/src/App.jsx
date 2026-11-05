import { useEffect, useState } from "react";
import { getHealth, getModels } from "./api.js";
import ApiStatus from "./components/ApiStatus.jsx";
import Picker from "./components/Picker.jsx";

export default function App() {
  const [health, setHealth] = useState(null);
  const [models, setModels] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [choice, setChoice] = useState({ engine: "studio", building: "", target: 1500 });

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
          <Picker models={models} {...choice} busy={false}
                  onChange={change => setChoice(c => ({ ...c, ...change }))}
                  onBuild={() => {}} />
        )}
      </main>
    </div>
  );
}
