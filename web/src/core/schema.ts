// Canonical data schemas — mirrors python/gesture_os/schema.py.
export const SEQ_SCHEMA = "gesture-os/pose-sequence@1";
export const CMP_SCHEMA = "gesture-os/pose-comparison@1";
export const UNITS = { length: "m", angle: "rad", time: "ns" } as const;
export type DataKind = "synthetic" | "real" | "simulated" | "interactive";
export type JointStatus = "measured" | "estimated" | "unavailable" | "ambiguous";
const KINDS: DataKind[] = ["synthetic", "real", "simulated", "interactive"];
const STATUSES: JointStatus[] = ["measured", "estimated", "unavailable", "ambiguous"];

export interface Provenance {
  kind: DataKind; source?: string; sensing_modality?: string; generator?: string; created?: string; notes?: string;
}
export interface PoseFrame {
  t_ns: number; joints: Record<string, number | null>; status?: Record<string, JointStatus>;
  uncertainty?: Record<string, number>; tracking_valid?: boolean;
  root?: { position?: number[]; quaternion_wxyz?: number[] } | null;
  landmarks?: (number[] | null)[] | null;
}
export interface PoseSequence {
  schema: typeof SEQ_SCHEMA; units: typeof UNITS; label?: string; handedness: "left" | "right";
  participant_id?: string; session_id?: string;
  joint_conventions?: { mcp_abd: string };
  wrist_enabled?: boolean; model?: Record<string, unknown>; calibration?: { scale?: number; segment_lengths?: Record<string, number[]> };
  provenance: Provenance; frames: PoseFrame[];
}
export interface PoseComparison { schema: typeof CMP_SCHEMA; units: typeof UNITS; label?: string; reference: PoseSequence; prediction: PoseSequence }

export class SchemaError extends Error {}

function checkUnits(u: unknown) {
  const x = u as Record<string, string> | undefined;
  if (x && (x.length !== "m" || x.angle !== "rad" || x.time !== "ns"))
    throw new SchemaError(`units must be m/rad/ns, got ${JSON.stringify(u)}`);
}

export const SIGNED_ABD = "signed_ulnar_positive";
/** Mirrors python gesture_os.conventions.sequence_convention: explicit field, else model < 0.5 -> legacy spread. */
export function sequenceConvention(d: any): string {
  const jc = d?.joint_conventions?.mcp_abd;
  if (jc) return jc;
  const [maj, min] = String(d?.model?.version ?? "0.5.0").split(".").map((x: string) => parseInt(x, 10));
  return maj === 0 && min < 5 ? "spread_away_from_middle" : SIGNED_ABD;
}

export function validateSequence(d: any, where = "sequence"): PoseSequence {
  if (d?.schema !== SEQ_SCHEMA) throw new SchemaError(`${where}: expected schema ${SEQ_SCHEMA}`);
  checkUnits(d.units);
  if (d.handedness !== "left" && d.handedness !== "right") throw new SchemaError(`${where}: handedness must be left|right`);
  if (!d.provenance || !KINDS.includes(d.provenance.kind)) throw new SchemaError(`${where}: provenance.kind must be one of ${KINDS.join(", ")}`);
  if (!Array.isArray(d.frames)) throw new SchemaError(`${where}: frames must be an array`);
  const conv = sequenceConvention(d);
  if (conv !== SIGNED_ABD)
    throw new SchemaError(`${where}: MCP abduction uses the "${conv}" convention (model ${d?.model?.version ?? "?"}). This lab expects "${SIGNED_ABD}" `
      + "(model >= 0.5.0). Convert explicitly with python: gesture_os.conventions.convert_sequence(). Values were not changed.");
  d.frames.forEach((f: any, i: number) => {
    if (typeof f?.t_ns !== "number" || typeof f?.joints !== "object") throw new SchemaError(`${where}: frame ${i} needs t_ns and joints`);
    for (const [k, v] of Object.entries(f.status ?? {}))
      if (!STATUSES.includes(v as JointStatus)) throw new SchemaError(`${where}: frame ${i} joint ${k} has invalid status ${v}`);
  });
  return d as PoseSequence;
}

export type Loaded = { kind: "sequence"; reference: PoseSequence; prediction?: undefined; label: string }
  | { kind: "comparison"; reference: PoseSequence; prediction: PoseSequence; label: string };

export function parseDataset(text: string): Loaded {
  let d: any;
  try { d = JSON.parse(text); } catch (e) { throw new SchemaError(`invalid JSON: ${(e as Error).message}`); }
  if (d?.schema === SEQ_SCHEMA) return { kind: "sequence", reference: validateSequence(d), label: d.label ?? "" };
  if (d?.schema === CMP_SCHEMA) {
    checkUnits(d.units);
    const reference = validateSequence(d.reference, "reference");
    const prediction = validateSequence(d.prediction, "prediction");
    if (reference.frames.length !== prediction.frames.length) throw new SchemaError("reference/prediction frame counts differ");
    if (reference.handedness !== prediction.handedness) throw new SchemaError("reference/prediction handedness differ");
    return { kind: "comparison", reference, prediction, label: d.label ?? "" };
  }
  throw new SchemaError(`unknown schema ${JSON.stringify(d?.schema)}`);
}

export function statusOf(f: PoseFrame, joint: string): JointStatus {
  const v = f.joints[joint];
  if (v === null || v === undefined) return "unavailable";
  return f.status?.[joint] ?? "measured";
}
