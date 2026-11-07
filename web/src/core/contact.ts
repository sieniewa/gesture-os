// Port of python/gesture_os/contact.py (definitions documented there). Contact is INFERRED from the geometry model,
// never measured ground truth. Parity: tests/contact.test.ts against spec/fixtures/contact_cases.json.
import cfgJson from "../../../spec/contact_surfaces.json";
import { HandSpec, SPEC } from "./spec";
import { forward, Handedness, JointValues } from "./kinematics";
import { OPP_PARAMS, CHAIN_LM, segmentDistance } from "./opposition";
import { add, cross, dot, norm, scale, sub, Vec3 } from "./math";

export const CONTACT_CFG = cfgJson as any;
const FD_H = 1e-6;
const LONG = ["index", "middle", "ring", "pinky"];
const unit = (v: Vec3) => scale(v, 1 / norm(v));
const wrap = (a: number) => ((((a + Math.PI) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) - Math.PI;
const angle = (a: Vec3, b: Vec3) => Math.acos(Math.max(-1, Math.min(1, dot(unit(a), unit(b)))));

export interface BoneFrame { chain: string; link: number; A: Vec3; B: Vec3; r: number; t: Vec3; n: Vec3; b: Vec3 }

export function boneFrame(spec: HandSpec, q: JointValues, L: Vec3[], chain: string, link: number): BoneFrame {
  const lm = CHAIN_LM[chain];
  const A = L[lm[link]], B = L[lm[link + 1]];
  const t = unit(sub(B, A));
  const j = CONTACT_CFG.bone_flexion_joint[chain][link];
  const fk = (qq: JointValues) => forward(qq, "right", false, null, null, null, spec).landmarks[lm[link + 1]]!;
  const g = sub(fk({ ...q, [j]: (q[j] as number) + FD_H }), fk({ ...q, [j]: (q[j] as number) - FD_H }));
  const n = unit(sub(g, scale(t, dot(g, t))));
  return { chain, link, A, B, r: OPP_PARAMS.capsules.radius_m[chain][link], t, n, b: cross(t, n) };
}

export interface LocalPoint { region: "side" | "distal_cap" | "proximal_cap"; s: number; phi_rad: number; angle_from_axis_rad: number }

export class ContactSurface {
  constructor(public name: string, public chain: string, public link: number, public kind: string, public params: any) {}
  static fromConfig(name: string, target: string): ContactSurface {
    const p = CONTACT_CFG.patches[name];
    return new ContactSurface(name, p.bone[0] === "TARGET" ? target : p.bone[0], p.bone[1], p.kind, p);
  }
  local(f: BoneFrame, s: number, d: Vec3): LocalPoint {
    let region: LocalPoint["region"] = "side";
    if (s >= 1 - 1e-12 && dot(d, f.t) > 1e-9) region = "distal_cap";
    else if (s <= 1e-12 && dot(d, f.t) < -1e-9) region = "proximal_cap";
    const dp = sub(d, scale(f.t, dot(d, f.t)));
    const phi = norm(dp) > 1e-12 ? Math.atan2(dot(dp, f.b), dot(dp, f.n)) : 0;
    return { region, s, phi_rad: phi, angle_from_axis_rad: Math.acos(Math.max(-1, Math.min(1, dot(d, f.t)))) };
  }
  contains(loc: LocalPoint): boolean {
    const p = this.params;
    if (this.kind === "side")
      return loc.region === "side" && p.s_min - 1e-9 <= loc.s && loc.s <= p.s_max + 1e-9 && Math.abs(wrap(loc.phi_rad - p.phi_center)) <= p.phi_half_width + 1e-12;
    return loc.region === "distal_cap" && loc.angle_from_axis_rad <= p.cone_half_angle + 1e-12;
  }
  centerNormal(f: BoneFrame): Vec3 {
    if (this.kind === "cap") return f.t;
    const pc = this.params.phi_center;
    return add(scale(f.n, Math.cos(pc)), scale(f.b, Math.sin(pc)));
  }
  sample(f: BoneFrame): Vec3[] {
    const smp = CONTACT_CFG.sampling, out: Vec3[] = [];
    const lin = (a: number, b: number, n: number, endpoint = true) => Array.from({ length: n }, (_, i) => a + (b - a) * i / (endpoint ? n - 1 : n));
    if (this.kind === "side") {
      const p = this.params;
      for (const s of lin(p.s_min, p.s_max, smp.side_axial))
        for (const ph of lin(p.phi_center - p.phi_half_width, p.phi_center + p.phi_half_width, smp.side_angular)) {
          const axis = add(f.A, scale(sub(f.B, f.A), s));
          out.push(add(axis, scale(add(scale(f.n, Math.cos(ph)), scale(f.b, Math.sin(ph))), f.r)));
        }
      return out;
    }
    for (const th of lin(0, this.params.cone_half_angle, smp.cap_polar))
      for (const az of lin(0, 2 * Math.PI, smp.cap_azimuth, false)) {
        const dir = add(scale(f.t, Math.cos(th)), scale(add(scale(f.n, Math.cos(az)), scale(f.b, Math.sin(az))), Math.sin(th)));
        out.push(add(f.B, scale(dir, f.r)));
      }
    return out;
  }
}

export function capsuleContact(f1: BoneFrame, f2: BoneFrame) {
  const P1 = f1.A, Q1 = f1.B, P2 = f2.A, Q2 = f2.B;
  const d1 = sub(Q1, P1), d2 = sub(Q2, P2), r = sub(P1, P2);
  const a = dot(d1, d1), e = dot(d2, d2), ff = dot(d2, r), c = dot(d1, r), bb = dot(d1, d2);
  const clamp = (x: number) => Math.min(Math.max(x, 0), 1);
  const den = a * e - bb * bb;
  let s: number, t: number;
  if (den > 1e-12 * a * e) {
    s = clamp((bb * ff - c * e) / den);
    t = (bb * s + ff) / e;
    if (t < 0) { t = 0; s = clamp(-c / a); } else if (t > 1) { t = 1; s = clamp((bb - c) / a); }
  } else {
    const la = Math.sqrt(a), u = scale(d1, 1 / la);
    const [lo2, hi2] = [dot(sub(P2, P1), u), dot(sub(Q2, P1), u)].sort((x, y) => x - y);
    const lo = Math.max(0, lo2), hi = Math.min(la, hi2);
    const x = lo <= hi ? 0.5 * (lo + hi) : (hi2 < 0 ? 0 : la);
    s = clamp(x / la);
    t = clamp(dot(sub(add(P1, scale(d1, s)), P2), d2) / e);
  }
  const C1 = add(P1, scale(d1, s)), C2 = add(P2, scale(d2, t));
  const v = sub(C2, C1), dist = norm(v);
  const d = dist > 1e-12 ? scale(v, 1 / dist) : f1.n;
  return { s1: s, s2: t, dir: d, axis_distance_m: dist, gap_m: dist - (f1.r + f2.r), point1: add(C1, scale(d, f1.r)), point2: sub(C2, scale(d, f2.r)) };
}

export interface ContactPair {
  thumb_patch: string; target_patch: string; thumb_bone: [string, number]; target_bone: [string, number]; capsule_gap_m: number;
  thumb_contact_local: LocalPoint; target_contact_local: LocalPoint; thumb_point_in_patch: boolean; target_point_in_patch: boolean;
  thumb_normal_vs_patch_center_rad: number; target_normal_vs_patch_center_rad: number; patch_min_distance_m: number; contact_point_hand_m: Vec3;
}
export interface ContactResult {
  provenance: "inferred_from_geometry_model"; pinch_type: string; finger: string; handedness: Handedness;
  contact_state: "no_contact" | "allowed_contact" | "wrong_surface" | "excessive_penetration";
  nearest_bone_pair: { thumb_link: number; target_link: number; gap_m: number; permitted: boolean };
  participating_segments: { thumb_link: number; target_link: number; gap_m: number }[];
  permitted_pairs: ContactPair[]; excessive_interpenetration: boolean;
  collisions_excluding_permitted: { pair: string; penetration_m: number }[];
  diagnostics: { contact_point_wrist_relative_m: Vec3; distance_from_wrist_m: number };
  frames: Record<string, BoneFrame>;
  patch_samples: { name: string; points: Vec3[] }[];
}

export function evaluateContact(q: JointValues, finger: string, pinchType = "pulp", hand: Handedness = "right", spec: HandSpec = SPEC, relax = "R0"): ContactResult | null {
  const ps = CONTACT_CFG.pinch_types[pinchType];
  if (!ps.fingers.includes(finger)) return null;
  const L0 = forward(q, "right", false, null, null, null, spec).landmarks;
  if (L0.some((p) => !p)) return null;
  const L = L0 as Vec3[];
  const fr: Record<string, BoneFrame> = {};
  for (const ch of ["thumb", finger]) for (let k = 0; k < 3; k++) fr[`${ch}:${k}`] = boneFrame(spec, q, L, ch, k);
  const mir = (v: Vec3): Vec3 => (hand === "left" ? [-v[0], v[1], v[2]] : v);
  const tol = CONTACT_CFG.contact_tolerance_m, penMax = CONTACT_CFG.excessive_penetration_m;
  const allc: { k: [number, number]; c: ReturnType<typeof capsuleContact> }[] = [];
  for (let k1 = 0; k1 < 3; k1++) for (let k2 = 0; k2 < 3; k2++) allc.push({ k: [k1, k2], c: capsuleContact(fr[`thumb:${k1}`], fr[`${finger}:${k2}`]) });
  const nearest = allc.reduce((a, b) => (b.c.gap_m < a.c.gap_m ? b : a));
  const participating = allc.filter((x) => x.c.gap_m <= tol).map((x) => ({ thumb_link: x.k[0], target_link: x.k[1], gap_m: x.c.gap_m }));
  const pairs: ContactPair[] = [];
  const permittedBones = new Set<string>();
  const samples: { name: string; points: Vec3[] }[] = [];
  for (const [pa, pb] of ps.permitted_pairs as [string, string][]) {
    const S1 = ContactSurface.fromConfig(pa, finger), S2 = ContactSurface.fromConfig(pb, finger);
    const f1 = fr[`${S1.chain}:${S1.link}`], f2 = fr[`${S2.chain}:${S2.link}`];
    permittedBones.add([`${S1.chain}:${S1.link}`, `${S2.chain}:${S2.link}`].sort().join("|"));
    const c = capsuleContact(f1, f2);
    const l1 = S1.local(f1, c.s1, c.dir), l2 = S2.local(f2, c.s2, scale(c.dir, -1));
    const p1 = S1.sample(f1), p2 = S2.sample(f2);
    let dmin = Infinity;
    for (const x of p1) for (const y of p2) dmin = Math.min(dmin, norm(sub(x, y)));
    samples.push({ name: pa, points: p1.map(mir) }, { name: pb, points: p2.map(mir) });
    pairs.push({ thumb_patch: pa, target_patch: pb, thumb_bone: [S1.chain, S1.link], target_bone: [S2.chain, S2.link], capsule_gap_m: c.gap_m,
      thumb_contact_local: l1, target_contact_local: l2, thumb_point_in_patch: S1.contains(l1), target_point_in_patch: S2.contains(l2),
      thumb_normal_vs_patch_center_rad: angle(c.dir, S1.centerNormal(f1)), target_normal_vs_patch_center_rad: angle(scale(c.dir, -1), S2.centerNormal(f2)),
      patch_min_distance_m: dmin, contact_point_hand_m: mir(scale(add(c.point1, c.point2), 0.5)) });
  }
  const nearestPermitted = permittedBones.has([`thumb:${nearest.k[0]}`, `${finger}:${nearest.k[1]}`].sort().join("|"));
  const best = pairs.reduce((a, b) => (b.capsule_gap_m < a.capsule_gap_m ? b : a));
  const onPatches = pairs.filter((p) => p.thumb_point_in_patch && p.target_point_in_patch && p.capsule_gap_m <= tol);
  let state: ContactResult["contact_state"];
  if (nearest.c.gap_m > tol) state = "no_contact";
  else if (nearest.c.gap_m < -penMax) state = "excessive_penetration";
  else if (nearestPermitted && onPatches.length && Math.min(...onPatches.map((p) => p.capsule_gap_m)) <= nearest.c.gap_m + 1e-12) state = "allowed_contact";
  else state = "wrong_surface";
  // collisions excluding the permitted bone pairs (same pair list and order as python)
  const caps = OPP_PARAMS.capsules;
  const mov = new Set(relax === "R0" ? ["thumb", finger] : ["thumb", ...LONG]);
  type Seg = [string, number];
  const segs: Seg[] = [];
  for (const ch of Object.keys(CHAIN_LM)) for (let k = 0; k < 3; k++) segs.push([ch, k]);
  (caps.palm_edges as number[][]).forEach((_, i) => segs.push(["palm", i]));
  const lmOf = (S: Seg): [number, number] => (S[0] === "palm" ? caps.palm_edges[S[1]] : [CHAIN_LM[S[0]][S[1]], CHAIN_LM[S[0]][S[1] + 1]]);
  const rad = (S: Seg) => (S[0] === "palm" ? caps.radius_m.palm : caps.radius_m[S[0]][S[1]]);
  const lab = (S: Seg) => (S[0] === "palm" ? `palm${S[1]}` : `${S[0]}${S[1] + 1}`);
  const coll: { pair: string; penetration_m: number }[] = [];
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const A = segs[i], B = segs[j];
    if (!mov.has(A[0]) && !mov.has(B[0])) continue;
    const la = lmOf(A), lb = lmOf(B);
    if (la.some((x) => lb.includes(x))) continue;
    if ((A[0] === "palm" || B[0] === "palm") && [A, B].some((S) => (S[0] === "thumb" && S[1] === 0) || (LONG.includes(S[0]) && S[1] === 0))) continue;
    if (permittedBones.has([`${A[0]}:${A[1]}`, `${B[0]}:${B[1]}`].sort().join("|"))) continue;
    const pen = rad(A) + rad(B) - segmentDistance(L[la[0]], L[la[1]], L[lb[0]], L[lb[1]]);
    if (pen > OPP_PARAMS.checks.self_intersection.penetration_max_m) coll.push({ pair: `${lab(A)}-${lab(B)}`, penetration_m: pen });
  }
  coll.sort((x, y) => y.penetration_m - x.penetration_m);
  const mid = best.contact_point_hand_m;
  return { provenance: "inferred_from_geometry_model", pinch_type: pinchType, finger, handedness: hand, contact_state: state,
    nearest_bone_pair: { thumb_link: nearest.k[0], target_link: nearest.k[1], gap_m: nearest.c.gap_m, permitted: nearestPermitted },
    participating_segments: participating, permitted_pairs: pairs, excessive_interpenetration: nearest.c.gap_m < -penMax,
    collisions_excluding_permitted: coll.slice(0, 5), diagnostics: { contact_point_wrist_relative_m: mid, distance_from_wrist_m: norm(mid) },
    frames: fr, patch_samples: samples };
}
