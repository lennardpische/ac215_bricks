import { useEffect, useRef } from "react";

// LEGO red, yellow, blue, green: the bricks on the home page, the cursor trail and the logo.
export const BRICK_COLOURS = ["#e3402f", "#f5c518", "#3a7bd5", "#3aa46a"];

// A full-page canvas, behind nothing and in front of nothing clickable: the cursor drops small bricks that fall,
// tumble and fade. Off for touch screens and for people who asked for less motion. Not over the 3D view, where
// dragging rotates the model.
export default function BrickTrail() {
  const canvas = useRef(null);
  useEffect(() => brickTrail(canvas.current), []);
  return <canvas className="brick-trail" ref={canvas} aria-hidden="true" />;
}

// Returns the cleanup for useEffect.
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
    if (e.pointerType !== "mouse" || e.target?.closest?.(".viewer")) return;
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
