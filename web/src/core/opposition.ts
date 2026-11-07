// Port of python/gesture_os/opposition.py (definitions and caveats documented there).
// Parity: tests/opposition.test.ts against spec/fixtures/opposition_cases.json.
import params from "../../../spec/opposition.json";
import { HandSpec, SPEC, visBounds } from "./spec";
import { forward, Handedness, JointValues } from "./kinematics";
import { add, dot, norm, scale, sub, Vec3 } from "./math";

export const OPP_PARAMS = params as any;
export const CHAIN_LM: Record<string, number[]> = { thumb: [1, 2, 3, 4], index: [5, 6, 7, 8], middle: [9, 10, 11, 12], ring: [13, 14, 15, 16], pinky: [17, 18, 19, 20] };
const DISTAL_JOINT: Record<string, string> = { thumb: "thumb_ip_flex", index: "index_dip_flex", middle: "middle_dip_flex", ring: "ring_dip_flex", pinky: "pinky_dip_flex" };
const FD_H = 1e-6;
export const PINCH_FINGERS = ["index", "middle", "ring", "pinky"];

const angle = (a: Vec3, b: Vec3) => Math.acos(Math.max(-1, Math.min(1, dot(a, b) / (norm(a) * norm(b)))));

/** Minimum distance between segments [p1,q1] and [p2,q2] (Ericson, RTCD 5.1.9) — same branch logic as the numpy version. */
export function segmentDistance(p1: Vec3, q1: Vec3, p2: Vec3, q2: Vec3): number {
  const d1 = sub(q1, p1), d2 = sub(q2, p2), r = sub(p1, p2);
  const a = dot(d1, d1), e = dot(d2, d2), f = dot(d2, r), c = dot(d1, r), b = dot(d1, d2);
  const EPS = 1e-18, clamp01 = (x: number) => Math.min(Math.max(x, 0), 1);
  let s: number, t: number;
  if (a <= EPS && e <= EPS) { s = 0; t = 0; }                 // both segments are points
  else if (a <= EPS) { s = 0; t = clamp01(f / e); }          // first is a point
  else if (e <= EPS) { t = 0; s = clamp01(-c / a); }         // second is a point
  else {
    const denom = a * e - b * b;
    s = denom > EPS ? clamp01((b * f - c * e) / denom) : 0;
    t = (b * s + f) / e;
    if (t < 0) s = clamp01(-c / a);
    else if (t > 1) s = clamp01((b - c) / a);
    t = clamp01(t);
  }
  return norm(sub(add(p1, scale(d1, s)), add(p2, scale(d2, t))));
}

interface Pair { a1: number; b1: number; a2: number; b2: number; rsum: number; label: string }
const pairCache = new Map<string, Pair[]>();
export function capsulePairs(target: string): Pair[] {
  if (pairCache.has(target)) return pairCache.get(target)!;
  const cap = OPP_PARAMS.capsules;
  const segs: [string, number, number, number, number][] = [];
  for (const [ch, lm] of Object.entries(CHAIN_LM)) for (let k = 0; k < 3; k++) segs.push([ch, k, lm[k], lm[k + 1], cap.radius_m[ch][k]]);
  for (const [a, b] of cap.palm_edges as [number, number][]) segs.push(["palm", -1, a, b, cap.radius_m.palm]);
  const out: Pair[] = [];
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const A = segs[i], B = segs[j];
    if (![A[0], B[0]].some((g) => g === "thumb" || g === target)) continue;
    if ([A[2], A[3]].some((x) => x === B[2] || x === B[3])) continue;
    const isPalm = A[0] === "palm" || B[0] === "palm";
    if (isPalm && ((A[0] === "thumb" && A[1] === 0) || (B[0] === "thumb" && B[1] === 0))) continue;
    if (isPalm && [A, B].some((S) => S[0] !== "palm" && S[0] !== "thumb" && S[1] === 0)) continue;
    const key = (S: typeof A) => `${S[0]}:${S[1]}`;
    const pk = new Set([key(A), key(B)]);
    if (pk.size === 2 && pk.has("thumb:2") && pk.has(`${target}:2`)) continue;
    const lab = (S: typeof A) => `${S[0]}${S[1] >= 0 ? S[1] + 1 : ""}`;
    out.push({ a1: A[2], b1: A[3], a2: B[2], b2: B[3], rsum: A[4] + B[4], label: `${lab(A)}-${lab(B)}` });
  }
  pairCache.set(target, out);
  return out;
}

export function pinchJoints(spec: HandSpec, finger: string): string[] {
  return [...spec.joints.filter((j) => j.group === "thumb").map((j) => j.name), `${finger}_mcp_flex`, `${finger}_mcp_abd`, `${finger}_pip_flex`, `${finger}_dip_flex`];
}

export interface PinchMetrics {
  finger: string; tip_separation_m: number; pad_gap_m: number; pad_opposition_angle_rad: number; pad_facing_angle_rad: number;
  finger_total_flexion_rad: number; dip_minus_pip_rad: number; finger_abduction_abs_rad: number; thumb_min_palmar_z_m: number; max_penetration_m: number; max_penetration_pair: string | null;
  penetrating_pairs: string[]; min_limit_margin_fraction: number; limiting_joint: string; contact_sensitivity_mm_per_deg?: number;
  rubric: Record<string, boolean>; natural_provisional: boolean;
}

export function evaluatePinch(q: JointValues, finger: string, hand: Handedness = "right", spec: HandSpec = SPEC, sensitivity = true): PinchMetrics | null {
  const fk = (qq: JointValues) => forward(qq, hand, false, null, null, null, spec).landmarks;
  const L = fk(q);
  if (L.some((p) => p === null)) return null;                 // complete pose required; nothing is filled in
  const P = L as Vec3[];
  const f = OPP_PARAMS.pad.fraction_along_distal_segment;
  const pad = (chain: string): [Vec3, Vec3, number] => {
    const lm = CHAIN_LM[chain];
    const c = add(P[lm[2]], scale(sub(P[lm[3]], P[lm[2]]), f));
    const j = DISTAL_JOINT[chain];
    const Lp = fk({ ...q, [j]: (q[j] as number) + FD_H })[lm[3]]!, Lm = fk({ ...q, [j]: (q[j] as number) - FD_H })[lm[3]]!;
    const n = scale(sub(Lp, Lm), 1 / (2 * FD_H));
    return [c, scale(n, 1 / norm(n)), OPP_PARAMS.pad.radius_m[chain]];
  };
  const [ct, nt, rt] = pad("thumb"), [cf, nf, rf] = pad(finger);
  const gap = norm(sub(cf, ct)) - (rt + rf);
  const opp = angle(nt, scale(nf, -1));
  const facing = Math.max(angle(nt, sub(cf, ct)), angle(nf, sub(ct, cf)));
  const qv = (j: string) => q[j] as number;
  const total = qv(`${finger}_mcp_flex`) + qv(`${finger}_pip_flex`) + qv(`${finger}_dip_flex`);
  const hook = qv(`${finger}_dip_flex`) - qv(`${finger}_pip_flex`);
  const abd = Math.abs(qv(`${finger}_mcp_abd`));
  const thumbZ = Math.min(P[3][2], P[4][2]);
  const rub = OPP_PARAMS.rubric;
  let maxPen = -Infinity, maxLab = "";
  const penetrating: string[] = [];
  for (const pr of capsulePairs(finger)) {
    const pen = pr.rsum - segmentDistance(P[pr.a1], P[pr.b1], P[pr.a2], P[pr.b2]);
    if (pen > maxPen) { maxPen = pen; maxLab = pr.label; }
    if (pen > rub.penetration_max_m) penetrating.push(pr.label);
  }
  const mp = Math.max(0, maxPen);
  const vb = visBounds(spec);
  let limJ = "", limM = Infinity;
  for (const j of pinchJoints(spec, finger)) {
    const m = Math.min(qv(j) - vb[j][0], vb[j][1] - qv(j)) / (vb[j][1] - vb[j][0]);
    if (m < limM) { limM = m; limJ = j; }
  }
  const out: PinchMetrics = {
    finger, tip_separation_m: norm(sub(P[4], P[CHAIN_LM[finger][3]])), pad_gap_m: gap, pad_opposition_angle_rad: opp, pad_facing_angle_rad: facing,
    finger_total_flexion_rad: total, dip_minus_pip_rad: hook, finger_abduction_abs_rad: abd, thumb_min_palmar_z_m: thumbZ, max_penetration_m: mp, max_penetration_pair: mp > 0 ? maxLab : null,
    penetrating_pairs: penetrating, min_limit_margin_fraction: limM, limiting_joint: limJ,
    rubric: {}, natural_provisional: false,
  };
  if (sensitivity) {
    const js = pinchJoints(spec, finger);
    const lm = CHAIN_LM[finger];
    const rel = (Q: (Vec3 | null)[]) => sub(add(Q[lm[2]]!, scale(sub(Q[lm[3]]!, Q[lm[2]]!), f)), add(Q[3]!, scale(sub(Q[4]!, Q[3]!), f)));
    let tot = 0;
    for (const j of js) {
      const g = norm(sub(rel(fk({ ...q, [j]: qv(j) + FD_H })), rel(fk({ ...q, [j]: qv(j) - FD_H })))) / (2 * FD_H);
      tot += (g * 1000 * Math.PI / 180) ** 2;
    }
    out.contact_sensitivity_mm_per_deg = Math.sqrt(tot / js.length);
  }
  out.rubric = {
    pad_contact: Math.abs(gap) <= rub.pad_gap_abs_max_m,
    pads_opposed: opp <= rub.pad_opposition_angle_max_rad,
    pads_facing: facing <= rub.pad_facing_angle_max_rad,
    no_hook: hook <= rub.dip_minus_pip_max_rad && total <= rub.finger_total_flexion_max_rad,
    no_self_intersection: mp <= rub.penetration_max_m,
    within_limit_margin: limM >= rub.limit_margin_min_fraction,
    moderate_finger_abduction: abd <= rub.finger_abduction_abs_max_rad,
    thumb_palmar: thumbZ >= rub.thumb_palmar_min_z_m,
  };
  out.natural_provisional = Object.values(out.rubric).every(Boolean);
  return out;
}

/** Pad centre and unit normal for drawing (same definitions as evaluatePinch); null for an incomplete pose. */
export function padGeometry(q: JointValues, chain: string, hand: Handedness = "right", spec: HandSpec = SPEC): { c: Vec3; n: Vec3 } | null {
  const fk = (qq: JointValues) => forward(qq, hand, false, null, null, null, spec).landmarks;
  const L = fk(q), lm = CHAIN_LM[chain];
  if (lm.some((i) => !L[i])) return null;
  const f = OPP_PARAMS.pad.fraction_along_distal_segment;
  const c = add(L[lm[2]]!, scale(sub(L[lm[3]]!, L[lm[2]]!), f));
  const j = DISTAL_JOINT[chain];
  const n = sub(fk({ ...q, [j]: (q[j] as number) + FD_H })[lm[3]]!, fk({ ...q, [j]: (q[j] as number) - FD_H })[lm[3]]!);
  return { c, n: scale(n, 1 / norm(n)) };
}
