// Port of python/gesture_os/metrics.py — definitions documented there. Parity: tests/metrics.test.ts.
//   legacy  "gos-handlab-legacy-v0"   : pooled, 21 landmarks incl. wrist, tracking-invalid frames excluded
//   v1      "gos-bench-1-proposed-v1" : PROPOSED (approval pending) — landmarks 1..20, frame -> session means,
//                                       PCK / AUC / coverage / per-finger / PA-MPJPE (diagnostic) / opposition
import { FINGER_JOINTS, JOINT_NAMES, TIPS, SPEC } from "./spec";
import { forward, Handedness, JointValues, Calibration, FKResult } from "./kinematics";
import { norm, sub, Vec3 } from "./math";
import type { PoseSequence } from "./schema";

export const LEGACY_V0 = "gos-handlab-legacy-v0";
export const BENCH_V1 = "gos-bench-1-v1";
export const V1_STATUS = "APPROVED (M1 review 2026-11-07); PCK/PCK-AUC diagnostic only, no acceptance thresholds";
const MM = 1000;
const mm = (v: number | null) => (v === null ? null : v * MM);
export const TIP_NAMES = ["thumb", "index", "middle", "ring", "pinky"];
export const PCK_THRESHOLDS_MM = [5, 10, 20, 25];
export const AUC_MAX_MM = 50;
const NON_WRIST = Array.from({ length: 20 }, (_, i) => i + 1);
export const NOT_IMPLEMENTED = ["temporal_jitter", "latency", "finger_identification_accuracy", "cross_session_degradation", "uncertainty_calibration"];

const val = (v: number | null | undefined) => (v === null || v === undefined || Number.isNaN(v) ? null : v);

function mean(xs: (number | null)[]): [number | null, number] {
  const v = xs.filter((x): x is number => x !== null && !Number.isNaN(x));
  if (!v.length) return [null, 0];
  let s = 0;
  for (const x of v) s += x;
  return [s / v.length, v.length];
}
const m0 = (xs: (number | null)[]) => mean(xs)[0];

export function percentile(xs: number[], q: number): number | null {
  const v = [...xs].sort((a, b) => a - b);
  if (!v.length) return null;
  const pos = ((v.length - 1) * q) / 100;
  const lo = Math.floor(pos), hi = Math.min(lo + 1, v.length - 1);
  return v[lo] + (v[hi] - v[lo]) * (pos - lo);
}

export function pckAuc(errorsM: number[], denom: number, maxMm = AUC_MAX_MM): number | null {
  if (denom === 0) return null;
  const mm = errorsM.map((e) => e * 1000);
  const ys: number[] = [];
  for (let t = 0; t <= maxMm; t++) ys.push(mm.filter((e) => e <= t).length / denom);
  let s = 0;
  for (let i = 0; i < maxMm; i++) s += (ys[i] + ys[i + 1]) / 2;
  return s / maxMm;
}

// --- Procrustes (similarity) via Horn's quaternion method -------------------------------------
function jacobiMaxEigvec(A: number[][]): number[] {
  const n = A.length;
  const a = A.map((r) => [...r]);
  const V: number[][] = Array.from({ length: n }, (_, i) => Array.from({ length: n }, (_, j) => (i === j ? 1 : 0)));
  for (let sweep = 0; sweep < 100; sweep++) {
    let off = 0;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) off += a[i][j] * a[i][j];
    if (off < 1e-30) break;
    for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) {
      if (Math.abs(a[p][q]) < 1e-300) continue;
      const theta = (a[q][q] - a[p][p]) / (2 * a[p][q]);
      const t = Math.sign(theta || 1) / (Math.abs(theta) + Math.sqrt(theta * theta + 1));
      const c = 1 / Math.sqrt(t * t + 1), s = t * c;
      for (let k = 0; k < n; k++) { const akp = a[k][p], akq = a[k][q]; a[k][p] = c * akp - s * akq; a[k][q] = s * akp + c * akq; }
      for (let k = 0; k < n; k++) { const apk = a[p][k], aqk = a[q][k]; a[p][k] = c * apk - s * aqk; a[q][k] = s * apk + c * aqk; }
      for (let k = 0; k < n; k++) { const vkp = V[k][p], vkq = V[k][q]; V[k][p] = c * vkp - s * vkq; V[k][q] = s * vkp + c * vkq; }
    }
  }
  let best = 0;
  for (let i = 1; i < n; i++) if (a[i][i] > a[best][best]) best = i;
  return V.map((r) => r[best]);
}

/** Least-squares alignment of src onto dst. scale=true: similarity; false: rigid (rotation + translation).
 *  null with < 3 points or degenerate spread. */
export function procrustesAlign(src: Vec3[], dst: Vec3[], scale = true): Vec3[] | null {
  const n = src.length;
  if (n < 3) return null;
  const mu = (P: Vec3[]): Vec3 => { const s: Vec3 = [0, 0, 0]; for (const p of P) { s[0] += p[0]; s[1] += p[1]; s[2] += p[2]; } return [s[0] / n, s[1] / n, s[2] / n]; };
  const ms = mu(src), md = mu(dst);
  const a = src.map((p) => sub(p, ms)), b = dst.map((p) => sub(p, md));
  let varA = 0;
  for (const p of a) varA += p[0] * p[0] + p[1] * p[1] + p[2] * p[2];
  if (varA < 1e-18) return null;
  const S = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  for (let k = 0; k < n; k++) for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) S[i][j] += a[k][i] * b[k][j];
  const [[Sxx, Sxy, Sxz], [Syx, Syy, Syz], [Szx, Szy, Szz]] = S;
  const N = [
    [Sxx + Syy + Szz, Syz - Szy, Szx - Sxz, Sxy - Syx],
    [Syz - Szy, Sxx - Syy - Szz, Sxy + Syx, Szx + Sxz],
    [Szx - Sxz, Sxy + Syx, -Sxx + Syy - Szz, Syz + Szy],
    [Sxy - Syx, Szx + Sxz, Syz + Szy, -Sxx - Syy + Szz],
  ];
  const [w, x, y, z] = jacobiMaxEigvec(N);
  const R = [
    [w * w + x * x - y * y - z * z, 2 * (x * y - w * z), 2 * (x * z + w * y)],
    [2 * (x * y + w * z), w * w - x * x + y * y - z * z, 2 * (y * z - w * x)],
    [2 * (x * z - w * y), 2 * (y * z + w * x), w * w - x * x - y * y + z * z],
  ];
  const rot = (p: Vec3): Vec3 => [R[0][0] * p[0] + R[0][1] * p[1] + R[0][2] * p[2], R[1][0] * p[0] + R[1][1] * p[1] + R[1][2] * p[2], R[2][0] * p[0] + R[2][1] * p[1] + R[2][2] * p[2]];
  let num = 0;
  const ra = a.map(rot);
  for (let k = 0; k < n; k++) num += b[k][0] * ra[k][0] + b[k][1] * ra[k][1] + b[k][2] * ra[k][2];
  const s = scale ? num / varA : 1;
  return ra.map((p) => [s * p[0] + md[0], s * p[1] + md[1], s * p[2] + md[2]] as Vec3);
}

// --- per frame ---------------------------------------------------------------------------------
export function landmarkErrors(a: FKResult, b: FKResult): (number | null)[] {
  const a0 = a.landmarks[0], b0 = b.landmarks[0];
  if (!a0 || !b0) return a.landmarks.map(() => null);
  return a.landmarks.map((p, i) => {
    const q = b.landmarks[i];
    if (!p || !q) return null;
    return norm(sub(sub(p, a0), sub(q, b0)));
  });
}

function alignedFrame(fr: FKResult, fp: FKResult, scale: boolean): number | null {
  const common: number[] = [];
  for (let i = 0; i < 21; i++) if (fr.landmarks[i] && fp.landmarks[i]) common.push(i);
  const aligned = procrustesAlign(common.map((i) => fp.landmarks[i]!), common.map((i) => fr.landmarks[i]!), scale);
  if (!aligned) return null;
  const errs: number[] = [];
  common.forEach((i, k) => { if (i !== 0) errs.push(norm(sub(aligned[k], fr.landmarks[i]!))); });
  return m0(errs);
}

function thumbOpposition(fr: FKResult, fp: FKResult): Record<string, number | null> {
  const out: Record<string, number | null> = {};
  TIP_NAMES.slice(1).forEach((name, k) => {
    const t = TIPS[k + 1];
    const [r4, rt, p4, pt] = [fr.landmarks[4], fr.landmarks[t], fp.landmarks[4], fp.landmarks[t]];
    out[name] = r4 && rt && p4 && pt ? Math.abs(norm(sub(p4, pt)) - norm(sub(r4, rt))) : null;
  });
  return out;
}

export interface FrameMetrics {
  joint_mae_rad: number | null; n_joints: number; mpjpe_m: number | null; n_landmarks: number;
  fingertip_error_m: number | null; n_fingertips: number;
  per_joint_abs_err_rad: Record<string, number | null>; per_landmark_err_m: (number | null)[];
  v1: { mpjpe_root_relative_mm: number | null; n_pairs: number; mpjpe_rigid_aligned_mm: number | null; pa_mpjpe_similarity_mm: number | null;
    per_finger_tip_err_mm: Record<string, number | null>; thumb_opposition_err_mm: Record<string, number | null> };
}

export function frameMetrics(ref: JointValues, pred: JointValues, handedness: Handedness = "right", wristEnabled = false,
  calibration?: Calibration, predCalibration?: Calibration): FrameMetrics {
  const joints = wristEnabled ? JOINT_NAMES : FINGER_JOINTS;
  const je: Record<string, number | null> = {};
  for (const j of joints) {
    const a = val(ref[j]), b = val(pred[j]);
    je[j] = a === null || b === null ? null : Math.abs(a - b);
  }
  const fr = forward(ref, handedness, wristEnabled, calibration);
  const fp = forward(pred, handedness, wristEnabled, predCalibration ?? calibration);
  const le = landmarkErrors(fr, fp);
  const [mae, nj] = mean(Object.values(je));
  const [mp, nl] = mean(le);
  const [ft, nt] = mean(TIPS.map((i) => le[i]));
  const [v1, nv1] = mean(NON_WRIST.map((i) => le[i]));
  return { joint_mae_rad: mae, n_joints: nj, mpjpe_m: mp, n_landmarks: nl, fingertip_error_m: ft, n_fingertips: nt,
    per_joint_abs_err_rad: je, per_landmark_err_m: le,
    v1: { mpjpe_root_relative_mm: mm(v1), n_pairs: nv1,
      mpjpe_rigid_aligned_mm: mm(alignedFrame(fr, fp, false)), pa_mpjpe_similarity_mm: mm(alignedFrame(fr, fp, true)),
      per_finger_tip_err_mm: Object.fromEntries(TIP_NAMES.map((n, k) => [n, mm(le[TIPS[k]])])),
      thumb_opposition_err_mm: Object.fromEntries(Object.entries(thumbOpposition(fr, fp)).map(([k, v]) => [k, mm(v)])) } };
}

// --- per session -------------------------------------------------------------------------------
export interface V1Session {
  status: string; mpjpe_root_relative_mm: number | null; mpjpe_root_relative_pooled_mm: number | null;
  mpjpe_root_relative_median_mm: number | null; mpjpe_root_relative_p95_mm: number | null;
  mpjpe_rigid_aligned_mm: number | null; pa_mpjpe_similarity_mm: number | null;
  pck_conditional: Record<string, number | null>; pck_end_to_end: Record<string, number | null>;
  pck_auc_conditional: number | null; pck_auc_end_to_end: number | null;
  coverage_landmarks: number | null; coverage_joints: number | null;
  fingertip_error_mm: number | null; fingertip_error_per_finger_mm: Record<string, number | null>;
  joint_mae_rad: number | null; joint_mae_per_joint_rad: Record<string, number | null>;
  bone_length_std_max_mm: number | null;
  thumb_opposition_err_mm: Record<string, number | null>;
  counts: { frames: number; frames_ref_valid: number; frames_scored: number; landmark_pairs: number; reference_landmarks: number; joint_pairs: number; reference_joints: number };
  not_implemented: string[];
}
export type PerFrameRow = { t_ns: number; excluded: boolean; joint_mae_rad?: number | null; mpjpe_m?: number | null; fingertip_error_m?: number | null;
  v1_excluded: boolean; v1_mpjpe_root_relative_mm?: number | null; v1_n_pairs?: number; v1_n_ref?: number };
export interface SequenceEvaluation {
  metric_versions: { legacy: string; v1: string };
  aggregate: { joint_mae_rad: number | null; n_joint_samples: number; mpjpe_m: number | null; n_landmark_samples: number;
    fingertip_error_m: number | null; n_fingertip_samples: number; frames: number; frames_excluded: number };
  v1: V1Session;
  data_kind: { reference: string; prediction: string };
  per_frame: PerFrameRow[];
}

function popStd(xs: number[]): number {
  const mu = xs.reduce((s, x) => s + x, 0) / xs.length;
  return Math.sqrt(xs.reduce((s, x) => s + (x - mu) * (x - mu), 0) / xs.length);
}

export function evaluateSequences(ref: PoseSequence, pred: PoseSequence): SequenceEvaluation {
  if (ref.frames.length !== pred.frames.length) throw new Error("frame count mismatch");
  if (ref.handedness !== pred.handedness) throw new Error("handedness mismatch");
  const rid = (ref.model as any)?.id, pid = (pred.model as any)?.id;
  if (rid && pid && rid !== pid) throw new Error(`incompatible model/frame definitions: ${rid} vs ${pid}`);
  const wrist = !!ref.wrist_enabled && !!pred.wrist_enabled;
  const joints = wrist ? JOINT_NAMES : FINGER_JOINTS;
  const hand = ref.handedness;
  const je: number[] = [], le: number[] = [], te: number[] = [];
  const pairs: number[] = [], frameMeans: number[] = [], paMeans: number[] = [], rigidMeans: number[] = [];
  const tipPairs: Record<string, number[]> = Object.fromEntries(TIP_NAMES.map((n) => [n, []]));
  const opp: Record<string, number[]> = Object.fromEntries(TIP_NAMES.slice(1).map((n) => [n, []]));
  const jointPairs: Record<string, number[]> = Object.fromEntries(joints.map((j) => [j, []]));
  const bone = new Map<string, number[]>();
  let nRefLm = 0, nRefJoint = 0, nJointPairs = 0, framesRefValid = 0, excluded = 0;
  const per_frame: PerFrameRow[] = [];

  ref.frames.forEach((fr_, idx) => {
    const fp_ = pred.frames[idx];
    if (fr_.t_ns !== fp_.t_ns) throw new Error(`timestamp mismatch ${fr_.t_ns} != ${fp_.t_ns}`);
    const row: PerFrameRow = { t_ns: fr_.t_ns, excluded: true, v1_excluded: true };
    const fr = forward(fr_.joints, hand, wrist, ref.calibration);
    const fp = forward(fp_.joints, hand, wrist, pred.calibration ?? ref.calibration);
    const rTrack = fr_.tracking_valid !== false, pTrack = fp_.tracking_valid !== false;

    if (rTrack && pTrack) {
      const m = frameMetrics(fr_.joints, fp_.joints, hand, wrist, ref.calibration, pred.calibration);
      for (const v of Object.values(m.per_joint_abs_err_rad)) if (v !== null) je.push(v);
      for (const v of m.per_landmark_err_m) if (v !== null) le.push(v);
      for (const t of TIPS) { const v = m.per_landmark_err_m[t]; if (v !== null) te.push(v); }
      Object.assign(row, { excluded: false, joint_mae_rad: m.joint_mae_rad, mpjpe_m: m.mpjpe_m, fingertip_error_m: m.fingertip_error_m });
    } else excluded++;

    if (!rTrack || !fr.landmarks[0]) { per_frame.push(row); return; }
    framesRefValid++;
    const refLm = NON_WRIST.filter((i) => fr.landmarks[i]);
    nRefLm += refLm.length;
    const predOk = pTrack && !!fp.landmarks[0];
    const refJoints = joints.filter((j) => val(fr_.joints[j]) !== null);
    nRefJoint += refJoints.length;
    const fpairs: number[] = [];
    if (predOk) {
      const errs = landmarkErrors(fr, fp);
      for (const i of refLm) {
        if (fp.landmarks[i]) {
          const e = errs[i] as number;
          fpairs.push(e);
          const k = TIPS.indexOf(i);
          if (k >= 0) tipPairs[TIP_NAMES[k]].push(e);
        }
      }
      for (const j of refJoints) {
        const b = val(fp_.joints[j]);
        if (b !== null) { jointPairs[j].push(Math.abs((fr_.joints[j] as number) - b)); nJointPairs++; }
      }
      const pa = alignedFrame(fr, fp, true);
      if (pa !== null) paMeans.push(pa);
      const rg = alignedFrame(fr, fp, false);
      if (rg !== null) rigidMeans.push(rg);
      for (const [n, v] of Object.entries(thumbOpposition(fr, fp))) if (v !== null) opp[n].push(v);
      for (const [a, b] of SPEC.skeleton_edges) {
        const pa_ = fp.landmarks[a], pb = fp.landmarks[b];
        if (pa_ && pb) { const key = `${a}-${b}`; if (!bone.has(key)) bone.set(key, []); bone.get(key)!.push(norm(sub(pa_, pb))); }
      }
    }
    pairs.push(...fpairs);
    const fm = m0(fpairs);
    if (fm !== null) frameMeans.push(fm);
    Object.assign(row, { v1_excluded: false, v1_mpjpe_root_relative_mm: mm(fm), v1_n_pairs: fpairs.length, v1_n_ref: refLm.length });
    per_frame.push(row);
  });

  const [mae, nj] = mean(je), [mp, nl] = mean(le), [ft, nt] = mean(te);
  const allJoint = joints.flatMap((j) => jointPairs[j]);
  const tipAll = TIP_NAMES.flatMap((n) => tipPairs[n]);
  const stds = [...bone.values()].filter((v) => v.length > 1).map(popStd);
  const count = (t: number) => pairs.filter((e) => e * 1000 <= t).length;
  const v1: V1Session = {
    status: V1_STATUS,
    mpjpe_root_relative_mm: mm(m0(frameMeans)), mpjpe_root_relative_pooled_mm: mm(m0(pairs)),
    mpjpe_root_relative_median_mm: mm(percentile(pairs, 50)), mpjpe_root_relative_p95_mm: mm(percentile(pairs, 95)),
    mpjpe_rigid_aligned_mm: mm(m0(rigidMeans)), pa_mpjpe_similarity_mm: mm(m0(paMeans)),
    pck_conditional: Object.fromEntries(PCK_THRESHOLDS_MM.map((t) => [String(t), pairs.length ? count(t) / pairs.length : null])),
    pck_end_to_end: Object.fromEntries(PCK_THRESHOLDS_MM.map((t) => [String(t), nRefLm ? count(t) / nRefLm : null])),
    pck_auc_conditional: pckAuc(pairs, pairs.length), pck_auc_end_to_end: pckAuc(pairs, nRefLm),
    coverage_landmarks: nRefLm ? pairs.length / nRefLm : null, coverage_joints: nRefJoint ? nJointPairs / nRefJoint : null,
    fingertip_error_mm: mm(m0(tipAll)), fingertip_error_per_finger_mm: Object.fromEntries(TIP_NAMES.map((n) => [n, mm(m0(tipPairs[n]))])),
    joint_mae_rad: m0(allJoint), joint_mae_per_joint_rad: Object.fromEntries(joints.map((j) => [j, m0(jointPairs[j])])),
    bone_length_std_max_mm: stds.length ? Math.max(...stds) * MM : null,
    thumb_opposition_err_mm: Object.fromEntries(TIP_NAMES.slice(1).map((n) => [n, mm(m0(opp[n]))])),
    counts: { frames: ref.frames.length, frames_ref_valid: framesRefValid, frames_scored: frameMeans.length, landmark_pairs: pairs.length,
      reference_landmarks: nRefLm, joint_pairs: nJointPairs, reference_joints: nRefJoint },
    not_implemented: NOT_IMPLEMENTED,
  };
  return {
    metric_versions: { legacy: LEGACY_V0, v1: BENCH_V1 },
    aggregate: { joint_mae_rad: mae, n_joint_samples: nj, mpjpe_m: mp, n_landmark_samples: nl, fingertip_error_m: ft,
      n_fingertip_samples: nt, frames: ref.frames.length, frames_excluded: excluded },
    v1, data_kind: { reference: ref.provenance.kind, prediction: pred.provenance.kind }, per_frame,
  };
}
