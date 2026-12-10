import { useEffect } from "react";

// The home page at /: a wall that builds itself and the two ways into the app. Same look as the API's old
// coming-soon page (src/api-service/api_service/static/coming-soon.html).
export const BRICK_COLOURS = ["#e3402f", "#f5c518", "#3a7bd5", "#3aa46a"];
const ROWS = [4, 3, 2];

export default function Home() {
  useEffect(() => brickTrail(document.getElementById("trail")), []);
  let n = 0;
  return (
    <div className="home">
      <canvas id="trail" aria-hidden="true" />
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
        <div className="tag rise" style={{ animationDelay: "1.3s" }}><span className="dot" />Work in progress</div>
        <h1 className="rise" style={{ animationDelay: "1.45s" }}>BrickedUp</h1>
        <p className="rise" style={{ animationDelay: "1.6s" }}>Name a building, get a LEGO model you can actually build.</p>
        <nav className="links rise" style={{ animationDelay: "1.75s" }} aria-label="Start">
          <a className="cta" href="/build">Build a landmark</a>
          <a href="/build#generate">Generate any building</a>
        </nav>
      </main>
    </div>
  );
}

// The cursor drops small bricks that fall, tumble and fade. Returns the cleanup for useEffect.
function brickTrail(canvas) {
  if (!canvas || !window.matchMedia || matchMedia("(prefers-reduced-motion: reduce)").matches
      || !matchMedia("(pointer: fine)").matches) return undefined;
  const ctx = canvas.getContext("2d"), bricks = [];
  let frame = 0, last = null;
  const resize = () => {
    const dpr = devicePixelRatio || 1;
    canvas.width = innerWidth * dpr; canvas.height = innerHeight * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  const tick = () => {
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    for (let i = bricks.length - 1; i >= 0; i--) {
      const b = bricks[i];
      b.vy += .25; b.x += b.vx; b.y += b.vy; b.rot += b.spin; b.life -= .02;
      if (b.life <= 0) { bricks.splice(i, 1); continue; }
      ctx.save();
      ctx.globalAlpha = b.life;
      ctx.translate(b.x, b.y); ctx.rotate(b.rot);
      ctx.fillStyle = b.color;
      ctx.fillRect(-7, -3, 14, 6);
      ctx.fillRect(-5, -5, 3, 2); ctx.fillRect(2, -5, 3, 2);
      ctx.restore();
    }
    frame = bricks.length ? requestAnimationFrame(tick) : 0;
  };
  const move = e => {
    if (e.pointerType !== "mouse") return;
    if (last && Math.hypot(e.clientX - last.x, e.clientY - last.y) < 28) return;
    last = { x: e.clientX, y: e.clientY };
    if (bricks.length > 40) bricks.shift();
    bricks.push({ x: e.clientX, y: e.clientY, vx: (Math.random() - .5) * 1.5, vy: -1.5 - Math.random() * 1.5,
                  rot: Math.random() * Math.PI, spin: (Math.random() - .5) * .2, life: 1,
                  color: BRICK_COLOURS[Math.floor(Math.random() * BRICK_COLOURS.length)] });
    if (!frame) frame = requestAnimationFrame(tick);
  };
  addEventListener("pointermove", move, { passive: true });
  addEventListener("resize", resize);
  resize();
  return () => {
    removeEventListener("pointermove", move);
    removeEventListener("resize", resize);
    cancelAnimationFrame(frame);
  };
}
