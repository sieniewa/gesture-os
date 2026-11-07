// Three.js renderer. Sensor-agnostic: it only draws canonical FK results (21 landmarks,
// frames) supplied by the caller. It never computes or fills in joint data itself.
import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { CSS2DRenderer, CSS2DObject } from "three/examples/jsm/renderers/CSS2DRenderer.js";
import { SPEC, LANDMARK_NAMES } from "../core/spec";
import type { FKResult } from "../core/kinematics";
import type { Vec3 } from "../core/math";

export type HandStyle = "reference" | "prediction";
export interface HandDraw { id: string; fk: FKResult; offset: Vec3; style: HandStyle }
export type TrajectoryMode = "off" | "tips" | "all";
export interface ViewOptions {
  showIndices: boolean; showNames: boolean; showWorldAxes: boolean; showGrid: boolean;
  showPalmFrame: boolean; showRingFrame: boolean; showJointFrames: boolean; trajectory: TrajectoryMode;
}
/** Generic geometric annotations (e.g. pad centres and normals). Renderer stays sensor-agnostic. */
export interface Annotation { p: Vec3; dir?: Vec3; length?: number; color: string; radius?: number }
interface Props { hands: HandDraw[]; options: ViewOptions; trailResetKey: number; viewResetKey: number; onDropFile?: (f: File) => void; annotations?: Annotation[] }

const FINGER_OF: number[] = [0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5];
const FINGER_COLORS = ["#c8ccd2", "#d2b07c", "#8fb0d4", "#9cc29a", "#bd9cc4", "#d49a8e"];
const AXIS_COLORS = [0xd06868, 0x6dba6c, 0x6b8fd2];
const PRED_COLOR = "#e3a64b";
const TRAIL_LEN = 360;
const Y_UP = new THREE.Vector3(0, 1, 0);

class Triad {
  obj: THREE.LineSegments;
  constructor(len: number, opacity = 1) {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(new Array(18).fill(0), 3));
    const c: number[] = [];
    for (const a of AXIS_COLORS) { const col = new THREE.Color(a); c.push(col.r, col.g, col.b, col.r, col.g, col.b); }
    g.setAttribute("color", new THREE.Float32BufferAttribute(c, 3));
    this.obj = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, transparent: opacity < 1, opacity, depthTest: false }));
    this.obj.renderOrder = 5;
    this.len = len;
  }
  len: number;
  set(R: number[][], p: Vec3, off: Vec3) {
    const pos = this.obj.geometry.getAttribute("position") as THREE.BufferAttribute;
    const o = [p[0] + off[0], p[1] + off[1], p[2] + off[2]];
    for (let k = 0; k < 3; k++) {
      pos.setXYZ(2 * k, o[0], o[1], o[2]);
      pos.setXYZ(2 * k + 1, o[0] + this.len * R[0][k], o[1] + this.len * R[1][k], o[2] + this.len * R[2][k]);
    }
    pos.needsUpdate = true;
    this.obj.geometry.computeBoundingSphere();
  }
}

function label(text: string, cls: string) {
  const el = document.createElement("div");
  el.className = cls;
  el.textContent = text;
  return new CSS2DObject(el);
}

class HandRig {
  group = new THREE.Group();
  joints: THREE.Mesh[] = [];
  bones: THREE.Mesh[] = [];
  labels: CSS2DObject[] = [];
  triads = new Map<string, Triad>();
  trails: { line: THREE.Line; buf: Float32Array; n: number }[] = [];
  constructor(public style: HandStyle) {
    const pred = style === "prediction";
    const jointGeo = new THREE.SphereGeometry(1, 20, 14);
    const boneGeo = new THREE.CylinderGeometry(1, 1, 1, 12, 1);
    for (let i = 0; i < 21; i++) {
      const m = new THREE.MeshStandardMaterial({
        color: pred ? PRED_COLOR : FINGER_COLORS[FINGER_OF[i]], roughness: 0.55, metalness: 0.05,
        transparent: pred, opacity: pred ? 0.85 : 1,
      });
      const s = new THREE.Mesh(jointGeo, m);
      const r = i === 0 ? 0.0042 : SPEC.fingertips.includes(i) ? 0.0032 : 0.0036;
      s.scale.setScalar(pred ? r * 0.8 : r);
      this.joints.push(s); this.group.add(s);
      const l = label(String(i), "lm-label");
      this.labels.push(l); this.group.add(l);
    }
    const boneMat = new THREE.MeshStandardMaterial({
      color: pred ? PRED_COLOR : "#9aa1ab", roughness: 0.7, transparent: true, opacity: pred ? 0.55 : 0.9,
    });
    for (let e = 0; e < SPEC.skeleton_edges.length; e++) {
      const b = new THREE.Mesh(boneGeo, boneMat);
      this.bones.push(b); this.group.add(b);
    }
    for (let i = 0; i < 21; i++) {
      const buf = new Float32Array(TRAIL_LEN * 3);
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(buf, 3));
      g.setDrawRange(0, 0);
      const line = new THREE.Line(g, new THREE.LineBasicMaterial({
        color: pred ? PRED_COLOR : FINGER_COLORS[FINGER_OF[i]], transparent: true, opacity: 0.55,
      }));
      line.frustumCulled = false;
      this.trails.push({ line, buf, n: 0 }); this.group.add(line);
    }
  }
  triad(key: string, len: number, opacity = 1) {
    let t = this.triads.get(key);
    if (!t) { t = new Triad(len, opacity); this.triads.set(key, t); this.group.add(t.obj); }
    return t;
  }
  dispose() {
    // CSS2DRenderer does not remove label elements when objects leave the scene.
    for (const l of this.labels) l.element.remove();
    this.group.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.geometry) m.geometry.dispose();
      const mat = m.material as THREE.Material | THREE.Material[] | undefined;
      if (Array.isArray(mat)) mat.forEach((x) => x.dispose()); else mat?.dispose();
    });
  }
  resetTrails() { for (const t of this.trails) { t.n = 0; t.line.geometry.setDrawRange(0, 0); } }
  update(fk: FKResult, off: Vec3, o: ViewOptions) {
    const P = fk.landmarks;
    const pos = (i: number) => new THREE.Vector3(P[i]![0] + off[0], P[i]![1] + off[1], P[i]![2] + off[2]);
    for (let i = 0; i < 21; i++) {
      const ok = P[i] !== null;
      this.joints[i].visible = ok;
      const l = this.labels[i];
      l.visible = ok && (o.showIndices || o.showNames) && this.style === "reference";
      if (ok) {
        const v = pos(i);
        this.joints[i].position.copy(v);
        l.position.copy(v);
        l.element.textContent = o.showIndices && o.showNames ? `${i} ${LANDMARK_NAMES[i]}` : o.showNames ? LANDMARK_NAMES[i] : String(i);
      }
    }
    SPEC.skeleton_edges.forEach(([a, b], e) => {
      const bone = this.bones[e];
      if (!P[a] || !P[b]) { bone.visible = false; return; }
      const pa = pos(a), pb = pos(b);
      const d = pb.clone().sub(pa);
      const len = d.length();
      bone.visible = len > 1e-9;
      bone.position.copy(pa).addScaledVector(d, 0.5);
      bone.quaternion.setFromUnitVectors(Y_UP, d.normalize());
      const r = this.style === "prediction" ? 0.0011 : 0.0016;
      bone.scale.set(r, len, r);
    });
    // coordinate frames
    for (const t of this.triads.values()) t.obj.visible = false;
    const show = (key: string, len: number, opacity = 1) => {
      const f = fk.frames[key];
      if (!f) return;
      const t = this.triad(key, len, opacity);
      t.set(f.R, f.p, off);
      t.obj.visible = true;
    };
    if (this.style === "reference") {
      if (o.showPalmFrame) show("palm", 0.03);
      if (o.showRingFrame) show("R", 0.018);
      if (o.showJointFrames) for (const k of Object.keys(fk.frames)) if (/\.(\d|base)$/.test(k)) show(k, 0.010, 0.8);
    }
    // trajectories
    for (let i = 0; i < 21; i++) {
      const t = this.trails[i];
      const want = o.trajectory === "all" || (o.trajectory === "tips" && SPEC.fingertips.includes(i));
      t.line.visible = want;
      if (!P[i]) continue;
      const v = pos(i);
      const last = t.n > 0 ? new THREE.Vector3(t.buf[(t.n - 1) * 3], t.buf[(t.n - 1) * 3 + 1], t.buf[(t.n - 1) * 3 + 2]) : null;
      if (last && last.distanceTo(v) < 2e-4) continue;
      if (t.n === TRAIL_LEN) { t.buf.copyWithin(0, 3); t.n--; }
      t.buf.set([v.x, v.y, v.z], t.n * 3);
      t.n++;
      t.line.geometry.setDrawRange(0, t.n);
      (t.line.geometry.getAttribute("position") as THREE.BufferAttribute).needsUpdate = true;
    }
  }
}

export function Viewport({ hands, options, trailResetKey, viewResetKey, onDropFile, annotations }: Props) {
  const annoGroup = useRef<THREE.Group | null>(null);
  const host = useRef<HTMLDivElement>(null);
  const ctx = useRef<{
    scene: THREE.Scene; camera: THREE.PerspectiveCamera; controls: OrbitControls; rigs: Map<string, HandRig>;
    grid: THREE.GridHelper; axes: THREE.Group; render: () => void;
  } | null>(null);

  useEffect(() => {
    const el = host.current!;
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setClearColor(0x0e1013, 1);
    el.appendChild(renderer.domElement);
    const labels = new CSS2DRenderer();
    labels.domElement.className = "label-layer";
    el.appendChild(labels.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, 1, 0.002, 10);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.12;
    controls.minDistance = 0.05;
    controls.maxDistance = 2;
    controls.screenSpacePanning = true;

    scene.add(new THREE.HemisphereLight(0xdfe6ef, 0x1a1c20, 1.1));
    const key = new THREE.DirectionalLight(0xffffff, 1.4);
    key.position.set(0.3, 0.5, 0.6);
    scene.add(key);

    const grid = new THREE.GridHelper(0.4, 40, 0x3a414b, 0x22272e);
    grid.position.y = -0.01;
    scene.add(grid);

    const axes = new THREE.Group();
    const L = 0.05;
    ["+X", "+Y", "+Z"].forEach((name, k) => {
      const dir = new THREE.Vector3(k === 0 ? 1 : 0, k === 1 ? 1 : 0, k === 2 ? 1 : 0);
      const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), dir.clone().multiplyScalar(L)]);
      axes.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color: AXIS_COLORS[k] })));
      const l = label(name, `axis-label axis-${"xyz"[k]}`);
      l.position.copy(dir.multiplyScalar(L * 1.12));
      axes.add(l);
    });
    scene.add(axes);

    const render = () => { renderer.render(scene, camera); labels.render(scene, camera); };
    const resize = () => {
      const w = el.clientWidth, h = el.clientHeight;
      renderer.setSize(w, h, false);
      renderer.domElement.style.width = "100%";
      renderer.domElement.style.height = "100%";
      labels.setSize(w, h);
      camera.aspect = w / Math.max(h, 1);
      camera.updateProjectionMatrix();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();
    let raf = 0;
    const loop = () => { controls.update(); render(); raf = requestAnimationFrame(loop); };
    loop();
    ctx.current = { scene, camera, controls, rigs: new Map(), grid, axes, render };
    annoGroup.current = new THREE.Group();
    scene.add(annoGroup.current);
    return () => {
      cancelAnimationFrame(raf); ro.disconnect(); controls.dispose(); renderer.dispose();
      el.removeChild(renderer.domElement); el.removeChild(labels.domElement); ctx.current = null;
    };
  }, []);

  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    c.camera.position.set(0.17, 0.16, 0.34);
    c.controls.target.set(0, 0.075, 0.01);
    c.controls.update();
  }, [viewResetKey]);

  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    for (const r of c.rigs.values()) r.resetTrails();
  }, [trailResetKey]);

  useEffect(() => {
    const c = ctx.current;
    if (!c) return;
    const ids = new Set(hands.map((h) => h.id));
    for (const [id, rig] of c.rigs) if (!ids.has(id)) { c.scene.remove(rig.group); rig.dispose(); c.rigs.delete(id); }
    for (const h of hands) {
      let rig = c.rigs.get(h.id);
      if (!rig) { rig = new HandRig(h.style); c.rigs.set(h.id, rig); c.scene.add(rig.group); }
      rig.update(h.fk, h.offset, options);
    }
    c.grid.visible = options.showGrid;
    c.axes.visible = options.showWorldAxes;
  }, [hands, options]);

  useEffect(() => {
    const g = annoGroup.current;
    if (!g) return;
    for (const c of [...g.children]) {
      g.remove(c);
      c.traverse((o) => { const m = o as THREE.Mesh; m.geometry?.dispose(); (m.material as THREE.Material | undefined)?.dispose?.(); });
    }
    for (const a of annotations ?? []) {
      const sph = new THREE.Mesh(new THREE.SphereGeometry(a.radius ?? 0.0022, 14, 10), new THREE.MeshBasicMaterial({ color: a.color, depthTest: false }));
      sph.position.set(a.p[0], a.p[1], a.p[2]);
      sph.renderOrder = 6;
      g.add(sph);
      if (a.dir) {
        const arrow = new THREE.ArrowHelper(new THREE.Vector3(...a.dir).normalize(), new THREE.Vector3(...a.p), a.length ?? 0.02, a.color, 0.005, 0.003);
        (arrow.line.material as THREE.Material).depthTest = false; (arrow.cone.material as THREE.Material).depthTest = false;
        arrow.renderOrder = 6;
        g.add(arrow);
      }
    }
  }, [annotations]);

  return (
    <div
      className="viewport"
      ref={host}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files?.[0]; if (f && onDropFile) onDropFile(f); }}
    />
  );
}
