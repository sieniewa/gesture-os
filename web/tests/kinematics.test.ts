// Convention checks re-run in TS (independent of fixtures).
import { describe, it, expect } from "vitest";
import { forward } from "../src/core/kinematics";
import { SPEC, JOINT_NAMES, VIS_BOUNDS as LIMITS, LEGACY_IDS } from "../src/core/spec";
import { norm, sub, Vec3 } from "../src/core/math";

const rng = (() => { let s = 42; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32); })();
const randQ = () => Object.fromEntries(JOINT_NAMES.map((n) => [n, LIMITS[n][0] + rng() * (LIMITS[n][1] - LIMITS[n][0])]));

describe("kinematic conventions (TS)", () => {
  it("preserves segment lengths for random poses, both hands, wrist on", () => {
    const ref = forward(SPEC.presets.neutral);
    const len = (r: ReturnType<typeof forward>) => SPEC.skeleton_edges.map(([a, b]) => norm(sub(r.landmarks[a] as Vec3, r.landmarks[b] as Vec3)));
    const L0 = len(ref);
    for (let i = 0; i < 200; i++) {
      const L = len(forward(randQ(), i % 2 ? "left" : "right", true));
      L.forEach((v, k) => expect(Math.abs(v - L0[k])).toBeLessThan(1e-12));
    }
  });
  it("left hand is the x-mirror of the right hand", () => {
    for (let i = 0; i < 50; i++) {
      const q = randQ();
      const r = forward(q, "right", true), l = forward(q, "left", true);
      r.landmarks.forEach((p, k) => {
        const m = l.landmarks[k]!;
        expect(Math.abs(m[0] + p![0]) + Math.abs(m[1] - p![1]) + Math.abs(m[2] - p![2])).toBeLessThan(1e-14);
      });
    }
  });
  it("positive flexion is palmar (+Z)", () => {
    const q = { ...SPEC.presets.neutral, middle_mcp_flex: 0.5 };
    expect(forward(q).landmarks[12]![2]).toBeGreaterThan(0.01);
  });
  it("joint order matches approved legacy q-ids", () => {
    expect(JOINT_NAMES.slice(0, 2)).toEqual(["thumb_cmc_abd", "thumb_cmc_flex"]);
    JOINT_NAMES.slice(0, 20).forEach((n, i) => expect(LEGACY_IDS[n]).toBe(`q${String(i).padStart(2, "0")}`));
    expect(SPEC.joints.every((j) => j.anatomical_bounds === null)).toBe(true);
  });
  it("left-hand frames are explicit reflections (det -1); no ring frame without a mount", () => {
    const det = (R: number[][]) => R[0][0] * (R[1][1] * R[2][2] - R[1][2] * R[2][1]) - R[0][1] * (R[1][0] * R[2][2] - R[1][2] * R[2][0]) + R[0][2] * (R[1][0] * R[2][1] - R[1][1] * R[2][0]);
    const l = forward(SPEC.presets.point, "left"), r = forward(SPEC.presets.point, "right");
    expect(det(l.frames.palm.R)).toBeCloseTo(-1, 12);
    expect(det(r.frames.palm.R)).toBeCloseTo(1, 12);
    expect(r.frames.R).toBeUndefined();
    expect(forward(SPEC.presets.point, "right", false, null, null, { chain: "ring", link: 0, offset_fraction: 0.5 }).frames.R).toBeDefined();
  });
  it("wrist: R = Rz(-dev) Rx(flex); radial deviation moves toward the thumb on both hands", () => {
    for (const hand of ["right", "left"] as const) {
      const base = forward(SPEC.presets.open, hand);
      const dev = forward({ ...SPEC.presets.open, wrist_flex: 0, wrist_dev: 0.3 }, hand, true);
      expect(Math.sign(dev.landmarks[9]![0] - base.landmarks[9]![0])).toBe(Math.sign(base.landmarks[4]![0]));
      const flex = forward({ ...SPEC.presets.open, wrist_flex: 0.5, wrist_dev: 0 }, hand, true);
      expect(flex.landmarks[9]![2]).toBeGreaterThan(0.02);
    }
  });
  it("missing joint invalidates only distal landmarks", () => {
    const r = forward({ ...SPEC.presets.fist, ring_dip_flex: null });
    expect(r.landmarks[15]).not.toBeNull();
    expect(r.landmarks[16]).toBeNull();
    expect(r.landmarks.filter((x) => x === null).length).toBe(1);
  });
});
