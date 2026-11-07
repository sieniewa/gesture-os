// Experimental variants + opposition metrics: parity with Python fixtures.
import { describe, it, expect } from "vitest";
import vfx from "../../spec/fixtures/variant_parity_cases.json";
import ofx from "../../spec/fixtures/opposition_cases.json";
import { forward, Handedness } from "../src/core/kinematics";
import { SPEC, VARIANTS, applyVariant, JOINT_NAMES } from "../src/core/spec";
import { evaluatePinch } from "../src/core/opposition";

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

describe("opposition metrics parity", () => {
  for (const c of (ofx as any).cases as any[]) {
    it(c.id, () => {
      const m = evaluatePinch(c.q, c.finger, c.handedness, specFor(c.variant))!;
      const e = c.expected;
      for (const k of ["tip_separation_m", "pad_gap_m", "max_penetration_m", "min_limit_margin_fraction", "finger_total_flexion_rad", "dip_minus_pip_rad"])
        expect(Math.abs((m as any)[k] - e[k]), k).toBeLessThan(1e-9);
      for (const k of ["pad_opposition_angle_rad", "pad_facing_angle_rad"]) expect(Math.abs((m as any)[k] - e[k]), k).toBeLessThan(1e-6);
      expect(Math.abs(m.contact_sensitivity_mm_per_deg! - e.contact_sensitivity_mm_per_deg)).toBeLessThan(1e-4);
      expect(m.limiting_joint).toBe(e.limiting_joint);
      expect(m.max_penetration_pair).toBe(e.max_penetration_pair);
      expect([...m.penetrating_pairs].sort()).toEqual([...e.penetrating_pairs].sort());
      expect(m.rubric).toEqual(e.rubric);
      expect(m.natural_provisional).toBe(e.natural_provisional);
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
