// RGB-HJK Hand Lab sample (M5, adapter v2, R1): browser FK reproduces the observed INCLUDED angles where the model
// can (planar joints exactly; MCP under the labelled conditional assumption), unobservable joints stay null by default,
// and fingertips are never drawn.
import { describe, it, expect } from "vitest";
import sample from "../samples/rgbhjk_handlab.json";
import { forward } from "../src/core/kinematics";
import { dot, norm, sub, Vec3 } from "../src/core/math";
import { realPose } from "../src/ui/RealDataPanel";

const H = sample as any;
const incl = (L: (Vec3 | null)[], [a, b, c]: number[]) => {
  const u = sub(L[a]!, L[b]!), v = sub(L[c]!, L[b]!);
  return Math.acos(Math.max(-1, Math.min(1, dot(u, v) / (norm(u) * norm(v))))) * 180 / Math.PI;
};
const PLANAR = ["Thumb_MCP", "Thumb_IP", "Index_PIP", "Middle_PIP", "Ring_PIP", "Little_PIP"];
const MCP: Record<string, string> = { Index_MCP: "index", Middle_MCP: "middle", Ring_MCP: "ring", Little_MCP: "pinky" };

describe("RGB-HJK Hand Lab sample (adapter v3)", () => {
  it("declares quantity, R1 and the unresolved/conflict statuses", () => {
    expect(H.adapter).toBe("rgbhjk-adapter@3");
    expect(H.quantity).toBe("included_angle_3d_deg");
    expect(H.evidence_level).toBe("R1");
    expect(H.interpretation.I1_ids.status).toBe("CONFLICT_RESOLVED_BY_DATA");
    expect(H.interpretation.I2_block_names.status).toBe("UNRESOLVED");
    expect(H.not_inferred).toEqual(expect.arrayContaining(["thumb_cmc_flex", "thumb_cmc_abd", "index_mcp_abd", "index_dip_flex"]));
  });
  for (const t of H.trials as any[]) {
    it(`${t.label}: default pose infers nothing; conditional pose reproduces included angles`, () => {
      for (const f of t.frames.filter((_: any, i: number) => i % 4 === 0)) {
        const L0 = forward(realPose(f, false), "right").landmarks;
        for (const i of [2, 3, 4, 6, 7, 8, 10, 12, 16, 20]) expect(L0[i]).toBeNull();   // CMC/MCP not decomposed
        const L = forward(realPose(f, true), "right").landmarks;
        for (const tip of [8, 12, 16, 20]) expect(L[tip]).toBeNull();                    // DIP never drawn
        const drawn = (c: string) => H.triplets[c].every((i: number) => L[i] !== null);   // null MCP (unreachable) hides that finger
        for (const c of PLANAR) if (c in f.observed_deg && drawn(c)) expect(Math.abs(incl(L, H.triplets[c]) - f.observed_deg[c]), c).toBeLessThan(1e-3);   // sample q rounded to 1e-5 rad
        for (const [c, fing] of Object.entries(MCP)) {
          const q = f.conditional_mcp_flex_abd0[`${fing}_mcp_flex`];
          if (q === null || !(c in f.observed_deg)) continue;
          expect(Math.abs(incl(L, H.triplets[c]) - f.observed_deg[c]), c).toBeLessThan(0.02);   // grid-interpolated root
        }
      }
    });
  }
});
