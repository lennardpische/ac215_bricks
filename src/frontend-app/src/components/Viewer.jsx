// React wrapper around the 3D stage: creates it once for its <div>, hands it each new scene to show, and moves the
// scene to the player's step.
import { useEffect, useRef } from "react";
import { BrickStage } from "../viewer/scene.js";

export default function Viewer({ scene, step, message, onStage }) {
  const holder = useRef(null);
  const stage = useRef(null);

  useEffect(() => {
    stage.current = new BrickStage(holder.current);
    if (import.meta.env.DEV) window.__brickStage = stage.current;   // for poking at it from the console in dev
    onStage?.(stage.current);      // the page uses it for "download a render"
    return () => { onStage?.(null); stage.current.dispose(); };
    // The stage is created once per mount; a new onStage callback each render must not rebuild it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!stage.current) return;
    if (scene) {
      stage.current.show(scene.object, scene.box);
      stage.current.onFrame = scene.tick;
    } else {
      stage.current.clear();
      stage.current.onFrame = null;
    }
  }, [scene]);

  useEffect(() => {
    if (scene && step != null) scene.setStep(step);
  }, [scene, step]);

  return (
    // data-steps: the shown model's step count, for the system tests (and anyone inspecting the page).
    <div className="viewer" ref={holder} data-steps={scene?.total ?? ""}>
      {message && <div className="viewer-msg">{message}</div>}
    </div>
  );
}
