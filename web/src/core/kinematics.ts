// TypeScript port of python/gesture_os/kinematics.py. Must stay numerically identical
// (see tests/parity.test.ts). Units: m, rad. Missing joints are never substituted.
import { SPEC, JOINT_NAMES, RingMount } from "./spec";
import { I3, Mat3, Vec3, add, matmul, matvec, rot, basisFrom, quatToMatrix, MIRROR_X } from "./math";

export type Handedness = "right" | "left";
export type JointValues = Record<string, number | null | undefined>;
export interface Calibration { scale?: number; segment_lengths?: Record<string, number[]> }
export interface RootPose { position?: number[]; quaternion_wxyz?: number[] }
export interface Frame { R: Mat3; p: Vec3 }
export interface FKResult {
  landmarks: (Vec3 | null)[]; // world coordinates; null = invalid / unavailable
  frames: Record<string, Frame>;
  handedness: Handedness;
}

const missing = (v: number | null | undefined) => v === null || v === undefined || Number.isNaN(v);

export function forward(
  q: JointValues, handedness: Handedness = "right", wristEnabled = false,
  calibration?: Calibration | null, root?: RootPose | null, ringMount?: RingMount | null,
): FKResult {
  // ringMount is HYPOTHETICAL (ring placement is UNDECIDED); no ring frame "R" without it.
  const s = calibration?.scale ?? 1.0;
  const segOverride = calibration?.segment_lengths ?? {};
  const L: (Vec3 | null)[] = new Array(21).fill(null);
  const frames: Record<string, Frame> = {};

  let Rpalm = I3();
  let palmOk = true;
  if (wristEnabled) {
    for (const r of SPEC.wrist.rotations) {
      const v = q[r.joint];
      if (missing(v)) { palmOk = false; break; }
      Rpalm = matmul(Rpalm, rot(r.axis, r.sign * (v as number)));
    }
  }
  L[0] = [0, 0, 0];
  frames["forearm"] = { R: I3(), p: [0, 0, 0] };
  if (palmOk) frames["palm"] = { R: Rpalm, p: [0, 0, 0] };

  if (palmOk) {
    for (const ch of SPEC.chains) {
      const lengths = segOverride[ch.name] ?? ch.links.map((l) => l.length);
      let R = matmul(Rpalm, basisFrom(ch.rest_y, ch.rest_z_hint));
      let p = matvec(Rpalm, ch.base_position.map((v) => s * v) as Vec3);
      L[ch.base_landmark] = p;
      frames[`${ch.name}.base`] = { R, p };
      for (let k = 0; k < ch.links.length; k++) {
        const lk = ch.links[k];
        let ok = true;
        for (const r of lk.rotations) {
          const v = q[r.joint];
          if (missing(v)) { ok = false; break; }
          R = matmul(R, rot(r.axis, r.sign * (v as number)));
        }
        if (!ok) break;
        frames[`${ch.name}.${k}`] = { R, p };
        p = add(p, matvec(R, [0, s * lengths[k], 0]));
        L[lk.landmark] = p;
      }
    }
  }
  if (ringMount) {
    const rk = `${ringMount.chain}.${ringMount.link}`;
    if (frames[rk]) {
      const ch = SPEC.chains.find((c) => c.name === ringMount.chain)!;
      const lengths = segOverride[ch.name] ?? ch.links.map((l) => l.length);
      const { R, p } = frames[rk];
      frames["R"] = { R, p: add(p, matvec(R, [0, s * lengths[ringMount.link] * ringMount.offset_fraction, 0])) };
    }
  }

  const Rroot = root?.quaternion_wxyz ? quatToMatrix(root.quaternion_wxyz) : I3();
  const troot = (root?.position ?? [0, 0, 0]) as Vec3;
  const M = handedness === "left" ? MIRROR_X : I3();
  const toWorld = (v: Vec3): Vec3 => add(matvec(Rroot, matvec(M, v)), troot);
  const out: FKResult = { landmarks: L.map((v) => (v ? toWorld(v) : null)), frames: {}, handedness };
  for (const [k, f] of Object.entries(frames)) {
    // Columns = anatomical (radial, distal, palmar) axes in world. Left hand: explicit reflection, det = -1.
    out.frames[k] = { R: matmul(Rroot, matmul(M, f.R)), p: toWorld(f.p) };
  }
  return out;
}

/** UI helper only: clamp to visualization bounds. Never use in evaluation. */
export function clampToVisualizationBounds(q: JointValues, limits: Record<string, [number, number]>): JointValues {
  const o: JointValues = {};
  for (const n of JOINT_NAMES) {
    const v = q[n];
    o[n] = missing(v) ? null : Math.min(Math.max(v as number, limits[n][0]), limits[n][1]);
  }
  return o;
}
