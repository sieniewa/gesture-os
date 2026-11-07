// Shared kinematic specification — the SAME file the Python reference loads.
import raw from "../../../spec/hand_model.json";

export type Axis = "x" | "y" | "z";
export interface RotationSpec { axis: Axis; joint: string; sign: number }
export interface LinkSpec { rotations: RotationSpec[]; length: number; landmark: number }
export interface ChainSpec {
  name: string; base_landmark: number; base_position: number[]; rest_y: number[]; rest_z_hint: number[]; links: LinkSpec[];
}
export interface JointSpec { name: string; index: number; lower: number; upper: number; group: string; optional: boolean }
export interface HandSpec {
  schema: string; model_id: string; model_version: string; status: string;
  units: { length: string; angle: string; time: string };
  frames: Record<string, string>;
  wrist: { rotations: RotationSpec[] };
  joints: JointSpec[];
  landmarks: { index: number; name: string }[];
  chains: ChainSpec[];
  skeleton_edges: [number, number][];
  fingertips: number[];
  ring_mount: { chain: string; link: number; offset_fraction: number };
  presets: Record<string, Record<string, number>>;
}

export const SPEC = raw as unknown as HandSpec;
if (SPEC.schema !== "gesture-os/hand-model@1") throw new Error("unsupported hand-model spec");

export const JOINT_NAMES = SPEC.joints.map((j) => j.name);
export const FINGER_JOINTS = SPEC.joints.filter((j) => !j.optional).map((j) => j.name);
export const WRIST_JOINTS = SPEC.joints.filter((j) => j.optional).map((j) => j.name);
export const LANDMARK_NAMES = SPEC.landmarks.map((l) => l.name);
export const TIPS = SPEC.fingertips;
export const LIMITS: Record<string, [number, number]> = Object.fromEntries(SPEC.joints.map((j) => [j.name, [j.lower, j.upper]]));
