// Numerical parity: TypeScript FK vs. Python reference (fixtures from python/tools/gen_fixtures.py).
import { describe, it, expect } from "vitest";
import fixtures from "../../spec/fixtures/parity_cases.json";
import { forward, Handedness } from "../src/core/kinematics";

const TOL = (fixtures as any).tolerance_m as number;

describe("FK parity with Python reference", () => {
  const cases = (fixtures as any).cases as any[];
  it("has a representative set of cases", () => {
    expect(cases.length).toBeGreaterThan(50);
    for (const p of ["open", "fist", "point", "pinch", "spread"]) expect(cases.some((c) => c.id === `preset:${p}:left`)).toBe(true);
  });
  for (const c of cases) {
    it(c.id, () => {
      const r = forward(c.q, c.handedness as Handedness, c.wrist_enabled, c.calibration, c.root, c.ring_mount);
      let maxErr = 0;
      c.expected.landmarks.forEach((exp: number[] | null, i: number) => {
        const got = r.landmarks[i];
        if (exp === null) { expect(got, `landmark ${i} should be invalid`).toBeNull(); return; }
        expect(got, `landmark ${i} should be valid`).not.toBeNull();
        for (let k = 0; k < 3; k++) maxErr = Math.max(maxErr, Math.abs(got![k] - exp[k]));
      });
      expect(maxErr).toBeLessThan(TOL);
      expect(Object.keys(r.frames).sort()).toEqual(Object.keys(c.expected.frames).sort());
      for (const [k, f] of Object.entries<any>(c.expected.frames)) {
        for (let i = 0; i < 3; i++) {
          expect(Math.abs(r.frames[k].p[i] - f.p[i])).toBeLessThan(TOL);
          for (let j = 0; j < 3; j++) expect(Math.abs(r.frames[k].R[i][j] - f.R[i][j])).toBeLessThan(1e-9);
        }
      }
    });
  }
});
