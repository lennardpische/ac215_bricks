import { API_BASE_URL } from "../config.js";
import BrickTrail, { BRICK_COLOURS } from "./BrickTrail.jsx";

// The home page at /: a wall that builds itself and the two ways into the app. Same look as the API's old
// coming-soon page (src/api-service/api_service/static/coming-soon.html).
const ROWS = [4, 3, 2];

export default function Home() {
  let n = 0;
  return (
    <div className="home">
      <BrickTrail />
      <header className="home-top">
        <nav aria-label="API">
          <a href={`${API_BASE_URL}/docs`}>API docs</a>
          <a href={`${API_BASE_URL}/api/v1/health`}>Status</a>
        </nav>
      </header>
      <main>
        <div className="wall" aria-hidden="true">
          {ROWS.map((count, r) => (
            <div className="row" key={r}>
              {Array.from({ length: count }, () => {
                const i = n++;
                return <div className="b" key={i} style={{ background: BRICK_COLOURS[i % 4], animationDelay: `${i * 110}ms` }} />;
              })}
            </div>
          ))}
        </div>
        <h1 className="rise" style={{ animationDelay: "1.3s" }}>BrickedUp</h1>
        <p className="rise" style={{ animationDelay: "1.45s" }}>Name a building, get a LEGO model you can actually build.</p>
        <nav className="links rise" style={{ animationDelay: "1.6s" }} aria-label="Start">
          <a className="cta" href="/build">Build a landmark</a>
          <a href="/build#generate">Generate any building</a>
          <a href="/gallery">See the gallery</a>
        </nav>
      </main>
    </div>
  );
}
