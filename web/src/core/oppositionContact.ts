// Port of python/gesture_os/opposition_contact.py: opposition evaluation on the unified capsule + contact-patch geometry
// ("contact-v1", opposition revision 6 — the ACTIVE geometry; angular check contact-v1/normal-opposition@1). evaluatePinch() in opposition.ts is the LEGACY sphere-v0
// evaluation, kept only for historical results. Contact is inferred from rigid capsules (no soft tissue), never measured.
// Parity: tests/oppositionContact.test.ts against spec/fixtures/opposition_contact_cases.json.
import { HandSpec, SPEC, visBounds } from "./spec";
import { forward, JointValues } from "./kinematics";
import { basisFrom, dot, norm, scale, sub, add, Vec3 } from "./math";
import { OPP_PARAMS, CHAIN_LM, segmentDistance, movingJoints, PinchType, Relax, JointLimit } from "./opposition";
import { CONTACT_CFG, BoneFrame, boneFrame, ContactSurface, capsuleContact, LocalPoint } from "./contact";

export const ACTIVE_GEOMETRY: string = OPP_PARAMS.geometry.active;
export const NORMAL_OPPOSITION_METRIC = "contact-v1/normal-opposition@1";
export const PATCH_CENTRE_METRIC = "contact-v1/patch-centre-offset@1";
export const NO_ANGULAR_CHECK = "none";   // revision 7: pass/fail purely geometric; angles are diagnostics
const wrapA = (a: number) => ((((a + Math.PI) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) - Math.PI;

/** Exact closest point of a patch to x and the outward normal there (mirrors python project_to_patch). */
export function projectToPatch(S: ContactSurface, f: BoneFrame, x: Vec3): [Vec3, Vec3] {
  const p = S.params, r = f.r;
  if (S.kind === "side") {
    const L = sub(f.B, f.A), Ln = norm(L);
    const s = Math.min(Math.max(dot(sub(x, f.A), L) / (Ln * Ln), p.s_min), p.s_max);
    const axis = add(f.A, scale(L, s));
    let v = sub(x, axis);
    v = sub(v, scale(f.t, dot(v, f.t)));
    let phi = norm(v) > 1e-15 ? Math.atan2(dot(v, f.b), dot(v, f.n)) : p.phi_center;
    const d = wrapA(phi - p.phi_center);
    phi = p.phi_center + Math.max(-p.phi_half_width, Math.min(p.phi_half_width, d));
    const nrm = add(scale(f.n, Math.cos(phi)), scale(f.b, Math.sin(phi)));
    return [add(axis, scale(nrm, r)), nrm];
  }
  let u = sub(x, f.B);
  const nu = norm(u);
  u = nu < 1e-15 ? f.t : scale(u, 1 / nu);
  const ang = Math.acos(Math.max(-1, Math.min(1, dot(u, f.t))));
  const cone = p.cone_half_angle;
  if (ang > cone) {
    let w = sub(u, scale(f.t, dot(u, f.t)));
    w = norm(w) < 1e-15 ? f.n : scale(w, 1 / norm(w));
    u = add(scale(f.t, Math.cos(cone)), scale(w, Math.sin(cone)));
  }
  return [add(f.B, scale(u, r)), u];
}

export function nearestPatchPoints(S1: ContactSurface, f1: BoneFrame, S2: ContactSurface, f2: BoneFrame, iters = 200, tol = 1e-13) {
  const P1 = S1.sample(f1), P2 = S2.sample(f2);
  let bi = 0, bj = 0, bd = Infinity;
  for (let i = 0; i < P1.length; i++) for (let j = 0; j < P2.length; j++) { const d = norm(sub(P1[i], P2[j])); if (d < bd) { bd = d; bi = i; bj = j; } }
  void bi;
  let p2 = P2[bj];
  let [p1, n1] = projectToPatch(S1, f1, p2);
  let k = 0;
  for (k = 1; k <= iters; k++) {
    const [p2n] = projectToPatch(S2, f2, p1);
    const [p1n, n1n] = projectToPatch(S1, f1, p2n);
    const done = norm(sub(p1n, p1)) < tol && norm(sub(p2n, p2)) < tol;
    p1 = p1n; p2 = p2n; n1 = n1n;
    if (done) break;
  }
  const [p2f, n2] = projectToPatch(S2, f2, p1);
  return { p1, p2: p2f, n1, n2, distance_m: norm(sub(p2f, p1)), iterations: k };
}
const LONG = ["index", "middle", "ring", "pinky"];
const unit = (v: Vec3) => scale(v, 1 / norm(v));
const angle = (a: Vec3, b: Vec3) => Math.acos(Math.max(-1, Math.min(1, dot(unit(a), unit(b)))));

export function effectiveChecksV1(type: PinchType, checks?: any): any {
  const ck: any = {};
  for (const [k, v] of Object.entries(OPP_PARAMS.checks)) if (k !== "normal_mismatch" && k !== "facing") ck[k] = JSON.parse(JSON.stringify(v));
  const c1 = OPP_PARAMS.checks_contact_v1;
  ck.surface_contact = JSON.parse(JSON.stringify(c1.surface_contact));
  ck.patch_alignment = { max_rad: c1.patch_alignment.max_rad_by_pinch_type[type], definition: c1.patch_alignment.definition, metric_id: PATCH_CENTRE_METRIC };
  ck.normal_opposition = { max_rad: c1.normal_opposition.max_rad_by_pinch_type[type], definition: c1.normal_opposition.definition, metric_id: NORMAL_OPPOSITION_METRIC };
  ck.alignment_check = { metric: c1.alignment_check_metric };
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
  normal_opposition_error_rad: number; normal_opposition_basis: "capsule_contact" | "nearest_allowed_patch_points";
  nearest_allowed_patch_distance_m: number; alignment_check_metric: string; normal_opposition_points_m: [Vec3, Vec3];
  geometric_feasibility: {
    patch_membership: { thumb_point_in_patch: boolean; target_point_in_patch: boolean; contact_state: string };
    patch_to_patch_gap_m: number | null; permitted_bone_gap_m: number; nearest_allowed_patch_distance_m: number;
    excessive_penetration: boolean; whole_capsule_gap_m: number; invalid_collision: boolean; max_collision_penetration_m: number;
    contact_location: { thumb_segment: string; thumb_local: LocalPoint; target_segment: string; target_local: LocalPoint };
    joint_boundary_dependence: { limiting_joint: string; min_margin_fraction: number; joints_within_margin: string[] };
  };
  normal_compatibility: { metric_id: string; error_rad: number; basis: string; applicable: boolean; meaning: string;
    placeholder_max_rad: number; within_placeholder: boolean | null; independent_evidence_of_natural_contact: false };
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
  let nop: { err: number; basis: "capsule_contact" | "nearest_allowed_patch_points"; dist: number; pts: [Vec3, Vec3] };
  if (sel.in1 && sel.in2) {
    const n1 = sel.c.dir, n2 = scale(sel.c.dir, -1);
    nop = { err: Math.acos(Math.max(-1, Math.min(1, -dot(n1, n2)))), basis: "capsule_contact", dist: sel.c.gap_m, pts: [sel.c.point1, sel.c.point2] };
  } else {
    const r = nearestPatchPoints(sel.S1, sel.f1, sel.S2, sel.f2);
    nop = { err: Math.acos(Math.max(-1, Math.min(1, -dot(r.n1, r.n2)))), basis: "nearest_allowed_patch_points", dist: r.distance_m, pts: [r.p1, r.p2] };
  }
  const useNO = ck.alignment_check.metric === NORMAL_OPPOSITION_METRIC;
  const gap = sel.c.gap_m;
  const checksOut = {
    contact_on_permitted_patches: state === "allowed_contact",
    surface_contact: Math.abs(gap - (ck.surface_contact.target_m ?? 0)) <= ck.surface_contact.abs_max_m,
    ...(useNO ? { normal_opposition: nop.err <= ck.normal_opposition.max_rad }
      : ck.alignment_check.metric === PATCH_CENTRE_METRIC ? { patch_alignment: align <= ck.patch_alignment.max_rad } : {}),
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
    normal_opposition_error_rad: nop.err, normal_opposition_basis: nop.basis, nearest_allowed_patch_distance_m: nop.dist,
    geometric_feasibility: {
      patch_membership: { thumb_point_in_patch: sel.in1, target_point_in_patch: sel.in2, contact_state: state },
      patch_to_patch_gap_m: sel.in1 && sel.in2 ? gap : null, permitted_bone_gap_m: gap, nearest_allowed_patch_distance_m: nop.dist,
      excessive_penetration: wholeGap < -penMax, whole_capsule_gap_m: wholeGap,
      invalid_collision: mp > ck.self_intersection.penetration_max_m, max_collision_penetration_m: mp,
      contact_location: { thumb_segment: sel.pa, thumb_local: sel.l1, target_segment: sel.pb, target_local: sel.l2 },
      joint_boundary_dependence: { limiting_joint: lim.joint, min_margin_fraction: lim.margin_fraction,
        joints_within_margin: limits.filter((x) => x.margin_fraction < ck.limit_margin.min_fraction).map((x) => x.joint) },
    },
    normal_compatibility: (() => {
      const applicable = nop.basis === "nearest_allowed_patch_points";
      return { metric_id: NORMAL_OPPOSITION_METRIC, error_rad: nop.err, basis: nop.basis, applicable,
        meaning: applicable ? "near-contact geometry: angle between outward normals at the nearest allowed-patch points (potential compatibility, not proof of contact)"
          : "NOT INFORMATIVE: at exact on-patch capsule contact the nearest-surface construction makes the normals opposed (0 by construction)",
        placeholder_max_rad: ck.normal_opposition.max_rad, within_placeholder: applicable ? nop.err <= ck.normal_opposition.max_rad : null,
        independent_evidence_of_natural_contact: false as const };
    })(),
    alignment_check_metric: ck.alignment_check.metric, normal_opposition_points_m: nop.pts,
    contact_point_m: scale(add(sel.c.point1, sel.c.point2), 0.5), contact_direction: sel.c.dir,
    target_flexion_rad: flex, curl_rad: curl, dip_minus_pip_rad: hook, sideways_tilt_rad: tilt, thumb_min_palmar_z_m: thumbZ,
    max_penetration_m: mp, max_penetration_pair: mp > 0 ? maxLab : null, penetrating_pairs: penetrating,
    joint_limits: limits, min_limit_margin_fraction: lim.margin_fraction, limiting_joint: lim.joint, thumb_hyperextension: hyper,
    excessive_interpenetration: wholeGap < -penMax, checks: checksOut, passes_provisional_checks: Object.values(checksOut).every(Boolean),
    frames: fr,
  };
}
