// 3D view of a compiled model.json. Each part is a box at its grid position: x and z in studs, y in plates.
// One stud is 1 unit and one plate is 0.4 (a plate is 3.2 mm tall on an 8 mm stud pitch). All parts share one
// InstancedMesh, so a few thousand of them is one draw call.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { colorOf } from "./colors.js";

const PLATE = 0.4;
const GAP = 0.04;   // shrink each box a little so the seams between parts show

export function createViewer(container) {
  // alpha: let the container's CSS background (light or dark theme) show through.
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 1.8);
  sun.position.set(1, 2, 1.4);
  scene.add(sun);

  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 5000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  let mesh = null, ground = null;

  function resize() {
    const { clientWidth: w, clientHeight: h } = container;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(h, 1);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(container);
  resize();

  renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });

  function show(model) {
    if (mesh) { scene.remove(mesh); mesh.geometry.dispose(); mesh.material.dispose(); }
    if (ground) { scene.remove(ground); ground.geometry.dispose(); ground.material.dispose(); }

    // Pins and other zero-size helper parts have nothing to draw.
    const parts = model.bricks.filter(b => b.w > 0 && b.d > 0 && b.h > 0);
    mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ roughness: 0.55 }), parts.length);
    const m = new THREE.Matrix4(), color = new THREE.Color();
    const box = new THREE.Box3();
    parts.forEach((b, i) => {
      const pos = new THREE.Vector3(b.x + b.w / 2, (b.y + b.h / 2) * PLATE, b.z + b.d / 2);
      const size = new THREE.Vector3(b.w - GAP, b.h * PLATE - GAP / 2, b.d - GAP);
      m.compose(pos, new THREE.Quaternion(), size);
      mesh.setMatrixAt(i, m);
      mesh.setColorAt(i, color.set(colorOf(b.color)));
      box.expandByPoint(pos.clone().sub(size.clone().multiplyScalar(0.5)));
      box.expandByPoint(pos.clone().add(size.clone().multiplyScalar(0.5)));
    });
    scene.add(mesh);

    // A baseplate under the footprint, and a camera that frames the whole model.
    const c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
    ground = new THREE.Mesh(new THREE.BoxGeometry(s.x + 4, 0.2, s.z + 4), new THREE.MeshStandardMaterial({ color: 0x4b9f4a, roughness: 0.9 }));
    ground.position.set(c.x, -0.1, c.z);
    scene.add(ground);

    const radius = s.length() / 2;
    const dist = radius / Math.sin((camera.fov * Math.PI) / 360) * 1.05;
    controls.target.copy(c);
    camera.position.copy(c).add(new THREE.Vector3(1, 0.55, 1.2).normalize().multiplyScalar(dist));
    camera.near = dist / 100; camera.far = dist * 10;
    camera.updateProjectionMatrix();
    return parts.length;
  }

  return { show };
}
