// Mirrors python/gesture_os/metrics.py exactly (see tests/metrics.test.ts).
import { FINGER_JOINTS, JOINT_NAMES, TIPS } from "./spec";
import { forward, Handedness, JointValues, Calibration, FKResult } from "./kinematics";
import { norm, sub, Vec3 } from "./math";
import type { PoseSequence } from "./schema";

const val = (v: number | null | undefined) => (v === null || v === undefined || Number.isNaN(v) ? null : v);

function mean(xs: (number | null)[]): [number | null, number] {
  const v = xs.filter((x): x is number => x !== null && !Number.isNaN(x));
  if (!v.length) return [null, 0];
  let s = 0;
  for (const x of v) s += x; // same summation order as Python sum()
  return [s / v.length, v.length];
}

export function landmarkErrors(a: FKResult, b: FKResult): (number | null)[] {
  const a0 = a.landmarks[0] as Vec3, b0 = b.landmarks[0] as Vec3;
  return a.landmarks.map((p, i) => {
    const q = b.landmarks[i];
    if (!p || !q) return null;
    return norm(sub(sub(p, a0), sub(q, b0)));
  });
}

export interface FrameMetrics {
  joint_mae_rad: number | null; n_joints: number; mpjpe_m: number | null; n_landmarks: number;
  fingertip_error_m: number | null; n_fingertips: number;
  per_joint_abs_err_rad: Record<string, number | null>; per_landmark_err_m: (number | null)[];
}

export function frameMetrics(ref: JointValues, pred: JointValues, handedness: Handedness = "right", wristEnabled = false,
  calibration?: Calibration, predCalibration?: Calibration): FrameMetrics {
  const joints = wristEnabled ? JOINT_NAMES : FINGER_JOINTS;
  const je: Record<string, number | null> = {};
  for (const j of joints) {
    const a = val(ref[j]), b = val(pred[j]);
    je[j] = a === null || b === null ? null : Math.abs(a - b);
  }
  const le = landmarkErrors(forward(ref, handedness, wristEnabled, calibration), forward(pred, handedness, wristEnabled, predCalibration ?? calibration));
  const [mae, nj] = mean(Object.values(je));
  const [mp, nl] = mean(le);
  const [ft, nt] = mean(TIPS.map((i) => le[i]));
  return { joint_mae_rad: mae, n_joints: nj, mpjpe_m: mp, n_landmarks: nl, fingertip_error_m: ft, n_fingertips: nt,
    per_joint_abs_err_rad: je, per_landmark_err_m: le };
}

export interface SequenceEvaluation {
  aggregate: { joint_mae_rad: number | null; n_joint_samples: number; mpjpe_m: number | null; n_landmark_samples: number;
    fingertip_error_m: number | null; n_fingertip_samples: number; frames: number; frames_excluded: number };
  data_kind: { reference: string; prediction: string };
  per_frame: ({ t_ns: number; excluded: true } | { t_ns: number; excluded: false; joint_mae_rad: number | null; mpjpe_m: number | null; fingertip_error_m: number | null })[];
}

export function evaluateSequences(ref: PoseSequence, pred: PoseSequence): SequenceEvaluation {
  if (ref.frames.length !== pred.frames.length) throw new Error("frame count mismatch");
  if (ref.handedness !== pred.handedness) throw new Error("handedness mismatch");
  const wrist = !!ref.wrist_enabled && !!pred.wrist_enabled;
  const je: number[] = [], le: number[] = [], te: number[] = [];
  const per_frame: SequenceEvaluation["per_frame"] = [];
  let excluded = 0;
  ref.frames.forEach((fr, i) => {
    const fp = pred.frames[i];
    if (fr.t_ns !== fp.t_ns) throw new Error(`timestamp mismatch ${fr.t_ns} != ${fp.t_ns}`);
    if (fr.tracking_valid === false || fp.tracking_valid === false) {
      excluded++; per_frame.push({ t_ns: fr.t_ns, excluded: true }); return;
    }
    const m = frameMetrics(fr.joints, fp.joints, ref.handedness, wrist, ref.calibration, pred.calibration);
    for (const v of Object.values(m.per_joint_abs_err_rad)) if (v !== null) je.push(v);
    for (const v of m.per_landmark_err_m) if (v !== null) le.push(v);
    for (const t of TIPS) { const v = m.per_landmark_err_m[t]; if (v !== null) te.push(v); }
    per_frame.push({ t_ns: fr.t_ns, excluded: false, joint_mae_rad: m.joint_mae_rad, mpjpe_m: m.mpjpe_m, fingertip_error_m: m.fingertip_error_m });
  });
  const [mae, nj] = mean(je), [mp, nl] = mean(le), [ft, nt] = mean(te);
  return { aggregate: { joint_mae_rad: mae, n_joint_samples: nj, mpjpe_m: mp, n_landmark_samples: nl, fingertip_error_m: ft,
      n_fingertip_samples: nt, frames: ref.frames.length, frames_excluded: excluded },
    data_kind: { reference: ref.provenance.kind, prediction: pred.provenance.kind }, per_frame };
}
