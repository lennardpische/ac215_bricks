// What a long call shows while it runs: a spinner, what is happening, and how long it has taken so far
// (a studio landmark compiles in a few seconds; a generated building takes tens of seconds).
import { useEffect, useState } from "react";

export default function Loading({ text, since }) {
  const [start] = useState(() => since ?? Date.now());   // fixed at mount when the caller gives no start time
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.floor((now - start) / 1000));
  return (
    <div className="loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      <span>{text}</span>
      {seconds >= 1 && <span className="muted small elapsed">{seconds} s</span>}
    </div>
  );
}
