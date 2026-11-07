// Experimental variants + opposition metrics: parity with Python fixtures.
import { describe, it, expect } from "vitest";
import vfx from "../../spec/fixtures/variant_parity_cases.json";
import ofx from "../../spec/fixtures/opposition_cases.json";
import { forward, Handedness } from "../src/core/kinematics";
import { SPEC, VARIANTS, applyVariant, JOINT_NAMES } from "../src/core/spec";
import { evaluatePinch, solverBounds } from "../src/core/opposition";

const specFor = (vid: string | null) => (vid ? applyVariant(SPEC, VARIANTS[vid]) : SPEC);

describe("variant overlays", () => {
  it("never change canonical joint indices", () => {
    for (const v of Object.values(VARIANTS)) {
      const s = applyVariant(SPEC, v);
      expect(s.joints.slice(0, 22).map((j) => j.name)).toEqual(JOINT_NAMES);
      s.joints.slice(22).forEach((j, k) => { expect(j.index).toBe(22 + k); expect(j.experimental).toBe(true); });
    }
  });
  for (const c of (vfx as any).cases as any[]) {
    it(`FK parity ${c.id}`, () => {
      const r = forward(c.q, c.handedness as Handedness, false, null, null, null, specFor(c.variant));
      c.expected.landmarks.forEach((e: number[] | null, i: number) => {
        if (e === null) { expect(r.landmarks[i]).toBeNull(); return; }
        for (let k = 0; k < 3; k++) expect(Math.abs(r.landmarks[i]![k] - e[k])).toBeLessThan(1e-9);
      });
    });
  }
});

describe("opposition metrics parity (revision 3)", () => {
  for (const c of (ofx as any).cases as any[]) {
    it(c.id, () => {
      const spec = specFor(c.variant);
      const b = solverBounds(spec, c.bounds[0], c.bounds[1] ?? undefined);
      const m = evaluatePinch(c.q, c.finger, "right", spec, true, c.pinch_type, b, c.relax, undefined, c.pad_scale ?? 1)!;
      const e = c.expected;
      for (const k of ["tip_separation_m", "surface_separation_m", "max_penetration_m", "min_limit_margin_fraction", "curl_rad",
        "finger_total_flexion_rad", "dip_minus_pip_rad", "sideways_tilt_rad", "thumb_min_palmar_z_m"])
        expect(Math.abs((m as any)[k] - e[k]), k).toBeLessThan(1e-9);
      for (const k of ["normal_mismatch_rad", "pad_facing_angle_rad"]) expect(Math.abs((m as any)[k] - e[k]), k).toBeLessThan(1e-6);
      expect(Math.abs(m.contact_sensitivity_mm_per_deg! - e.contact_sensitivity_mm_per_deg)).toBeLessThan(1e-4);
      expect(m.limiting_joint).toBe(e.limiting_joint);
      expect(m.max_penetration_pair).toBe(e.max_penetration_pair);
      expect(m.penetrating_pairs.map((p) => p.pair).sort()).toEqual(e.penetrating_pairs.map((p: any) => p.pair).sort());
      expect(m.joint_limits.map((x) => x.joint)).toEqual(e.joint_limits.map((x: any) => x.joint));
      m.joint_limits.forEach((x, i) => { expect(Math.abs(x.margin_rad - e.joint_limits[i].margin_rad)).toBeLessThan(1e-9); expect(x.nearer_bound).toBe(e.joint_limits[i].nearer_bound); });
      expect(Object.keys(m.thumb_hyperextension).sort()).toEqual(Object.keys(e.thumb_hyperextension).sort());
      for (const side of Object.keys(e.pad_frames)) for (const ax of ["n", "t", "b"])
        (m.pad_frames[side] as any)[ax].forEach((v: number, i: number) => expect(Math.abs(v - e.pad_frames[side][ax][i])).toBeLessThan(1e-6));
      expect(m.checks).toEqual(e.checks);
      expect(m.passes_provisional_checks).toBe(e.passes_provisional_checks);
    });
  }
});

import { segmentDistance } from "../src/core/opposition";
describe("segment distance edge cases", () => {
  it("parallel, crossing, collinear gap, degenerate points", () => {
    expect(segmentDistance([0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0])).toBeCloseTo(1, 12);
    expect(segmentDistance([0, 0, 0], [1, 0, 0], [0.5, -1, 1], [0.5, 1, 1])).toBeCloseTo(1, 12);
    expect(segmentDistance([0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0])).toBeCloseTo(1, 12);
    expect(segmentDistance([0, 0, 0], [0, 0, 0], [0, 2, 0], [0, 3, 0])).toBeCloseTo(2, 12);
    expect(segmentDistance([0, 2, 0], [0, 3, 0], [0, 0, 0], [0, 0, 0])).toBeCloseTo(2, 12);
    expect(segmentDistance([1, 0, 0], [1, 0, 0], [0, 0, 0], [0, 0, 0])).toBeCloseTo(1, 12);
  });
});
