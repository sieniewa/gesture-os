import { describe, it, expect } from "vitest";
import fx from "../../spec/fixtures/metrics_cases.json";
import sample from "../public/samples/synthetic_preset_tour.json";
import { evaluateSequences, frameMetrics } from "../src/core/metrics";
import { parseDataset, SchemaError } from "../src/core/schema";
import { SPEC } from "../src/core/spec";

const close = (a: number | null, b: number | null, tol: number) => {
  if (a === null || b === null) return expect(a).toBe(b);
  expect(Math.abs(a - b)).toBeLessThan(tol);
};

describe("metrics parity with Python", () => {
  const ds = parseDataset(JSON.stringify(sample));
  it("parses the synthetic sample as a comparison labelled synthetic", () => {
    expect(ds.kind).toBe("comparison");
    expect(ds.reference.provenance.kind).toBe("synthetic");
    expect(ds.prediction!.provenance.kind).toBe("synthetic");
  });
  it("aggregate and per-frame metrics match", () => {
    const ev = evaluateSequences(ds.reference, ds.prediction!);
    const a = (fx as any).aggregate;
    for (const k of ["frames", "frames_excluded", "n_joint_samples", "n_landmark_samples", "n_fingertip_samples"])
      expect((ev.aggregate as any)[k]).toBe(a[k]);
    for (const k of ["joint_mae_rad", "mpjpe_m", "fingertip_error_m"]) close((ev.aggregate as any)[k], a[k], 1e-12);
    (fx as any).per_frame.forEach((pf: any, i: number) => {
      const g: any = ev.per_frame[i];
      expect(g.excluded).toBe(pf.excluded);
      if (!pf.excluded) for (const k of ["joint_mae_rad", "mpjpe_m", "fingertip_error_m"]) close(g[k], pf[k], 1e-12);
    });
  });
  it("identical poses give zero error; missing joints are excluded and counted", () => {
    const q = SPEC.presets.fist;
    const m = frameMetrics(q, q);
    expect(m.joint_mae_rad).toBe(0);
    expect(m.n_landmarks).toBe(21);
    const m2 = frameMetrics(q, { ...q, index_pip_flex: null });
    expect(m2.n_joints).toBe(19);
    expect(m2.n_landmarks).toBe(19);
    expect(m2.n_fingertips).toBe(4);
  });
});

describe("schema validation", () => {
  it("rejects wrong units, unknown provenance and bad status", () => {
    const seq = (over: any) => JSON.stringify({ schema: "gesture-os/pose-sequence@1", units: { length: "m", angle: "rad", time: "ns" },
      handedness: "right", provenance: { kind: "synthetic" }, frames: [{ t_ns: 0, joints: {} }], ...over });
    expect(() => parseDataset(seq({}))).not.toThrow();
    expect(() => parseDataset(seq({ units: { length: "mm", angle: "rad", time: "ns" } }))).toThrow(SchemaError);
    expect(() => parseDataset(seq({ provenance: { kind: "great" } }))).toThrow(SchemaError);
    expect(() => parseDataset(seq({ frames: [{ t_ns: 0, joints: {}, status: { a: "guessed" } }] }))).toThrow(SchemaError);
    expect(() => parseDataset("{")).toThrow(SchemaError);
  });
});
