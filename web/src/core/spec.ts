// Shared kinematic specification — the SAME file the Python reference loads.
import raw from "../../../spec/hand_model.json";

export type Axis = "x" | "y" | "z";
/** Canonical {axis, joint, sign} or general {axis, terms, offset}: angle = offset + Σ coef·q (experimental variants). */
export interface RotationSpec { axis: Axis; joint?: string; sign?: number; terms?: { joint: string; coef: number }[]; offset?: number }
export interface LinkSpec { rotations: RotationSpec[]; length: number; landmark: number }
export interface ChainSpec {
  name: string; base_landmark: number; base_position: number[]; rest_y: number[]; rest_z_hint: number[]; links: LinkSpec[];
}
export interface JointSpec {
  name: string; legacy_id: string; index: number; group: string; optional: boolean;
  experimental?: boolean;
  visualization_bounds: [number, number];          // legacy UI slider limits, NOT anatomical ROM
  anatomical_bounds: [number, number] | null;      // UNDECIDED -> null; never substituted
}
export interface RingMount { chain: string; link: number; offset_fraction: number }
export interface HandSpec {
  schema: string; model_id: string; model_version: string; status: string;
  units: { length: string; angle: string; time: string };
  frames: Record<string, string>;
  wrist: { rotations: RotationSpec[]; status: string };
  joints: JointSpec[];
  landmarks: { index: number; name: string }[];
  chains: ChainSpec[];
  skeleton_edges: [number, number][];
  fingertips: number[];
  ring: { frame_id: string; status: string; wearing_finger: string | null; note: string };
  handedness: { canonical: string; note: string };
  geometry_source: Record<string, string>;
  bounds_policy: Record<string, string>;
  presets: Record<string, Record<string, number>>;
  variant?: { variant_id: string; label: string; status: string; description?: string; parameters?: Record<string, number> };
}
export interface VariantOverlay {
  schema: string; variant_id: string; label: string; status: string; description?: string; parameters?: Record<string, number>;
  add_joints?: Omit<JointSpec, "index">[]; chain_overrides?: Record<string, Partial<ChainSpec>>;
  preset_overrides?: Record<string, Record<string, number>>;
}

export const SPEC = raw as unknown as HandSpec;
if (SPEC.schema !== "gesture-os/hand-model@1") throw new Error("unsupported hand-model spec");

export const JOINT_NAMES = SPEC.joints.map((j) => j.name);
export const FINGER_JOINTS = SPEC.joints.filter((j) => !j.optional).map((j) => j.name);
export const WRIST_JOINTS = SPEC.joints.filter((j) => j.optional).map((j) => j.name);
export const LANDMARK_NAMES = SPEC.landmarks.map((l) => l.name);
export const TIPS = SPEC.fingertips;
/** Visualization (UI slider) bounds only. Not anatomical range of motion; never used in evaluation. */
export const VIS_BOUNDS: Record<string, [number, number]> = Object.fromEntries(SPEC.joints.map((j) => [j.name, j.visualization_bounds]));
export const LEGACY_IDS: Record<string, string> = Object.fromEntries(SPEC.joints.map((j) => [j.name, j.legacy_id]));

/** Merge rule mirrored from python/gesture_os/spec.py:apply_variant. Canonical joint indices never change. */
export function applyVariant(base: HandSpec, ov: VariantOverlay): HandSpec {
  if (ov.schema !== "gesture-os/hand-model-variant@1") throw new Error(`unsupported variant schema ${ov.schema}`);
  const raw: HandSpec = JSON.parse(JSON.stringify(base));
  const n = raw.joints.length;
  (ov.add_joints ?? []).forEach((j, k) => raw.joints.push({ ...(j as JointSpec), index: n + k }));
  for (const ch of raw.chains) Object.assign(ch, JSON.parse(JSON.stringify(ov.chain_overrides?.[ch.name] ?? {})));
  for (const [pname, q] of Object.entries(raw.presets)) {
    for (const j of ov.add_joints ?? []) if (!(j.name in q)) q[j.name] = 0;
    Object.assign(q, ov.preset_overrides?.[pname] ?? {});
  }
  raw.variant = { variant_id: ov.variant_id, label: ov.label, status: ov.status, description: ov.description, parameters: ov.parameters };
  return raw;
}

const variantModules = import.meta.glob("../../../spec/variants/*.json", { eager: true, import: "default" }) as Record<string, VariantOverlay>;
/** Experimental model variants (spec/variants/*.json), keyed by variant_id. */
export const VARIANTS: Record<string, VariantOverlay> = Object.fromEntries(Object.values(variantModules).map((v) => [v.variant_id, v]));
export const visBounds = (spec: HandSpec): Record<string, [number, number]> => Object.fromEntries(spec.joints.map((j) => [j.name, j.visualization_bounds]));
