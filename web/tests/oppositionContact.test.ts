// contact-v1 (ACTIVE opposition geometry): parity with Python (spec/fixtures/opposition_contact_cases.json).
import { describe, it, expect } from "vitest";
import fx from "../../spec/fixtures/opposition_contact_cases.json";
import { evaluatePinchV1, ACTIVE_GEOMETRY } from "../src/core/oppositionContact";
import { solverBounds } from "../src/core/opposition";
import { SPEC, VARIANTS, applyVariant } from "../src/core/spec";

const specFor = (v: string | null) => (v ? applyVariant(SPEC, VARIANTS[v]) : SPEC);
const close = (a: number, b: number, tol: number, what: string) => expect(Math.abs(a - b), what).toBeLessThan(tol);

describe("contact-v1 opposition parity", () => {
  it("active geometry", () => expect(ACTIVE_GEOMETRY).toBe("contact-v1"));
  for (const c of (fx as any).cases as any[]) {
    it(c.id, () => {
      const spec = specFor(c.variant);
      const r = evaluatePinchV1(c.q, c.finger, spec, c.pinch_type, solverBounds(spec, c.bounds[0], c.bounds[1] ?? undefined), c.relax, c.checks ?? undefined)!;
      const e = c.expected;
      expect(r.geometry).toBe("contact-v1");
      expect(r.contact_state).toBe(e.contact_state);
      expect(r.selected_pair.index).toBe(e.selected_pair.index);
      for (const k of ["whole_capsule_gap_m", "permitted_bone_gap_m", "patch_gap_sampled_m", "thumb_min_palmar_z_m", "max_penetration_m"] as const)
        close(r[k] as number, e[k], 1e-9, k);
      for (const k of ["patch_alignment_rad", "thumb_alignment_rad", "target_alignment_rad", "sideways_tilt_rad", "curl_rad"] as const)
        close(r[k] as number, e[k], 1e-6, k);
      expect(r.patch_gap_exact).toBe(e.patch_gap_exact);
      expect(r.alignment_check_metric).toBe(e.alignment_check_metric);
      expect(r.normal_opposition_basis).toBe(e.normal_opposition_basis);
      close(r.normal_opposition_error_rad, e.normal_opposition_error_rad, 1e-7, "normal opposition");
      close(r.nearest_allowed_patch_distance_m, e.nearest_allowed_patch_distance_m, 1e-9, "nearest patch distance");
      r.normal_opposition_points_m.forEach((p, i) => p.forEach((v, k) => close(v, e.normal_opposition_points_m[i][k], 1e-9, "no point")));
      if (e.patch_gap_m === null) expect(r.patch_gap_m).toBeNull(); else close(r.patch_gap_m!, e.patch_gap_m, 1e-9, "patch gap");
      expect(r.thumb_point_in_patch).toBe(e.thumb_point_in_patch);
      expect(r.target_point_in_patch).toBe(e.target_point_in_patch);
      expect(r.max_penetration_pair).toBe(e.max_penetration_pair);
      expect(r.penetrating_pairs.map((x) => x.pair)).toEqual(e.penetrating_pairs.map((x: any) => x.pair));
      r.contact_point_m.forEach((v, k) => close(v, e.contact_point_m[k], 1e-9, "contact point"));
      expect(r.checks).toEqual(e.checks);
      expect(r.normal_compatibility.applicable).toBe(e.normal_compatibility.applicable);
      expect(r.normal_compatibility.within_placeholder).toBe(e.normal_compatibility.within_placeholder);
      expect(r.normal_compatibility.meaning).toBe(e.normal_compatibility.meaning);
      expect(r.geometric_feasibility.excessive_penetration).toBe(e.geometric_feasibility.excessive_penetration);
      expect(r.geometric_feasibility.invalid_collision).toBe(e.geometric_feasibility.invalid_collision);
      expect(r.geometric_feasibility.joint_boundary_dependence.joints_within_margin).toEqual(e.geometric_feasibility.joint_boundary_dependence.joints_within_margin);
      expect(r.passes_provisional_checks).toBe(e.passes_provisional_checks);
      close(r.min_limit_margin_fraction, e.min_limit_margin_fraction, 1e-9, "limit margin");
    });
  }
});
