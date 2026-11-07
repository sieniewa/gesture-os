import { SPEC, JOINT_NAMES, LANDMARK_NAMES } from "./spec";
import { SEQ_SCHEMA, UNITS, PoseSequence } from "./schema";
import type { FKResult, Handedness, JointValues } from "./kinematics";

export function poseToSequence(q: JointValues, handedness: Handedness, wristEnabled: boolean): PoseSequence {
  const joints: Record<string, number | null> = {};
  for (const n of JOINT_NAMES) if (wristEnabled || !n.startsWith("wrist")) joints[n] = q[n] ?? null;
  return {
    schema: SEQ_SCHEMA, units: UNITS, label: "Hand Lab manual pose", handedness, wrist_enabled: wristEnabled,
    model: { id: SPEC.model_id, version: SPEC.model_version }, joint_conventions: { mcp_abd: "signed_ulnar_positive" }, calibration: { scale: 1.0 },
    provenance: { kind: "interactive", source: "Gesture OS Hand Lab (browser)", created: new Date().toISOString(),
      notes: "Manually set joint angles; not a measurement." },
    frames: [{ t_ns: 0, joints, tracking_valid: true }],
  };
}

export function landmarksExport(fk: FKResult) {
  return {
    schema: "gesture-os/landmarks@1", units: UNITS, handedness: fk.handedness,
    model: { id: SPEC.model_id, version: SPEC.model_version }, frame: "world (wrist-origin palm frame, no root pose)",
    landmarks: fk.landmarks.map((p, i) => ({ index: i, name: LANDMARK_NAMES[i], position_m: p, valid: p !== null })),
  };
}
