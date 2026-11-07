// Contact-surface model: parity with Python (spec/fixtures/contact_cases.json).
import { describe, it, expect } from "vitest";
import fx from "../../spec/fixtures/contact_cases.json";
import { evaluateContact } from "../src/core/contact";
import { SPEC, VARIANTS, applyVariant } from "../src/core/spec";

const specFor = (v: string | null) => (v ? applyVariant(SPEC, VARIANTS[v]) : SPEC);
const close = (a: number, b: number, tol: number, what: string) => expect(Math.abs(a - b), what).toBeLessThan(tol);

describe("contact model parity", () => {
  for (const c of (fx as any).cases as any[]) {
    it(c.id, () => {
      const r = evaluateContact(c.q, c.finger, c.pinch_type, c.handedness, specFor(c.variant))!;
      const e = c.expected;
      expect(r.contact_state).toBe(e.contact_state);
      expect(r.nearest_bone_pair.thumb_link).toBe(e.nearest_bone_pair.thumb_link);
      expect(r.nearest_bone_pair.target_link).toBe(e.nearest_bone_pair.target_link);
      expect(r.nearest_bone_pair.permitted).toBe(e.nearest_bone_pair.permitted);
      close(r.nearest_bone_pair.gap_m, e.nearest_bone_pair.gap_m, 1e-9, "nearest gap");
      expect(r.participating_segments.length).toBe(e.participating_segments.length);
      r.permitted_pairs.forEach((p, i) => {
        const q = e.permitted_pairs[i];
        close(p.capsule_gap_m, q.capsule_gap_m, 1e-9, "gap");
        expect(p.thumb_point_in_patch).toBe(q.thumb_point_in_patch);
        expect(p.target_point_in_patch).toBe(q.target_point_in_patch);
        expect(p.thumb_contact_local.region).toBe(q.thumb_contact_local.region);
        close(p.thumb_contact_local.s, q.thumb_contact_local.s, 1e-6, "s");
        close(p.target_contact_local.phi_rad, q.target_contact_local.phi_rad, 1e-5, "phi");
        close(p.thumb_normal_vs_patch_center_rad, q.thumb_normal_vs_patch_center_rad, 1e-5, "normal");
        close(p.patch_min_distance_m, q.patch_min_distance_m, 1e-9, "patch distance");
        p.contact_point_hand_m.forEach((v, k) => close(v, q.contact_point_hand_m[k], 1e-9, "contact point"));
      });
      expect(r.collisions_excluding_permitted.map((x) => x.pair)).toEqual(e.collisions_excluding_permitted.map((x: any) => x.pair));
      close(r.diagnostics.distance_from_wrist_m, e.diagnostics.distance_from_wrist_m, 1e-9, "wrist distance");
      expect(r.provenance).toBe("inferred_from_geometry_model");
    });
  }
});
