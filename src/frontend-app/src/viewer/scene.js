// The 3D stage: renderer, lights, camera and orbit controls. It knows nothing about bricks. A model builder
// (studio.js, later massing.js) hands it a THREE.Object3D plus that object's bounding box, and the stage frames it.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

export class BrickStage {
  constructor(container) {
    this.container = container;
    // preserveDrawingBuffer: lets "download a render" read the canvas after it has been drawn.
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    container.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f99, 1.4));
    const sun = new THREE.DirectionalLight(0xffffff, 2.2);
    sun.position.set(0.8, 1.6, 1.1);
    this.scene.add(sun);
    const fill = new THREE.DirectionalLight(0xffffff, 0.6);
    fill.position.set(-1, 0.6, -0.8);
    this.scene.add(fill);

    this.camera = new THREE.PerspectiveCamera(35, 1, 0.1, 10000);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;

    this.object = null;
    this._resize = () => this.resize();
    this._observer = new ResizeObserver(this._resize);
    this._observer.observe(container);
    this.resize();
    // onFrame: a per-frame hook for what is on stage (the build player's drop-in animation).
    this.onFrame = null;
    this.renderer.setAnimationLoop(now => {
      this.onFrame?.(now);
      this.controls.update();
      this.renderer.render(this.scene, this.camera);
    });
  }

  resize() {
    const { clientWidth: w, clientHeight: h } = this.container;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  // Replace what is on stage and frame it from a three-quarter view.
  show(object, box) {
    this.clear();
    this.object = object;
    this.scene.add(object);
    this.frame(box);
  }

  // Point the camera at a box from the three-quarter view, far enough back to see all of it.
  frame(box) {
    const centre = box.getCenter(new THREE.Vector3());
    const radius = box.getSize(new THREE.Vector3()).length() / 2;
    const dist = (radius / Math.sin((this.camera.fov * Math.PI) / 360)) * 1.05;
    this.controls.target.copy(centre);
    this.camera.position.copy(centre).add(new THREE.Vector3(1, 0.6, 1.25).normalize().multiplyScalar(dist));
    this.camera.near = dist / 200;
    this.camera.far = dist * 20;
    this.camera.updateProjectionMatrix();
  }

  clear() {
    if (!this.object) return;
    this.scene.remove(this.object);
    disposeTree(this.object);
    this.object = null;
  }

  // A PNG of what is on screen, for the "download a render" button.
  snapshot() {
    this.renderer.render(this.scene, this.camera);
    return this.renderer.domElement.toDataURL("image/png");
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    this._observer.disconnect();
    this.clear();
    this.controls.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}

// Free GPU memory for meshes and materials. Geometries are left alone when they belong to parts.js's shared
// cache (the builder marks those meshes with userData.sharedGeometry), since the next model reuses them.
function disposeTree(root) {
  root.traverse(node => {
    if (node.geometry && !node.userData.sharedGeometry) node.geometry.dispose();
    const mats = Array.isArray(node.material) ? node.material : node.material ? [node.material] : [];
    mats.forEach(m => m.dispose());
    if (node.dispose && node.isInstancedMesh) node.dispose();
  });
}
