// Real external data sample (RGB-HJK, R1): the browser FK of each fitted pose reproduces the Python model-predicted
// interior angles (cross-language observation-model parity), unobserved DIP joints stay null (fingertips not drawn),
// and no joint angle is invented.
import { describe, it, expect } from "vitest";
import sample from "../samples/rgbhjk_handlab.json";
import { forward, JointValues } from "../src/core/kinematics";
import { SPEC } from "../src/core/spec";
import { dot, norm, sub, Vec3 } from "../src/core/math";

const H = sample as any;
const DEF: Record<string, [number, number, number]> = {
  Thumb_CMC: [0, 1, 2], Thumb_MCP: [1, 2, 3], Thumb_IP: [2, 3, 4], Index_MCP: [0, 5, 6], Index_PIP: [5, 6, 7],
  Middle_MCP: [0, 9, 10], Middle_PIP: [9, 10, 11], Ring_MCP: [0, 13, 14], Ring_PIP: [13, 14, 15], Little_MCP: [0, 17, 18], Little_PIP: [17, 18, 19],
};
const interior = (L: (Vec3 | null)[], [a, b, c]: [number, number, number]) => {
  const u = sub(L[a]!, L[b]!), v = sub(L[c]!, L[b]!);
  return Math.acos(Math.max(-1, Math.min(1, dot(u, v) / (norm(u) * norm(v))))) * 180 / Math.PI;
};

describe("RGB-HJK Hand Lab sample", () => {
  it("is labelled R1 with its interpretation status", () => {
    expect(H.evidence_level).toBe("R1");
    expect(H.source.licence).toBe("CC BY 4.0");
    expect(H.interpretation.I2_block_to_grasp.status).toBe("UNVERIFIED");
    expect(H.unobserved_joints).toEqual(expect.arrayContaining(["index_dip_flex", "pinky_dip_flex"]));
  });
  for (const t of H.trials as any[]) {
    it(`block ${t.block}: browser FK reproduces predicted angles; fingertips not drawn`, () => {
      for (const f of t.frames.filter((_: any, i: number) => i % 4 === 0)) {
        const q: JointValues = {};
        for (const j of SPEC.joints) q[j.name] = j.name.startsWith("wrist") ? 0 : null;
        Object.assign(q, H.assumed, f.q);
        for (const j of H.unobserved_joints) q[j] = null;
        const L = forward(q, "right").landmarks;
        for (const tip of [8, 12, 16, 20]) expect(L[tip]).toBeNull();          // DIP unobserved -> tip invalid
        expect(L[4]).not.toBeNull();                                              // thumb fully observed
        for (const [c, def] of Object.entries(DEF)) {
          if (!(c in f.observed_deg)) continue;
          const predicted = f.observed_deg[c] + f.residual_deg[c];               // python: residual = model - observed
          expect(Math.abs(interior(L, def) - predicted), c).toBeLessThan(0.02);   // sample rounded to 0.01 deg
        }
      }
    });
  }
});
