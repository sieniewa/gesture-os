"""M4 identifiability of the thumb axis parameterisations (legacy alpha/beta/gamma vs effective axes). R0 synthetic.

  python tools/m4_axis_identifiability.py -> web/samples/m4_axis_identifiability.json, docs/reports/m4-axis-identifiability.md

A. Geometry-only Jacobians (joint angles KNOWN) of thumb landmarks 1-4 over 15 random thumb poses:
   rank, condition number, singular values, null directions, std at landmark sigma 1 mm.
B. Joint angles UNKNOWN: full fits (gesture_os.fitting) on 20 synthetic frames at landmark noise 0 / 1 / 2 mm:
   recovered value, std from the observation rows only, identifiable flag (tolerance 5 deg / 0.1 for k).
"""
from __future__ import annotations
import json, math, sys
from dataclasses import asdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.spec import load_spec  # noqa: E402
from gesture_os.thumb_variants import build_overlay  # noqa: E402
from gesture_os.effective_axes import EffectiveThumbAxes, model_for, landmark_jacobian, rank_report  # noqa: E402
from gesture_os.fitting import FitConfig, fit  # noqa: E402

D = math.radians
A0, B0, G0, K0 = D(40), D(60), D(60), 1.0


def poses(m, n, seed):
    rng = np.random.default_rng(seed)
    vb = m.spec.visualization_bounds
    js = [j for j in m.joint_names if j.startswith("thumb")]
    return [{j: float(rng.uniform(*vb[j])) for j in js} for _ in range(n)]


def jsonable(rep):
    return {k: (None if isinstance(v, float) and math.isinf(v) else v) for k, v in rep.items()} | {
        "std_at_sigma": {k: (None if math.isinf(v) else v) for k, v in rep["std_at_sigma"].items()}}


def part_a():
    out = {}
    legB = lambda th: HandModel(load_spec(variant=build_overlay("L", th[0], th[1], th[2], mcp_abd=False)))
    legE = lambda th: HandModel(load_spec(variant=build_overlay("L", th[0], th[1], th[2], mcp_abd=True, k_flex=th[3])))
    P4 = poses(legB(np.array([A0, B0, G0])), 15, 1)
    PE = poses(legE(np.array([A0, B0, G0, K0])), 15, 2)
    out["legacy_Bc_alpha_beta_gamma"] = rank_report(landmark_jacobian(legB, np.array([A0, B0, G0]), P4), ["alpha", "beta", "gamma"])
    out["legacy_Ec_alpha_beta_gamma_k"] = rank_report(landmark_jacobian(legE, np.array([A0, B0, G0, K0]), PE), ["alpha", "beta", "gamma", "k_flex"])
    PE0 = [dict(q, thumb_mcp_abd=0.0) for q in PE]
    out["legacy_Ec_x00_held_at_0"] = rank_report(landmark_jacobian(legE, np.array([A0, B0, G0, K0]), PE0), ["alpha", "beta", "gamma", "k_flex"])
    names = ["cmc_abd_zero", "axial_k", "mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl"]
    e0 = asdict(EffectiveThumbAxes.from_legacy(A0, B0, G0, 0.0))
    th = np.array([e0[n] for n in names])
    fB = lambda t: model_for(EffectiveThumbAxes(**dict(zip(names, t))), False)
    out["effective_Bc_eff"] = rank_report(landmark_jacobian(fB, th, P4), names)
    namesE = names + ["mcp_abd_tilt"]
    e1 = asdict(EffectiveThumbAxes.from_legacy(A0, B0, G0, K0))
    thE = np.array([e1[n] for n in namesE])
    fE = lambda t: model_for(EffectiveThumbAxes(**dict(zip(namesE, t))), True)
    out["effective_Ec_eff"] = rank_report(landmark_jacobian(fE, thE, PE), namesE)
    out["effective_Ec_eff_x00_held_at_0"] = rank_report(landmark_jacobian(fE, thE, PE0), namesE)
    return out


def part_b():
    rows = []
    true = EffectiveThumbAxes(mcp_tilt=D(110), mcp_incl=D(8), ip_tilt=D(95), ip_incl=D(-5))
    m = model_for(true, False)
    rng = np.random.default_rng(21)
    vb = m.spec.visualization_bounds
    js = [j for j in m.joint_names if not j.startswith("wrist")]
    Q = [{j: float(rng.uniform(*vb[j])) * 0.8 for j in js} for _ in range(20)]
    clean = np.array([m.forward({**m.preset("neutral"), **q}, "right").landmarks for q in Q])
    fitp = ("mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl")
    for noise in (0.0, 0.001, 0.002):
        obs = clean + np.random.default_rng(31).normal(0, noise, clean.shape)
        cfg = FitConfig(variant="Bc_eff", fit_cmc=fitp, sigma_landmark_m=max(noise, 0.0005))
        r = fit(obs, cfg, n_starts=2, seed=0)
        raw_fit = EffectiveThumbAxes(**{p: float(r["cmc"][p]) for p in fitp})
        can, signs = raw_fit.canonical(ref_tilt=D(100))
        qf = np.array(r["q"], float)
        for jn, sg in (("thumb_mcp_flex", signs["mcp"]), ("thumb_ip_flex", signs["ip"])):
            qf[:, r["joints"].index(jn)] *= sg
        jerr = np.degrees(np.abs(qf - np.array([[q[j] for j in r["joints"]] for q in Q])))
        thumb_idx = [i for i, j in enumerate(r["joints"]) if j.startswith("thumb")]
        rows.append({"noise_m": noise, "landmark_rmse_mm": r["landmark_rmse_m"] * 1e3, "discrete_gauge_flips": signs,
                     "params": {p: {"true_deg": math.degrees(getattr(true, p)), "fit_deg": math.degrees(getattr(can, p)),
                                    "raw_fit_deg": math.degrees(r["cmc"][p]),
                                    "std_from_data_deg": (None if not math.isfinite(r["std_from_data"][f"cmc:{p}"]) else math.degrees(r["std_from_data"][f"cmc:{p}"])),
                                    "identifiable": r["identifiable"][f"cmc:{p}"]} for p in fitp},
                     "thumb_joint_abs_err_deg": {"median": float(np.median(jerr[:, thumb_idx])), "p95": float(np.percentile(jerr[:, thumb_idx], 95)),
                                                 "max": float(jerr[:, thumb_idx].max())}})
    # legacy beta/gamma on the same clean data generated from the legacy family (incl = 0)
    leg_true = EffectiveThumbAxes.from_legacy(A0, B0, G0)
    ml = model_for(leg_true, False)
    obs_l = np.array([ml.forward({**ml.preset("neutral"), **q}, "right").landmarks for q in Q])
    rl = fit(obs_l, FitConfig(variant="Bc", fit_cmc=("beta", "gamma"), sigma_landmark_m=0.0005), n_starts=1)
    leg = {p: {"fit_deg": math.degrees(rl["cmc"][p]), "identifiable": rl["identifiable"][f"cmc:{p}"],
               "std_from_data_deg": None if not math.isfinite(rl["std_from_data"][f"cmc:{p}"]) else math.degrees(rl["std_from_data"][f"cmc:{p}"])}
           for p in ("beta", "gamma")}
    leg["beta_plus_gamma_fit_deg"] = math.degrees(rl["cmc"]["beta"] + rl["cmc"]["gamma"])
    leg["beta_plus_gamma_true_deg"] = math.degrees(B0 + G0)
    return rows, leg


def main():
    a = part_a()
    b, leg = part_b()
    out = {"schema": "gesture-os/axis-identifiability@1", "milestone": "M4", "evidence_level": "R0", "part_a": {k: jsonable(v) for k, v in a.items()},
           "part_b_effective_fit": b, "part_b_legacy_fit": leg,
           "note": "Synthetic, noise-free or Gaussian landmark noise; idealised geometry. Identifiability judged from observation rows only."}
    (ROOT / "web/samples/m4_axis_identifiability.json").write_text(json.dumps(out, indent=1))
    L = ["# M4: identifiability of thumb axis parameterisations (generated by `python/tools/m4_axis_identifiability.py`)", "",
         "> R0 synthetic. Thumb landmarks 1–4, idealised intersecting axes, isotropic landmark noise. Not evidence about real hands.", "",
         "## A. Geometry only (joint angles known), 15 random thumb poses", "",
         "| parameterisation | params | rank | condition number (non-null) | null directions | std at σ = 1 mm (deg or unit) |", "|---|---:|---:|---:|---|---|"]
    for k, r in a.items():
        nd = "; ".join("(" + ", ".join(f"{n} {v:+.2f}" for n, v in d.items() if abs(v) > 0.05) + ")" for d in r["null_directions"]) or "—"
        sd = ", ".join(f"{n} {'∞' if math.isinf(v) else (f'{math.degrees(v):.3f}°' if 'k' not in n else f'{v:.4f}')}" for n, v in r["std_at_sigma"].items())
        L.append(f"| {k} | {r['n_params']} | {r['rank']} | {r['condition_number']:.1f} | {nd} | {sd} |")
    L += ["", "## B. Joint angles unknown: fit 20 frames (Bc_eff; true mcp_tilt 110°, mcp_incl 8°, ip_tilt 95°, ip_incl −5°)", "",
          "| noise | RMSE mm | " + " | ".join(f"{p}: fit ° (std °, ident.)" for p in b[0]["params"]) + " | discrete-gauge flips | thumb joint err median / p95 / max ° |",
          "|---:|---:|" + "---|" * len(b[0]["params"]) + "---|---|"]
    for r in b:
        cells = [f"{v['fit_deg']:.2f} ({'∞' if v['std_from_data_deg'] is None else f'{v['std_from_data_deg']:.2f}'}, {'yes' if v['identifiable'] else 'NO'})" for v in r["params"].values()]
        fl = ", ".join(k for k, v in r["discrete_gauge_flips"].items() if v < 0) or "none"
        e = r["thumb_joint_abs_err_deg"]
        L.append(f"| {r['noise_m'] * 1e3:.0f} mm | {r['landmark_rmse_mm']:.2f} | " + " | ".join(cells) +
                 f" | {fl} | {e['median']:.2f} / {e['p95']:.2f} / {e['max']:.2f} |")
    L += ["", "Legacy fit of (β, γ) on noise-free legacy-family data: " +
          f"β {leg['beta']['fit_deg']:.1f}° (identifiable: {leg['beta']['identifiable']}), γ {leg['gamma']['fit_deg']:.1f}° "
          f"(identifiable: {leg['gamma']['identifiable']}); β+γ = {leg['beta_plus_gamma_fit_deg']:.3f}° vs true {leg['beta_plus_gamma_true_deg']:.1f}°.", "",
          "Interpretation: β and γ are an exact gauge pair for Bc (only β+γ is observable); α is an exact gauge of the CMC abduction zero "
          "when joint angles are unknown. The effective representation fits the observable hinge-axis directions instead. "
          "Fitted axes are reported after resolving the exact discrete gauge (tilt, incl, q) ~ (tilt+180°, −incl, −q); "
          "the 'flips' column shows where the raw optimum was the mirrored representative. Large max joint errors are isolated "
          "frames (see p95) in near-singular thumb configurations."]
    (ROOT / "docs/reports/m4-axis-identifiability.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
