// React wrapper around the 3D stage: creates it once for its <div>, and hands it each new scene to show.
import { useEffect, useRef } from "react";
import { BrickStage } from "../viewer/scene.js";

export default function Viewer({ scene, message }) {
  const holder = useRef(null);
  const stage = useRef(null);

  useEffect(() => {
    stage.current = new BrickStage(holder.current);
    if (import.meta.env.DEV) window.__brickStage = stage.current;   // for poking at it from the console in dev
    return () => stage.current.dispose();
  }, []);

  useEffect(() => {
    if (!stage.current) return;
    if (scene) stage.current.show(scene.object, scene.box);
    else stage.current.clear();
  }, [scene]);

  return (
    <div className="viewer" ref={holder}>
      {message && <div className="viewer-msg">{message}</div>}
    </div>
  );
}
