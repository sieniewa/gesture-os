// Port of python/gesture_os/opposition.py revision 3 (evaluation only; the solver stays in Python).
// Definitions: docs/opposition-spec.md + spec/opposition.json. "passes_provisional_checks" is NOT a validated natural pinch.
// Parity: tests/variants.test.ts against spec/fixtures/opposition_cases.json.
import params from "../../../spec/opposition.json";
import { HandSpec, SPEC, visBounds } from "./spec";
import { forward, Handedness, JointValues } from "./kinematics";
import { add, basisFrom, cross, dot, norm, scale, sub, Vec3 } from "./math";

export const OPP_PARAMS = params as any;
export const CHAIN_LM: Record<string, number[]> = { thumb: [1, 2, 3, 4], index: [5, 6, 7, 8], middle: [9, 10, 11, 12], ring: [13, 14, 15, 16], pinky: [17, 18, 19, 20] };
const LONG = ["index", "middle", "ring", "pinky"];
const DISTAL_JOINT: Record<string, string> = { thumb: "thumb_ip_flex", index: "index_dip_flex", middle: "middle_dip_flex", ring: "ring_dip_flex", pinky: "pinky_dip_flex" };
const FD_H = 1e-6;
export const PINCH_FINGERS = LONG;
export type PinchType = "pulp" | "tip" | "lateral";
export type Relax = "R0" | "R1" | "R2";

const angle = (a: Vec3, b: Vec3) => Math.acos(Math.max(-1, Math.min(1, dot(a, b) / (norm(a) * norm(b)))));
const unit = (v: Vec3) => scale(v, 1 / norm(v));

export function segmentDistance(p1: Vec3, q1: Vec3, p2: Vec3, q2: Vec3): number {
  const d1 = sub(q1, p1), d2 = sub(q2, p2), r = sub(p1, p2);
  const a = dot(d1, d1), e = dot(d2, d2), f = dot(d2, r), c = dot(d1, r), b = dot(d1, d2);
  const EPS = 1e-18, clamp01 = (x: number) => Math.min(Math.max(x, 0), 1);
  let s: number, t: number;
  if (a <= EPS && e <= EPS) { s = 0; t = 0; }
  else if (a <= EPS) { s = 0; t = clamp01(f / e); }
  else if (e <= EPS) { t = 0; s = clamp01(-c / a); }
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
export const movingChains = (finger: string, relax: Relax): string[] => (relax === "R0" ? ["thumb", finger] : ["thumb", ...LONG]);

export function capsulePairs(target: string, pinchType: PinchType = "pulp", moving: string[] = ["thumb", target]): Pair[] {
  const key = `${target}|${pinchType}|${[...new Set(moving)].sort().join(",")}`;
  if (pairCache.has(key)) return pairCache.get(key)!;
  const cap = OPP_PARAMS.capsules;
  const mov = new Set([...moving, "thumb", target]);
  type Seg = [string, number, number, number, number];
  const segs: Seg[] = [];
  for (const [ch, lm] of Object.entries(CHAIN_LM)) for (let k = 0; k < 3; k++) segs.push([ch, k, lm[k], lm[k + 1], cap.radius_m[ch][k]]);
  for (const [a, b] of cap.palm_edges as [number, number][]) segs.push(["palm", -1, a, b, cap.radius_m.palm]);
  const contactKey = pinchType === "lateral" ? `${target}:1` : `${target}:2`;
  const out: Pair[] = [];
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const A = segs[i], B = segs[j];
    if (!mov.has(A[0]) && !mov.has(B[0])) continue;
    if ([A[2], A[3]].some((x) => x === B[2] || x === B[3])) continue;
    const palm = A[0] === "palm" || B[0] === "palm";
    if (palm && [A, B].some((S) => S[0] === "thumb" && S[1] === 0)) continue;
    if (palm && [A, B].some((S) => LONG.includes(S[0]) && S[1] === 0)) continue;
    const ka = `${A[0]}:${A[1]}`, kb = `${B[0]}:${B[1]}`;
    if ((ka === "thumb:2" && kb === contactKey) || (kb === "thumb:2" && ka === contactKey)) continue;
    const lab = (S: Seg) => `${S[0]}${S[1] >= 0 ? S[1] + 1 : ""}`;
    out.push({ a1: A[2], b1: A[3], a2: B[2], b2: B[3], rsum: A[4] + B[4], label: `${lab(A)}-${lab(B)}` });
  }
  pairCache.set(key, out);
  return out;
}

export function pinchJoints(spec: HandSpec, finger: string): string[] {
  return [...spec.joints.filter((j) => j.group === "thumb").map((j) => j.name), `${finger}_mcp_flex`, `${finger}_mcp_abd`, `${finger}_pip_flex`, `${finger}_dip_flex`];
}
export function movingJoints(spec: HandSpec, finger: string, relax: Relax): string[] {
  const js = pinchJoints(spec, finger);
  if (relax === "R2") for (const o of LONG) if (o !== finger) for (const j of ["mcp_flex", "pip_flex", "dip_flex"]) js.push(`${o}_${j}`);
  return js;
}

export function solverBounds(spec: HandSpec, mode: "visualization" | "exploration" = "visualization", thumbLowerDeg?: number | [number, number]): Record<string, [number, number]> {
  const b: Record<string, [number, number]> = { ...visBounds(spec) };
  if (mode === "exploration") for (const [j, v] of Object.entries(OPP_PARAMS.solver_bounds.exploration_overrides_rad as Record<string, [number, number]>)) b[j] = v;
  if (thumbLowerDeg !== undefined && thumbLowerDeg !== null) {
    const lows = Array.isArray(thumbLowerDeg) ? thumbLowerDeg : [thumbLowerDeg, thumbLowerDeg];
    (["thumb_mcp_flex", "thumb_ip_flex"]).forEach((j, i) => { b[j] = [lows[i] * Math.PI / 180, b[j][1]]; });
  }
  return b;
}

interface Contact { c: Vec3; n: Vec3; r: number; frame: { n: Vec3; t: Vec3; b: Vec3 } }

/** Base checks with per-pinch-type overrides (mirrors python effective_checks). */
export function effectiveChecks(type: PinchType, checks?: any): any {
  if (checks) return checks;
  const ck = JSON.parse(JSON.stringify(OPP_PARAMS.checks));
  for (const [k, v] of Object.entries((OPP_PARAMS.checks_by_pinch_type ?? {})[type] ?? {})) ck[k] = { ...ck[k], ...(v as object) };
  return ck;
}

function contactOf(fk: (q: JointValues) => (Vec3 | null)[], q: JointValues, L: Vec3[], chain: string, type: PinchType, asThumb: boolean, padScale = 1): Contact {
  const lm = CHAIN_LM[chain];
  const pad = OPP_PARAMS.pad;
  const qv = (j: string) => q[j] as number;
  if (!asThumb && type === "lateral") {
    const A = L[lm[1]], B = L[lm[2]];
    const c = scale(add(A, B), 0.5), t = unit(sub(B, A));
    const j = `${chain}_pip_flex`;
    const n = unit(sub(fk({ ...q, [j]: qv(j) + FD_H })[lm[2]]!, fk({ ...q, [j]: qv(j) - FD_H })[lm[2]]!));
    const b = cross(t, n);
    return { c, n: unit(b), r: OPP_PARAMS.capsules.radius_m[chain][1], frame: { n, t, b } };
  }
  const J = L[lm[2]], T = L[lm[3]];
  const t = unit(sub(T, J));
  const j = DISTAL_JOINT[chain];
  const n = unit(sub(fk({ ...q, [j]: qv(j) + FD_H })[lm[3]]!, fk({ ...q, [j]: qv(j) - FD_H })[lm[3]]!));
  const frame = { n, t, b: cross(t, n) };
  const r = pad.radius_m[chain] * padScale;
  if (type === "tip") return { c: T, n: t, r: r * pad.tip_radius_scale, frame };
  return { c: add(J, scale(sub(T, J), pad.fraction_along_distal_segment)), n, r, frame };
}

export interface JointLimit { joint: string; value_rad: number; lower_rad: number; upper_rad: number; margin_rad: number; margin_fraction: number; nearer_bound: "lower" | "upper" }
export interface PinchMetrics {
  finger: string; pinch_type: PinchType; relaxation: Relax;
  tip_separation_m: number; surface_separation_m: number; pad_gap_m: number;
  normal_mismatch_rad: number; pad_opposition_angle_rad: number; pad_facing_angle_rad: number;
  target_flexion_rad: { mcp: number; pip: number; dip: number }; curl_rad: number; finger_total_flexion_rad: number;
  dip_minus_pip_rad: number; sideways_tilt_rad: number; finger_abduction_abs_rad: number; thumb_min_palmar_z_m: number;
  max_penetration_m: number; max_penetration_pair: string | null; penetrating_pairs: { pair: string; depth_m: number }[];
  joint_limits: JointLimit[]; limit_contacts: JointLimit[]; min_limit_margin_fraction: number; limiting_joint: string;
  thumb_hyperextension: Record<string, number>; contact_sensitivity_mm_per_deg?: number;
  checks: Record<string, boolean>; passes_provisional_checks: boolean;
  pad_frames: Record<string, { n: Vec3; t: Vec3; b: Vec3 }>;
}

export function evaluatePinch(q: JointValues, finger: string, _hand: Handedness = "right", spec: HandSpec = SPEC, sensitivity = true,
  pinchType: PinchType = "pulp", bounds?: Record<string, [number, number]>, relax: Relax = "R0", checks?: any, padScale = 1): PinchMetrics | null {
  if (pinchType === "lateral" && finger !== "index") return null;
  const fk = (qq: JointValues) => forward(qq, "right", false, null, null, null, spec).landmarks;  // canonical; metrics are mirror-invariant
  const L0 = fk(q);
  if (L0.some((p) => p === null)) return null;                    // complete pose required; nothing is filled in
  const L = L0 as Vec3[];
  const ck = effectiveChecks(pinchType, checks);
  const qv = (j: string) => q[j] as number;
  const T = contactOf(fk, q, L, "thumb", pinchType, true, padScale), F = contactOf(fk, q, L, finger, pinchType, false, padScale);
  const sep = norm(sub(F.c, T.c)) - (T.r + F.r);
  const mismatch = angle(T.n, scale(F.n, -1));
  const facing = Math.max(angle(T.n, sub(F.c, T.c)), angle(F.n, sub(T.c, F.c)));
  const flex = { mcp: qv(`${finger}_mcp_flex`), pip: qv(`${finger}_pip_flex`), dip: qv(`${finger}_dip_flex`) };
  const curl = Math.max(0, flex.mcp) + Math.max(0, flex.pip) + Math.max(0, flex.dip);
  const ch = spec.chains.find((c) => c.name === finger)!;
  const B = basisFrom(ch.rest_y, ch.rest_z_hint);
  const xRest: Vec3 = [B[0][0], B[1][0], B[2][0]];
  const lm = CHAIN_LM[finger];
  const tilt = Math.asin(Math.max(-1, Math.min(1, dot(unit(sub(L[lm[1]], L[lm[0]])), xRest))));
  const hook = flex.dip - flex.pip;
  const thumbZ = Math.min(L[3][2], L[4][2]);
  let maxPen = -Infinity, maxLab = "";
  const penetrating: { pair: string; depth_m: number }[] = [];
  for (const pr of capsulePairs(finger, pinchType, movingChains(finger, relax))) {
    const pen = pr.rsum - segmentDistance(L[pr.a1], L[pr.b1], L[pr.a2], L[pr.b2]);
    if (pen > maxPen) { maxPen = pen; maxLab = pr.label; }
    if (pen > ck.self_intersection.penetration_max_m) penetrating.push({ pair: pr.label, depth_m: pen });
  }
  const mp = Math.max(0, maxPen);
  const bnd = bounds ?? visBounds(spec);
  const limits: JointLimit[] = movingJoints(spec, finger, relax).map((j) => {
    const [lo, hi] = bnd[j];
    const dl = qv(j) - lo, dh = hi - qv(j), m = Math.min(dl, dh);
    return { joint: j, value_rad: qv(j), lower_rad: lo, upper_rad: hi, margin_rad: m, margin_fraction: m / (hi - lo), nearer_bound: dl <= dh ? "lower" : "upper" };
  });
  const lim = limits.reduce((a, b) => (b.margin_fraction < a.margin_fraction ? b : a));
  const hyper: Record<string, number> = {};
  for (const j of ["thumb_mcp_flex", "thumb_ip_flex"]) if (qv(j) < OPP_PARAMS.solver_bounds.hyperextension_report_threshold_rad) hyper[j] = qv(j);
  const out: PinchMetrics = {
    finger, pinch_type: pinchType, relaxation: relax,
    tip_separation_m: norm(sub(L[4], L[lm[3]])), surface_separation_m: sep, pad_gap_m: sep,
    normal_mismatch_rad: mismatch, pad_opposition_angle_rad: mismatch, pad_facing_angle_rad: facing,
    target_flexion_rad: flex, curl_rad: curl, finger_total_flexion_rad: flex.mcp + flex.pip + flex.dip,
    dip_minus_pip_rad: hook, sideways_tilt_rad: tilt, finger_abduction_abs_rad: Math.abs(qv(`${finger}_mcp_abd`)), thumb_min_palmar_z_m: thumbZ,
    max_penetration_m: mp, max_penetration_pair: mp > 0 ? maxLab : null, penetrating_pairs: penetrating,
    joint_limits: limits, limit_contacts: limits.filter((x) => x.margin_fraction < ck.limit_margin.min_fraction),
    min_limit_margin_fraction: lim.margin_fraction, limiting_joint: lim.joint, thumb_hyperextension: hyper,
    checks: {}, passes_provisional_checks: false, pad_frames: { thumb: T.frame, [finger]: F.frame },
  };
  if (sensitivity) {
    let tot = 0;
    const js = pinchJoints(spec, finger);
    for (const j of js) {
      const rel = (d: number) => {
        const qq = { ...q, [j]: qv(j) + d };
        const LL = fk(qq) as Vec3[];
        return sub(contactOf(fk, qq, LL, finger, pinchType, false, padScale).c, contactOf(fk, qq, LL, "thumb", pinchType, true, padScale).c);
      };
      const g = norm(sub(rel(FD_H), rel(-FD_H))) / (2 * FD_H);
      tot += (g * 1000 * Math.PI / 180) ** 2;
    }
    out.contact_sensitivity_mm_per_deg = Math.sqrt(tot / js.length);
  }
  out.checks = {
    surface_contact: Math.abs(sep - (ck.surface_contact.target_m ?? 0)) <= ck.surface_contact.abs_max_m,
    normals_opposed: mismatch <= ck.normal_mismatch.max_rad,
    contacts_facing: facing <= ck.facing.max_rad,
    no_hook: hook <= ck.no_hook.dip_minus_pip_max_rad,
    curl_within_limit: curl <= ck.curl.max_rad,
    sideways_tilt_within_limit: Math.abs(tilt) <= ck.sideways_tilt.abs_max_rad,
    no_self_intersection: mp <= ck.self_intersection.penetration_max_m,
    within_limit_margin: lim.margin_fraction >= ck.limit_margin.min_fraction,
    thumb_palmar: thumbZ >= ck.thumb_palmar.min_z_m,
  };
  out.passes_provisional_checks = Object.values(out.checks).every(Boolean);
  return out;
}

/** Pad centre and normal for drawing (pulp definition), in the requested hand's world coordinates. */
export function padGeometry(q: JointValues, chain: string, hand: Handedness = "right", spec: HandSpec = SPEC): { c: Vec3; n: Vec3 } | null {
  const fk = (qq: JointValues) => forward(qq, hand, false, null, null, null, spec).landmarks;
  const L = fk(q), lm = CHAIN_LM[chain];
  if (lm.some((i) => !L[i])) return null;
  const c = add(L[lm[2]]!, scale(sub(L[lm[3]]!, L[lm[2]]!), OPP_PARAMS.pad.fraction_along_distal_segment));
  const j = DISTAL_JOINT[chain];
  const n = sub(fk({ ...q, [j]: (q[j] as number) + FD_H })[lm[3]]!, fk({ ...q, [j]: (q[j] as number) - FD_H })[lm[3]]!);
  return { c, n: unit(n) };
}

/** Check thresholds for a study condition (mirrors python tools/m2b_study.py:checks_for). */
export function checksForCondition(cond: any): any {
  const ck = JSON.parse(JSON.stringify(OPP_PARAMS.checks));
  if (cond?.curl_max_deg !== undefined) ck.curl.max_rad = cond.curl_max_deg * Math.PI / 180;
  if (cond?.tilt_max_deg !== undefined) ck.sideways_tilt.abs_max_rad = cond.tilt_max_deg * Math.PI / 180;
  return ck;
}
