// Port of python/gesture_os/opposition_contact.py: opposition evaluation on the unified capsule + contact-patch geometry
// ("contact-v1", opposition revision 5 — the ACTIVE geometry). evaluatePinch() in opposition.ts is the LEGACY sphere-v0
// evaluation, kept only for historical results. Contact is inferred from rigid capsules (no soft tissue), never measured.
// Parity: tests/oppositionContact.test.ts against spec/fixtures/opposition_contact_cases.json.
import { HandSpec, SPEC, visBounds } from "./spec";
import { forward, JointValues } from "./kinematics";
import { basisFrom, dot, norm, scale, sub, add, Vec3 } from "./math";
import { OPP_PARAMS, CHAIN_LM, segmentDistance, movingJoints, PinchType, Relax, JointLimit } from "./opposition";
import { CONTACT_CFG, BoneFrame, boneFrame, ContactSurface, capsuleContact, LocalPoint } from "./contact";

export const ACTIVE_GEOMETRY: string = OPP_PARAMS.geometry.active;
const LONG = ["index", "middle", "ring", "pinky"];
const unit = (v: Vec3) => scale(v, 1 / norm(v));
const angle = (a: Vec3, b: Vec3) => Math.acos(Math.max(-1, Math.min(1, dot(unit(a), unit(b)))));

export function effectiveChecksV1(type: PinchType, checks?: any): any {
  const ck: any = {};
  for (const [k, v] of Object.entries(OPP_PARAMS.checks)) if (k !== "normal_mismatch" && k !== "facing") ck[k] = JSON.parse(JSON.stringify(v));
  const c1 = OPP_PARAMS.checks_contact_v1;
  ck.surface_contact = JSON.parse(JSON.stringify(c1.surface_contact));
  ck.patch_alignment = { max_rad: c1.patch_alignment.max_rad_by_pinch_type[type], definition: c1.patch_alignment.definition };
  for (const [k, v] of Object.entries(checks ?? {})) if (k !== "normal_mismatch" && k !== "facing") ck[k] = { ...(ck[k] ?? {}), ...(v as object) };
  return ck;
}

export interface PinchMetricsV1 {
  geometry: "contact-v1"; provenance: "inferred_from_geometry_model"; finger: string; pinch_type: PinchType; relaxation: Relax;
  contact_state: string; selected_pair: { thumb_patch: string; target_patch: string; index: number; thumb_bone_link: number; target_bone_link: number };
  whole_capsule_gap_m: number; permitted_bone_gap_m: number; surface_separation_m: number;
  patch_gap_m: number | null; patch_gap_exact: boolean; patch_gap_sampled_m: number;
  thumb_point_in_patch: boolean; target_point_in_patch: boolean; thumb_contact_local: LocalPoint; target_contact_local: LocalPoint;
  patch_alignment_rad: number; thumb_alignment_rad: number; target_alignment_rad: number;
  contact_point_m: Vec3; contact_direction: Vec3;
  target_flexion_rad: { mcp: number; pip: number; dip: number }; curl_rad: number; dip_minus_pip_rad: number; sideways_tilt_rad: number;
  thumb_min_palmar_z_m: number; max_penetration_m: number; max_penetration_pair: string | null; penetrating_pairs: { pair: string; depth_m: number }[];
  joint_limits: JointLimit[]; min_limit_margin_fraction: number; limiting_joint: string; thumb_hyperextension: Record<string, number>;
  excessive_interpenetration: boolean; checks: Record<string, boolean>; passes_provisional_checks: boolean;
  frames: Record<string, BoneFrame>;
}

export function evaluatePinchV1(q: JointValues, finger: string, spec: HandSpec = SPEC, pinchType: PinchType = "pulp",
  bounds?: Record<string, [number, number]>, relax: Relax = "R0", checks?: any): PinchMetricsV1 | null {
  const ps = CONTACT_CFG.pinch_types[pinchType];
  if (!ps.fingers.includes(finger)) return null;
  const L0 = forward(q, "right", false, null, null, null, spec).landmarks;
  if (L0.some((p) => !p)) return null;                           // complete pose required; nothing is filled in
  const L = L0 as Vec3[];
  if (L.some((p) => p.some((x) => !Number.isFinite(x)))) return null;
  const ck = effectiveChecksV1(pinchType, checks);
  const fr: Record<string, BoneFrame> = {};
  for (const ch of ["thumb", finger]) for (let k = 0; k < 3; k++) {
    const lm = CHAIN_LM[ch];
    if (norm(sub(L[lm[k + 1]], L[lm[k]])) < 1e-9) return null;   // degenerate bone (python raises DegenerateGeometry)
    fr[`${ch}:${k}`] = boneFrame(spec, q, L, ch, k);
  }
  const tol = CONTACT_CFG.contact_tolerance_m, penMax = CONTACT_CFG.excessive_penetration_m;
  const allc: Record<string, ReturnType<typeof capsuleContact>> = {};
  for (let k1 = 0; k1 < 3; k1++) for (let k2 = 0; k2 < 3; k2++) allc[`${k1}:${k2}`] = capsuleContact(fr[`thumb:${k1}`], fr[`${finger}:${k2}`]);
  const keys = Object.keys(allc);
  const nearestKey = keys.reduce((a, b) => (allc[b].gap_m < allc[a].gap_m ? b : a));
  const wholeGap = allc[nearestKey].gap_m;
  const pairs = (ps.permitted_pairs as [string, string][]).map(([pa, pb], i) => {
    const S1 = ContactSurface.fromConfig(pa, finger), S2 = ContactSurface.fromConfig(pb, finger);
    const f1 = fr[`${S1.chain}:${S1.link}`], f2 = fr[`${S2.chain}:${S2.link}`];
    const c = allc[`${S1.link}:${S2.link}`];
    const l1 = S1.local(f1, c.s1, c.dir), l2 = S2.local(f2, c.s2, scale(c.dir, -1));
    return { i, pa, pb, S1, S2, f1, f2, c, l1, l2, in1: S1.contains(l1), in2: S2.contains(l2),
      a1: angle(c.dir, S1.centerNormal(f1)), a2: angle(scale(c.dir, -1), S2.centerNormal(f2)), key: `${S1.link}:${S2.link}` };
  });
  const sel = pairs.reduce((a, b) => (b.c.gap_m < a.c.gap_m ? b : a));
  const permittedKeys = new Set(pairs.map((p) => p.key));
  const nearestPermitted = permittedKeys.has(nearestKey);
  const onPatches = pairs.filter((p) => p.in1 && p.in2 && p.c.gap_m <= tol);
  let state: string;
  if (wholeGap > tol) state = "no_contact";
  else if (wholeGap < -penMax) state = "excessive_penetration";
  else if (nearestPermitted && onPatches.length && Math.min(...onPatches.map((p) => p.c.gap_m)) <= wholeGap + 1e-12) state = "allowed_contact";
  else state = "wrong_surface";
  // collisions excluding permitted bone pairs (same pair list and order as python contact._bone_pairs_for_collisions)
  const caps = OPP_PARAMS.capsules;
  const mov = new Set(relax === "R0" ? ["thumb", finger] : ["thumb", ...LONG]);
  type Seg = [string, number];
  const segs: Seg[] = [];
  for (const ch of Object.keys(CHAIN_LM)) for (let k = 0; k < 3; k++) segs.push([ch, k]);
  (caps.palm_edges as number[][]).forEach((_, i) => segs.push(["palm", i]));
  const lmOf = (S: Seg): [number, number] => (S[0] === "palm" ? caps.palm_edges[S[1]] : [CHAIN_LM[S[0]][S[1]], CHAIN_LM[S[0]][S[1] + 1]]);
  const rad = (S: Seg) => (S[0] === "palm" ? caps.radius_m.palm : caps.radius_m[S[0]][S[1]]);
  const lab = (S: Seg) => (S[0] === "palm" ? `palm${S[1]}` : `${S[0]}${S[1] + 1}`);
  const permBones = new Set(pairs.map((p) => [`${p.S1.chain}:${p.S1.link}`, `${p.S2.chain}:${p.S2.link}`].sort().join("|")));
  let maxPen = -Infinity, maxLab = "";
  const penetrating: { pair: string; depth_m: number }[] = [];
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const A = segs[i], B = segs[j];
    if (!mov.has(A[0]) && !mov.has(B[0])) continue;
    const la = lmOf(A), lb = lmOf(B);
    if (la.some((x) => lb.includes(x))) continue;
    if ((A[0] === "palm" || B[0] === "palm") && [A, B].some((S) => (S[0] === "thumb" && S[1] === 0) || (LONG.includes(S[0]) && S[1] === 0))) continue;
    if (permBones.has([`${A[0]}:${A[1]}`, `${B[0]}:${B[1]}`].sort().join("|"))) continue;
    const pen = rad(A) + rad(B) - segmentDistance(L[la[0]], L[la[1]], L[lb[0]], L[lb[1]]);
    if (pen > maxPen) { maxPen = pen; maxLab = `${lab(A)}-${lab(B)}`; }
    if (pen > ck.self_intersection.penetration_max_m) penetrating.push({ pair: `${lab(A)}-${lab(B)}`, depth_m: pen });
  }
  const mp = Math.max(0, maxPen);
  const qv = (j: string) => q[j] as number;
  const flex = { mcp: qv(`${finger}_mcp_flex`), pip: qv(`${finger}_pip_flex`), dip: qv(`${finger}_dip_flex`) };
  const curl = Math.max(0, flex.mcp) + Math.max(0, flex.pip) + Math.max(0, flex.dip);
  const ch = spec.chains.find((c) => c.name === finger)!;
  const Bs = basisFrom(ch.rest_y, ch.rest_z_hint);
  const xRest: Vec3 = [Bs[0][0], Bs[1][0], Bs[2][0]];
  const lm = CHAIN_LM[finger];
  const tilt = Math.asin(Math.max(-1, Math.min(1, dot(unit(sub(L[lm[1]], L[lm[0]])), xRest))));
  const hook = flex.dip - flex.pip;
  const thumbZ = Math.min(L[3][2], L[4][2]);
  const bnd = bounds ?? visBounds(spec);
  const limits: JointLimit[] = movingJoints(spec, finger, relax).map((j) => {
    const [lo, hi] = bnd[j];
    const dl = qv(j) - lo, dh = hi - qv(j), m = Math.min(dl, dh);
    return { joint: j, value_rad: qv(j), lower_rad: lo, upper_rad: hi, margin_rad: m, margin_fraction: m / (hi - lo), nearer_bound: dl <= dh ? "lower" : "upper" };
  });
  const lim = limits.reduce((a, b) => (b.margin_fraction < a.margin_fraction ? b : a));
  const hyper: Record<string, number> = {};
  for (const j of ["thumb_mcp_flex", "thumb_ip_flex"]) if (qv(j) < OPP_PARAMS.solver_bounds.hyperextension_report_threshold_rad) hyper[j] = qv(j);
  const p1 = sel.S1.sample(sel.f1), p2 = sel.S2.sample(sel.f2);
  let sampled = Infinity;
  for (const x of p1) for (const y of p2) sampled = Math.min(sampled, norm(sub(x, y)));
  const align = Math.max(sel.a1, sel.a2);
  const gap = sel.c.gap_m;
  const checksOut = {
    contact_on_permitted_patches: state === "allowed_contact",
    surface_contact: Math.abs(gap - (ck.surface_contact.target_m ?? 0)) <= ck.surface_contact.abs_max_m,
    patch_alignment: align <= ck.patch_alignment.max_rad,
    no_hook: hook <= ck.no_hook.dip_minus_pip_max_rad,
    curl_within_limit: curl <= ck.curl.max_rad,
    sideways_tilt_within_limit: Math.abs(tilt) <= ck.sideways_tilt.abs_max_rad,
    no_self_intersection: mp <= ck.self_intersection.penetration_max_m,
    within_limit_margin: lim.margin_fraction >= ck.limit_margin.min_fraction,
    thumb_palmar: thumbZ >= ck.thumb_palmar.min_z_m,
  };
  return {
    geometry: "contact-v1", provenance: "inferred_from_geometry_model", finger, pinch_type: pinchType, relaxation: relax,
    contact_state: state,
    selected_pair: { thumb_patch: sel.pa, target_patch: sel.pb, index: sel.i, thumb_bone_link: sel.S1.link, target_bone_link: sel.S2.link },
    whole_capsule_gap_m: wholeGap, permitted_bone_gap_m: gap, surface_separation_m: gap,
    patch_gap_m: sel.in1 && sel.in2 ? gap : null, patch_gap_exact: sel.in1 && sel.in2, patch_gap_sampled_m: sampled,
    thumb_point_in_patch: sel.in1, target_point_in_patch: sel.in2, thumb_contact_local: sel.l1, target_contact_local: sel.l2,
    patch_alignment_rad: align, thumb_alignment_rad: sel.a1, target_alignment_rad: sel.a2,
    contact_point_m: scale(add(sel.c.point1, sel.c.point2), 0.5), contact_direction: sel.c.dir,
    target_flexion_rad: flex, curl_rad: curl, dip_minus_pip_rad: hook, sideways_tilt_rad: tilt, thumb_min_palmar_z_m: thumbZ,
    max_penetration_m: mp, max_penetration_pair: mp > 0 ? maxLab : null, penetrating_pairs: penetrating,
    joint_limits: limits, min_limit_margin_fraction: lim.margin_fraction, limiting_joint: lim.joint, thumb_hyperextension: hyper,
    excessive_interpenetration: wholeGap < -penMax, checks: checksOut, passes_provisional_checks: Object.values(checksOut).every(Boolean),
    frames: fr,
  };
}
