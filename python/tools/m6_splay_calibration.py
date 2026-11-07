"""M6 neutral-splay calibration study (R1; calibration study only — the canonical geometry is NOT changed).

  python tools/m6_splay_calibration.py --root "<RGB-HJK dataset dir>" [--bham <scratch>/bham_subset/B002]
Writes web/samples/m6_splay_calibration.json and docs/reports/m6-splay-calibration.md.

Variants (per long finger f; delta = in-plane neutral-splay offset, implemented EXACTLY as a constant MCP abduction offset):
  S0  legacy neutral splay (delta = 0)
  S1  one calibrated delta_f per finger (pooled over training subjects)
  S2  participant-specific delta_{f,s}, shrunk toward S1 (prior sd 5 deg)
  S3  S2 + an effective-axis adjustment — estimated only if identifiable (see identifiability argument in the report)

Observation model: RGB-HJK 3D included angle at the MCP (wrist, MCP, PIP landmarks). With per-frame MCP flexion free and
abduction unobserved, an observation y is reproduced exactly whenever y <= E(delta) = max over flexion of the model's
included angle; otherwise the residual is y - E(delta). Hence the data constrain delta only through the upper envelope.
"""
from __future__ import annotations
import argparse, glob, json, math, os, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.datasets import rgbhjk as R  # noqa: E402

D, Rd = math.degrees, math.radians
FINGERS = {"Index_MCP": "index", "Middle_MCP": "middle", "Ring_MCP": "ring", "Little_MCP": "pinky"}
DELTAS = np.radians(np.arange(-30.0, 30.01, 0.25))
PRIOR_SD = Rd(5.0)


def envelopes(model):
    """E_f(delta): max over flexion of the MCP included angle with abduction = delta (FK, grid + refinement)."""
    im = R.IncludedAngleModel(model)
    flex = np.radians(np.arange(-40.0, 60.01, 1.0))
    out = {}
    for col, f in FINGERS.items():
        E = []
        for d in DELTAS:
            y = im.mcp_curve(f, flex, float(d))
            k = int(np.argmax(y))
            fine = np.linspace(flex[max(k - 1, 0)], flex[min(k + 1, len(flex) - 1)], 21)
            E.append(float(np.max(im.mcp_curve(f, fine, float(d)))))
        out[col] = np.array(E)
    return out


def residual(obs, E):
    return np.maximum(0.0, obs - E)


def fit_delta(obs, Ecurve, prior_mean=0.0, prior_sd=None):
    """argmin_delta sum residual^2 (+ (delta - prior)^2 / prior_sd^2 * n_eff) on the grid; returns delta and the
    'identified interval' (all deltas within 1 % of the best data loss) which exposes envelope-only identifiability."""
    loss_data = np.array([np.sum(residual(obs, e) ** 2) for e in Ecurve])
    loss = loss_data.copy()
    if prior_sd is not None:
        loss = loss + (DELTAS - prior_mean) ** 2 / prior_sd ** 2 * (np.sum(residual(obs, Ecurve[len(Ecurve) // 2]) > 0) * Rd(1.0) ** 2 + 1e-12)
    else:
        loss = loss + 1e-9 * DELTAS ** 2                         # tie-break toward the legacy geometry (smallest change)
    i = int(np.argmin(loss))
    ok = loss_data <= loss_data.min() * 1.01 + 1e-15
    return float(DELTAS[i]), [float(D(DELTAS[ok].min())), float(D(DELTAS[ok].max()))]


def evaluate(obs, E, sigma):
    r = residual(obs, E)
    return {"rms_exceedance_deg": float(D(np.sqrt(np.mean(r ** 2)))), "frac_beyond_3sigma": float(np.mean(r > 3 * sigma)), "n": int(len(obs))}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--bham", default=None)
    ap.add_argument("--hz", type=float, default=5.0); a = ap.parse_args()
    model = HandModel()
    Ecur = envelopes(model)
    data = {}
    for p in sorted(glob.glob(os.path.join(a.root, "Processed", "Subject*.xlsx"))):
        import openpyxl
        rows = list(openpyxl.load_workbook(p, read_only=True, data_only=True)["Data"].iter_rows(values_only=True))
        fr = R.rows_from_table(list(rows[0]), rows[1:])
        last, keep = {}, []
        for f in fr:
            k = (f["observed_block_id"], f["observed_repetition_id"])
            if f["angles_rad"] and (k not in last or f["t_ns"] - last[k] >= 1e9 / a.hz):
                keep.append(f); last[k] = f["t_ns"]
        data[os.path.basename(p)[7:9]] = keep
    subj = sorted(data)
    sigma = Rd(1.0)
    res = {"S0": {}, "S1": {}, "S2": {}, "S3": {}}
    params = {"S1": {}, "S2": {}}
    noise = {}
    i0 = int(np.argmin(np.abs(DELTAS)))
    for col in FINGERS:
        E = Ecur[col]
        y = {s: np.array([f["angles_rad"][col] for f in data[s] if col in f["angles_rad"]]) for s in subj}
        rep = {s: np.array([f["observed_repetition_id"] for f in data[s] if col in f["angles_rad"]]) for s in subj}
        # S0 and S1: leave-one-subject-out
        loso0, loso1, d1 = [], [], {}
        for s in subj:
            tr = np.concatenate([y[t] for t in subj if t != s])
            d, interval = fit_delta(tr, E)
            d1[s] = {"delta_deg": D(d), "identified_interval_deg": interval}
            loso0.append(evaluate(y[s], E[i0], sigma)); loso1.append(evaluate(y[s], E[int(np.argmin(np.abs(DELTAS - d)))], sigma))
        dall, interval_all = fit_delta(np.concatenate([y[s] for s in subj]), E)
        params["S1"][col] = {"delta_all_subjects_deg": D(dall), "identified_interval_deg": interval_all, "loso_fold_deltas_deg": d1}
        # S2: participant-specific, repetitions 1-3 train, 4-5 test, shrunk toward the pooled S1 of the OTHER subjects
        rep2, rep1, rep0, ds = [], [], [], {}
        for s in subj:
            tr, te = y[s][rep[s] <= 3], y[s][rep[s] >= 4]
            prior = Rd(d1[s]["delta_deg"])
            d, interval = fit_delta(tr, E, prior, PRIOR_SD)
            ds[s] = {"delta_deg": D(d), "identified_interval_deg": interval, "prior_deg": D(prior), "n_train": int(len(tr)), "n_test": int(len(te))}
            rep2.append(evaluate(te, E[int(np.argmin(np.abs(DELTAS - d)))], sigma))
            rep1.append(evaluate(te, E[int(np.argmin(np.abs(DELTAS - prior)))], sigma))
            rep0.append(evaluate(te, E[i0], sigma))
        params["S2"][col] = ds
        agg = lambda L: {"rms_exceedance_deg_mean": float(np.mean([x["rms_exceedance_deg"] for x in L])),
                         "frac_beyond_3sigma_mean": float(np.mean([x["frac_beyond_3sigma"] for x in L])), "n_folds": len(L)}
        res["S0"][col] = {"loso": agg(loso0), "heldout_reps": agg(rep0)}
        res["S1"][col] = {"loso": agg(loso1), "heldout_reps": agg(rep1)}
        res["S2"][col] = {"heldout_reps": agg(rep2)}
        # estimator-noise sensitivity: add N(0, s) to all observations and refit S1 (pooled), and a trimmed variant
        rng = np.random.default_rng(0)
        allo = np.concatenate([y[s] for s in subj])
        noise[col] = {f"sigma_{k}deg": D(fit_delta(np.clip(allo + rng.normal(0, Rd(k), allo.shape), 0, math.pi), E)[0]) for k in (0.5, 1.0, 2.0)}
        noise[col]["trimmed_top_1pct"] = D(fit_delta(allo[allo <= np.quantile(allo, 0.99)], E)[0])
        noise[col]["trimmed_top_5pct"] = D(fit_delta(allo[allo <= np.quantile(allo, 0.95)], E)[0])
        noise[col]["frac_obs_ge_179_5deg"] = float(np.mean(allo >= Rd(179.5)))
        noise[col]["frac_obs_eq_180deg"] = float(np.mean(allo >= Rd(180.0) - 1e-12))
        noise[col]["subjects_with_obs_ge_179_5deg"] = int(sum(np.any(y[s] >= Rd(179.5)) for s in subj))
    res["S3"] = {"estimated": False,
                 "reason": "not identifiable: with per-frame flexion free and abduction unobserved, every MCP geometry parameter enters the "
                           "likelihood only through the scalar envelope E = max_flex(included angle); one scalar per finger cannot identify a "
                           "splay offset AND an axis adjustment (rank <= 1 per finger). Not estimated, per directive."}
    bham = bham_static_splay(a.bham, model) if a.bham else None
    out = {"schema": "gesture-os/splay-calibration@1", "milestone": "M6", "evidence_level": "R1", "adapter": R.ADAPTER_VERSION,
           "subjects": subj, "sigma_obs_deg": D(sigma), "prior_sd_deg_S2": D(PRIOR_SD),
           "delta_convention": "delta = constant MCP abduction offset in the stored legacy sign (+ = toward the little finger for every finger); "
                               "equivalent to rotating the finger's neutral rest direction in the palm plane",
           "model_envelope_at_delta0_deg": {c: D(Ecur[c][i0]) for c in FINGERS}, "results": res, "parameters": params,
           "noise_sensitivity_S1_delta_deg": noise, "bham_static_splay": bham,
           "canonical_geometry_changed": False,
           "disclaimer": "Calibration study on MediaPipe-derived included angles (R1). Splay offsets are indistinguishable from a constant unobserved "
                         "MCP abduction; they are not anatomical measurements and do not change ROM or the canonical geometry."}
    (ROOT / "web/samples/m6_splay_calibration.json").write_text(json.dumps(out, indent=1))
    report(out)
    print("done")


def bham_static_splay(subset, model):
    """In-plane angle between the wrist->metacarpal-head line and the metacarpal-head->proximal-phalanx-marker line at the
    BHaM static calibration pose (skin markers on the dorsum; left hand reflected). Compared with the model's neutral
    angle between wrist->MCP and MCP->PIP. One participant; R1."""
    z = np.load(subset + ".npz"); meta = json.load(open(subset + ".json"))
    mk = meta["tasks"]["Static_Calibration"]["FilteredTrajectories"]["attrs"]["Markers"]
    st = np.nanmean(z["Static_Calibration/FilteredTrajectories"][:, 2:].reshape(-1, len(mk), 3), axis=0) / 1000.0
    S = np.array([-1.0, 1, 1])                                   # B002 = left hand (M5) -> explicit reflection
    st = st * S
    g = lambda n: st[mk.index(n)]
    o = 0.5 * (g("Radius") + g("Ulna"))
    y = g("3DistMC") - o; y /= np.linalg.norm(y)
    x = g("2DistMC") - g("5DistMC"); x -= np.dot(x, y) * y; x /= np.linalg.norm(x)
    z_ = np.cross(x, y)
    def signed(u, v, ex=None, ey=None):
        ex = x if ex is None else ex; ey = y if ey is None else ey
        a, b = np.array([u @ ex, u @ ey]), np.array([v @ ex, v @ ey])
        return D(math.atan2(a[0] * b[1] - a[1] * b[0], a @ b))
    EX, EY = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])          # model palm frame axes
    L = model.forward(model.preset("neutral"), "right").landmarks
    out = {}
    for fing, (mc, pr, lm) in {"index": ("2DistMC", "2Prox", (5, 6)), "middle": ("3DistMC", "3Prox", (9, 10)),
                               "ring": ("4DistMC", "4Prox", (13, 14)), "little": ("5DistMC", "5Prox", (17, 18))}.items():
        if pr not in mk:
            continue
        out[fing] = {"bham_static_deg": signed(g(mc) - o, g(pr) - g(mc)),
                     "model_neutral_deg": signed(L[lm[0]] - L[0], L[lm[1]] - L[lm[0]], EX, EY),
                     "out_of_plane_deg": D(math.asin(abs(np.dot((g(pr) - g(mc)) / np.linalg.norm(g(pr) - g(mc)), z_))))}
    return {"participant": meta["participant"], "per_finger": out,
            "note": "signed in-plane angle, + = counter-clockwise viewed from +z (palmar) in the canonical right-hand palm frame; dorsal skin "
                    "markers, static calibration posture (not necessarily the model's neutral); one participant"}


def report(o):
    F = list(FINGERS)
    L = ["# M6: neutral-splay calibration study (generated by `python/tools/m6_splay_calibration.py`)", "", "> " + o["disclaimer"], "",
         f"Subjects {len(o['subjects'])} (RGB-HJK, {o['adapter']}); σ_obs {o['sigma_obs_deg']:.1f}°; S2 prior sd {o['prior_sd_deg_S2']:.0f}°. "
         f"δ convention: {o['delta_convention']}.", "",
         "## Identifiability (why the data can only bound the splay)", "",
         "With per-frame MCP flexion free and abduction unobserved, an observed included angle y is reproduced exactly whenever "
         "y ≤ E(δ) = max over flexion of the model's included angle. Only observations above the envelope carry information about δ, so δ is "
         "identified by the upper tail of the data (an interval of equally good values, reported below), and it is **indistinguishable from a "
         "constant MCP abduction** that the data do not observe. S3 (an extra axis adjustment) is therefore not identifiable: "
         + o["results"]["S3"]["reason"].split(": ", 1)[1], "",
         "## Held-out results (exceedance above the model envelope; lower is better)", "",
         "| finger | envelope at δ=0 | S0 LOSO RMS / >3σ | S1 LOSO RMS / >3σ | S0 held-out reps | S1 held-out reps | S2 held-out reps |",
         "|---|---:|---|---|---|---|---|"]
    r = o["results"]
    f2 = lambda d: f"{d['rms_exceedance_deg_mean']:.2f}° / {100 * d['frac_beyond_3sigma_mean']:.1f} %"
    for c in F:
        L.append(f"| {c} | {o['model_envelope_at_delta0_deg'][c]:.1f}° | {f2(r['S0'][c]['loso'])} | {f2(r['S1'][c]['loso'])} | "
                 f"{f2(r['S0'][c]['heldout_reps'])} | {f2(r['S1'][c]['heldout_reps'])} | {f2(r['S2'][c]['heldout_reps'])} |")
    L += ["", "## Parameters and subject variation", "", "| finger | S1 δ (all subjects) | identified interval | LOSO fold δ range | S2 δ per subject (min…max) | S2 subjects whose δ ≠ prior by > 2° |",
          "|---|---:|---|---|---|---:|"]
    for c in F:
        p1, p2 = o["parameters"]["S1"][c], o["parameters"]["S2"][c]
        fd = [v["delta_deg"] for v in p1["loso_fold_deltas_deg"].values()]
        sd = [v["delta_deg"] for v in p2.values()]
        moved = sum(abs(v["delta_deg"] - v["prior_deg"]) > 2 for v in p2.values())
        L.append(f"| {c} | {p1['delta_all_subjects_deg']:.2f}° | {p1['identified_interval_deg'][0]:.1f}…{p1['identified_interval_deg'][1]:.1f}° | "
                 f"{min(fd):.1f}…{max(fd):.1f}° | {min(sd):.1f}…{max(sd):.1f}° | {moved}/{len(sd)} |")
    L += ["", "## Sensitivity to reference-estimator noise (S1 δ refitted, degrees)", "", "| finger | as observed | +N(0,0.5°) | +N(0,1°) | +N(0,2°) | top 1 % trimmed | top 5 % trimmed | obs ≥ 179.5° (subjects) |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    for c in F:
        n = o["noise_sensitivity_S1_delta_deg"][c]
        L.append(f"| {c} | {o['parameters']['S1'][c]['delta_all_subjects_deg']:.2f} | {n['sigma_0.5deg']:.2f} | {n['sigma_1.0deg']:.2f} | {n['sigma_2.0deg']:.2f} | {n['trimmed_top_1pct']:.2f} | {n['trimmed_top_5pct']:.2f} | {100 * n['frac_obs_ge_179_5deg']:.2f} % ({n['subjects_with_obs_ge_179_5deg']}/10) |")
    b = o.get("bham_static_splay")
    if b:
        L += ["", f"## BHaM comparison ({b['participant']}, static calibration, skin markers)", "", "| finger | BHaM in-plane angle | model neutral | out-of-plane |", "|---|---:|---:|---:|"]
        for fng, v in b["per_finger"].items():
            L.append(f"| {fng} | {v['bham_static_deg']:.1f}° | {v['model_neutral_deg']:.1f}° | {v['out_of_plane_deg']:.1f}° |")
        L += ["", b["note"] + ". BHaM has one marker per long-finger phalanx, so long-finger splay is only roughly observable; RGB-HJK and BHaM measure "
              "different quantities (included angle vs marker-line angle) and cannot be pooled."]
    L += ["", "**Saturation.** Every fold and every subject reaches the same δ: the value at which the model's envelope reaches 180° (finger "
          "collinear with the wrist→MCP line): every pooled training set contains near-collinear observations (≥ 179.5° in 2–9 of 10 subjects "
          "depending on the finger, table above). Gaussian noise does not move δ (observations are clipped at 180°), but trimming the top "
          "1–5 % does: the calibration is fitting the estimator's saturated near-collinear values. Per subject, the repetition data either "
          "repeat the same saturation or leave δ unconstrained (only a bound), so S2 stays at its prior (0/10 subjects move by > 2°): "
          "no subject-specific information is identifiable from these observations.", "",
          "**BHaM (B002).** Index and little splay angles have the same sign as the model's neutral splay but different magnitudes; the "
          "markers are 13–22° out of the palm plane (dorsal skin markers, posture), so these are rough indications only.", "",
          "## Conclusion", "",
          "Splay calibration reduces held-out exceedance only through the envelope, and the parameter is driven by the extreme upper tail "
          "(see the noise/trimming table): it partly compensates for unobserved MCP abduction and for estimator artefacts near 180°. "
          "Recommendation: keep S0 as the canonical fallback; S1/S2 are diagnostic calibrations only; S3 is not supported by these data. "
          "A defensible splay calibration needs observations that resolve MCP abduction (multi-view or marker data)."]
    (ROOT / "docs/reports/m6-splay-calibration.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
