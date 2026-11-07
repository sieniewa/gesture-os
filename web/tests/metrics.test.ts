import { describe, it, expect } from "vitest";
import fx from "../../spec/fixtures/metrics_cases.json";
import sample from "../samples/synthetic_preset_tour.json";
import { evaluateSequences, frameMetrics, percentile, pckAuc, procrustesAlign } from "../src/core/metrics";
import { rot, matvec, Vec3 } from "../src/core/math";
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
  it("proposed v1 session metrics match (every numeric field)", () => {
    const ev = evaluateSequences(ds.reference, ds.prediction!);
    expect(ev.metric_versions).toEqual((fx as any).metric_versions);
    const cmp = (got: any, exp: any, path: string) => {
      if (exp === null || typeof exp !== "object") {
        if (typeof exp === "number" && typeof got === "number") expect(Math.abs(got - exp), path).toBeLessThan(1e-9);
        else expect(got, path).toEqual(exp);
        return;
      }
      if (Array.isArray(exp)) { expect(got).toEqual(exp); return; }
      for (const k of Object.keys(exp)) cmp(got[k], exp[k], `${path}.${k}`);
    };
    cmp(ev.v1, (fx as any).v1, "v1");
    (fx as any).per_frame.forEach((pf: any, i: number) => {
      const g: any = ev.per_frame[i];
      expect(g.v1_excluded).toBe(pf.v1_excluded);
      if (!pf.v1_excluded) { close(g.v1_mpjpe_root_relative_mm, pf.v1_mpjpe_root_relative_mm, 1e-9); expect(g.v1_n_pairs).toBe(pf.v1_n_pairs); }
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
    expect(() => parseDataset(seq({ model: { version: "0.4.1" } }))).toThrow(/convert_sequence/);
    expect(() => parseDataset(seq({ model: { version: "0.4.1" }, joint_conventions: { mcp_abd: "signed_ulnar_positive" } }))).not.toThrow();
  });
});

describe("metric helpers", () => {
  it("percentile is numpy-linear", () => {
    expect(percentile([1, 2, 3, 4], 50)).toBeCloseTo(2.5, 15);
    expect(percentile([3, 1, 2], 95)).toBeCloseTo(2.9, 15);
    expect(percentile([], 50)).toBeNull();
  });
  it("PCK-AUC trapezoid", () => {
    expect(pckAuc([0, 0], 2)).toBeCloseTo(1, 15);
    expect(pckAuc([0.025], 1)).toBeCloseTo(25.5 / 50, 15);
  });
  it("Procrustes recovers a similarity transform", () => {
    const X: Vec3[] = Array.from({ length: 21 }, (_, i) => [Math.sin(i) * 0.05, Math.cos(1.7 * i) * 0.04, Math.sin(0.3 * i * i) * 0.03]);
    const R = (v: Vec3) => matvec(rot("z", 0.7), matvec(rot("x", -0.3), v));
    const Y = X.map((p) => { const r = R(p); return [1.3 * r[0] + 0.1, 1.3 * r[1] - 0.2, 1.3 * r[2] + 0.05] as Vec3; });
    const A = procrustesAlign(Y, X)!;
    A.forEach((p, i) => p.forEach((v, k) => expect(Math.abs(v - X[i][k])).toBeLessThan(1e-12)));
    expect(procrustesAlign(X.slice(0, 2), X.slice(0, 2))).toBeNull();
    const rigid = procrustesAlign(Y, X, false)!;                 // rigid cannot remove the 1.3 scale
    expect(rigid.some((p, i) => Math.abs(p[0] - X[i][0]) > 1e-4)).toBe(true);
    const Z = X.map((p) => { const r = R(p); return [r[0] + 0.1, r[1] - 0.2, r[2] + 0.05] as Vec3; });
    procrustesAlign(Z, X, false)!.forEach((p, i) => p.forEach((v, k) => expect(Math.abs(v - X[i][k])).toBeLessThan(1e-12)));
  });
});
