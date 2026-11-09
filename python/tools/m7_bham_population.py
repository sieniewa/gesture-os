"""M7 BHaM population layer: chirality impact, signed k, uncertainty decomposition, experimental effective-axis priors, and the
held-out-participant comparison summary (R1).

  python tools/m7_bham_population.py --dump <scratch>/m7/dump
Reads web/samples/{bham_thumb_*, m6_bham_bootstrap_*, m7_bham_uncertainty_*, m7_bham_handside, m7_bham_lopo,
m6_bham_multi_M6_PRE_CHIRALITY_AUDIT}.json. Writes web/samples/m7_bham_population.json, spec/priors/thumb_effective_axes_bham_m7.json,
docs/reports/m7-bham-chirality.md and docs/reports/m7-bham-population.md.

Participant = independent unit. Between-participant variation: DerSimonian-Laird random effects with each participant's
trial-bootstrap variance as its within-participant variance, plus a participant bootstrap (4000) of the median.
"""
from __future__ import annotations
import argparse, glob, json, math, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "python" / "tools"))
from m7_bham_lopo import axis_params  # noqa: E402

D = math.degrees
USABLE_MIN_VALID = 0.9
EXCLUDE = {"B001": "not recommended by the dataset authors", "B018": "no Filtered static calibration"}


def load_rows():
    hs = json.loads((ROOT / "web/samples/m7_bham_handside.json").read_text())["participants"]
    rows = []
    for p in sorted(glob.glob(str(ROOT / "web/samples/bham_thumb_B*.json"))):
        d = json.loads(Path(p).read_text()); pid = d["participant"]
        b = json.loads((ROOT / f"web/samples/m6_bham_bootstrap_{pid}.json").read_text())
        q = d["quality"]
        valid = min(q[t][g]["valid_frac"] for t in q if t.startswith("RoM_Th") for g in ("MC", "Prox", "Dist"))
        ci_sd = lambda ci: (ci[1] - ci[0]) / 3.92
        h = hs[pid]
        rows.append({"participant": pid, "recorded_side": h["recorded_side"], "side_confidence": h["confidence"],
                     "source_mirrored": bool((h["export_relation"] or {}).get("source_mirrored")), "reflected_m7": bool(h["reflect_filtered_to_canonical_right"]),
                     "usable": valid >= USABLE_MIN_VALID, "min_thumb_cluster_valid": valid,
                     "mcp_incl": b["axes"]["point"]["mcp_incl"], "ip_incl": b["axes"]["point"]["ip_incl"], "mcp_ip": b["axes"]["point"]["mcp_ip"],
                     "mcp_incl_sd": ci_sd(b["axes"]["ci95"]["mcp_incl"]), "ip_incl_sd": ci_sd(b["axes"]["ci95"]["ip_incl"]), "mcp_ip_sd": ci_sd(b["axes"]["ci95"]["mcp_ip"]),
                     "k": b["cmc_k"]["point"], "k_sd": b["cmc_k"]["sd"], "k_ci": b["cmc_k"]["ci95"],
                     "seg_mc_mm": d["segment_lengths_mm"]["metacarpal_cmc_to_mcp"], "seg_prox_mm": d["segment_lengths_mm"]["proximal_mcp_to_ip"],
                     "hinge_task": {v: d["models"][v]["test_heldout_task_Opp_Base"]["rms_deg"] for v in d["models"]},
                     "cmc_task": {v: d["cmc"]["models"][v]["test_task_Opp_Base"]["rms_deg"] for v in d["cmc"]["models"]},
                     "k_study": d["cmc"]["models"]["K"]["k"],
                     # FreeK: the free flexion axis has a sign gauge (n -> -n flips f and k); canonical n has a palmar (+z) component
                     "k_freek": d["cmc"]["models"]["FreeK"]["k"] * (1.0 if d["cmc"]["models"]["FreeK"]["flexion_axis_palm"][2] >= 0 else -1.0),
                     "freek_axis_angle_to_palm_normal_deg": float(np.degrees(np.arccos(min(1.0, abs(d["cmc"]["models"]["FreeK"]["flexion_axis_palm"][2]))))),
                     "k_solver_changed": bool(abs(d["cmc"].get("models_default_solver", {}).get("K", {}).get("k", d["cmc"]["models"]["K"]["k"]) - d["cmc"]["models"]["K"]["k"]) > 0.05)})
    return rows


def dl(y, s):
    """DerSimonian-Laird random effects: returns mu, se, tau, I2."""
    y, v = np.asarray(y, float), np.maximum(np.asarray(s, float) ** 2, 1e-12)
    w = 1 / v; mu_f = np.sum(w * y) / np.sum(w); Q = np.sum(w * (y - mu_f) ** 2); k = len(y)
    tau2 = max(0.0, (Q - (k - 1)) / (np.sum(w) - np.sum(w ** 2) / np.sum(w)))
    ws = 1 / (v + tau2); mu = np.sum(ws * y) / np.sum(ws)
    return {"mu": float(mu), "se": float(math.sqrt(1 / np.sum(ws))), "tau": float(math.sqrt(tau2)), "I2": float(max(0.0, (Q - (k - 1)) / Q)) if Q > 0 else 0.0,
            "median_within_sd": float(np.median(np.sqrt(v))), "n": int(k)}


def boot_median(x, n=4000, seed=0):
    x = np.asarray(x); rng = np.random.default_rng(seed)
    m = [np.median(x[rng.integers(0, len(x), len(x))]) for _ in range(n)]
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def chord_mean(U):
    U = np.array([u / np.linalg.norm(u) for u in U]); M = U.T @ U
    w, V = np.linalg.eigh(M); m = V[:, -1]
    return m if m @ U.mean(0) >= 0 else -m


def theta_to_axis(t, i):
    return np.array([math.sin(t) * math.cos(i), -math.sin(i), math.cos(t) * math.cos(i)])


def ang(a, b):
    return D(math.acos(min(1.0, abs(float(a @ b)) / (np.linalg.norm(a) * np.linalg.norm(b)))))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dump", required=True); a = ap.parse_args()
    rows = load_rows()
    use = [r for r in rows if r["usable"] and r["side_confidence"] in ("high", "medium") and r["participant"] not in EXCLUDE]
    m6 = {r["participant"]: r for r in json.loads((ROOT / "web/samples/m6_bham_multi_M6_PRE_CHIRALITY_AUDIT.json").read_text())["rows"]}
    # ---------------------------------------------------------------- chirality impact
    imp = []
    for r in rows:
        o = m6.get(r["participant"])
        if not o:
            continue
        ob = o.get("bootstrap") or {}
        imp.append({"participant": r["participant"], "m6_reflected": o["reflected"], "m7_reflected": r["reflected_m7"], "recorded_side": r["recorded_side"],
                    "k_m6": (ob.get("point") or {}).get("k", o["k"]), "k_m7": r["k"],
                    "d_mcp_incl": r["mcp_incl"] - (ob.get("point") or {}).get("mcp_incl", o["mcp_incl"]),
                    "d_ip_incl": r["ip_incl"] - (ob.get("point") or {}).get("ip_incl", o["ip_incl"]),
                    "d_mcp_ip": r["mcp_ip"] - (ob.get("point") or {}).get("mcp_ip", o["mcp_ip_angle"]),
                    "d_hinge_task": {v: r["hinge_task"][v] - o["hinge_heldout_task"][v] for v in r["hinge_task"]},
                    "d_cmc_task": {v: r["cmc_task"][v] - o["cmc_heldout_task"][v] for v in r["cmc_task"]}})
    changed = [x for x in imp if x["m6_reflected"] != x["m7_reflected"]]
    kept = [x for x in imp if x["m6_reflected"] == x["m7_reflected"]]
    impact = {"n_compared": len(imp), "n_canonicalisation_changed": len(changed),
              "k_sign_flipped_where_changed": int(sum(np.sign(x["k_m6"]) != np.sign(x["k_m7"]) for x in changed)),
              "k_abs_change_max_where_changed": float(max(abs(abs(x["k_m6"]) - abs(x["k_m7"])) for x in changed)) if changed else None,
              "k_change_max_where_unchanged": float(max(abs(x["k_m6"] - x["k_m7"]) for x in kept)) if kept else None,
              "max_abs_change_invariants_deg": {k: float(max(abs(x[k]) for x in imp)) for k in ("d_mcp_incl", "d_ip_incl", "d_mcp_ip")},
              "max_abs_change_hinge_task_rms_deg": {v: float(max(abs(x["d_hinge_task"][v]) for x in imp)) for v in imp[0]["d_hinge_task"]},
              "max_abs_change_cmc_task_rms_deg": {v: float(max(abs(x["d_cmc_task"][v]) for x in imp)) for v in imp[0]["d_cmc_task"]},
              "m6_signed_k": {"n": len(imp), "n_negative": int(sum(x["k_m6"] < 0 for x in imp)), "median": float(np.median([x["k_m6"] for x in imp]))},
              "rows": imp}
    # ---------------------------------------------------------------- signed k and decomposition
    ks = np.array([r["k"] for r in use])
    signed_k = {"n_participants": len(use), "excluded": {**EXCLUDE, **{r["participant"]: "unusable or unresolved side" for r in rows if r not in use and r["participant"] not in EXCLUDE}},
                "median": float(np.median(ks)), "median_ci95_participant_bootstrap": boot_median(ks), "iqr": [float(np.percentile(ks, 25)), float(np.percentile(ks, 75))],
                "n_negative": int((ks < 0).sum()), "n_ci_excludes_zero": int(sum((r["k_ci"][0] > 0) or (r["k_ci"][1] < 0) for r in use)),
                "by_recorded_side": {s: {"n": int(sum(r["recorded_side"] == s for r in use)), "median": float(np.median([r["k"] for r in use if r["recorded_side"] == s])) if any(r["recorded_side"] == s for r in use) else None}
                                     for s in ("right", "left")},
                "random_effects": dl(ks, [r["k_sd"] for r in use]),
                "abs_k_median": float(np.median(np.abs(ks))), "freek_k_canonical_median": float(np.median([r["k_freek"] for r in use])),
                "freek_k_n_negative": int(sum(r["k_freek"] < 0 for r in use)), "freek_axis_to_palm_normal_deg_median": float(np.median([r["freek_axis_angle_to_palm_normal_deg"] for r in use])),
                "n_k_solver_changed": int(sum(r["k_solver_changed"] for r in use)), "structure_K_vs_FreeK_median_abs_diff": float(np.median([abs(r["k_study"] - r["k_freek"]) for r in use])),
                "sign_meaning": "k < 0 in the CmcModels convention = the metacarpal's palmar face turns toward the ULNAR side as the CMC flexes toward the "
                                "little finger (anatomical pronation with flexion), verified on independently specified synthetic hands (tests/test_bham_handside.py)"}
    decomp = {}
    for key in ("mcp_incl", "ip_incl", "mcp_ip"):
        decomp[key] = {**dl([r[key] for r in use], [r[key + "_sd"] for r in use]), "median": float(np.median([r[key] for r in use])),
                       "median_ci95": boot_median([r[key] for r in use])}
    decomp["k"] = signed_k["random_effects"]
    for key in ("seg_mc_mm", "seg_prox_mm"):
        v = [r[key] for r in use]
        decomp[key] = {"median": float(np.median(v)), "iqr": [float(np.percentile(v, 25)), float(np.percentile(v, 75))], "between_sd": float(np.std(v, ddof=1)),
                       "median_ci95": boot_median(v), "within": "not bootstrapped (centres held per participant); see U4 in m7_bham_uncertainty_*.json"}
    # ---------------------------------------------------------------- priors (joint-consistent effective-axis configuration)
    pts = {}
    for r in use:
        z = np.load(Path(a.dump) / f"{r['participant']}.npz")
        d = json.loads((ROOT / f"web/samples/bham_thumb_{r['participant']}.json").read_text())["models"]["Beff"]
        um, ui = z["P"] @ np.array(d["mcp_axis_palm"]), z["P"] @ np.array(d["ip_axis_palm"])
        tm, im = axis_params(um, z["F"]); ti, ii = axis_params(ui, z["F"])
        pts[r["participant"]] = {"theta": [tm, im, ti, ii], "u_F": [(z["F"].T @ um / np.linalg.norm(um)).tolist(), (z["F"].T @ ui / np.linalg.norm(ui)).tolist()]}
    TH = np.array([v["theta"] for v in pts.values()])
    med = np.median(TH, axis=0)
    um_c, ui_c = theta_to_axis(med[0], med[1]), theta_to_axis(med[2], med[3])
    cm = chord_mean([np.array(v["u_F"][0]) for v in pts.values()]); ci_ = chord_mean([np.array(v["u_F"][1]) for v in pts.values()])
    implied = {"param_median": {"mcp_incl_deg": 90 - ang(um_c, np.array([0, 1.0, 0])), "ip_incl_deg": 90 - ang(ui_c, np.array([0, 1.0, 0])), "mcp_ip_deg": ang(um_c, ui_c)},
               "chordal_mean": {"mcp_incl_deg": 90 - ang(cm, np.array([0, 1.0, 0])), "ip_incl_deg": 90 - ang(ci_, np.array([0, 1.0, 0])), "mcp_ip_deg": ang(cm, ci_)},
               "marginal_medians": {k: decomp[k]["median"] for k in ("mcp_incl", "ip_incl", "mcp_ip")}}
    cov = np.cov(TH.T)
    b002 = pts.get("B002")
    prior = {"schema": "gesture-os/thumb-effective-axis-prior@1", "status": "EXPERIMENTAL population-informed prior (M7); NOT canonical; GOS-Hand-1 unchanged",
             "evidence_level": "R1", "source": "BHaM biomechanics dataset (CC BY 4.0, doi:10.34740/kaggle/ds/7895310), Beff functional axes, M7 chirality-adjudicated",
             "n_participants": len(pts), "frame": "per-participant functional frame F: y = proximal phalanx axis (MCP->IP SCoRE centres), x = palm radial axis made "
                                                 "perpendicular to y, z = x × y (canonical right hand); axis u = (sin t cos i, -sin i, cos t cos i) in F (HingeModels / effective_axes convention)",
             "centre": {"definition": "component-wise median of (mcp_tilt, mcp_incl, ip_tilt, ip_incl); a valid joint configuration by construction",
                        "rad": dict(zip(["mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl"], med.tolist())), "deg": dict(zip(["mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl"], np.degrees(med).tolist()))},
             "covariance_rad2": cov.tolist(), "sd_deg": np.degrees(np.sqrt(np.diag(cov))).tolist(),
             "implied_geometry_deg": implied,
             "coupling": {"abs_k": {"median": signed_k["abs_k_median"], "iqr": [float(np.percentile(np.abs(ks), 25)), float(np.percentile(np.abs(ks), 75))]},
                          "signed_k": {"status": "PROPOSED (chirality resolved in M7; awaiting architect review before use as a prior)", "median": signed_k["median"],
                                       "median_ci95": signed_k["median_ci95_participant_bootstrap"], "random_effects": signed_k["random_effects"],
                                       "convention": "CmcModels K structure, palm-normal flexion axis, metacarpal (CMC->MCP) axial axis"}},
             "lengths_mm": {"metacarpal_cmc_to_mcp": decomp["seg_mc_mm"], "proximal_mcp_to_ip": decomp["seg_prox_mm"],
                            "note": "functional SCoRE centre distances from skin-marker clusters; not bone lengths"},
             "per_participant_theta_deg": {p: np.degrees(v["theta"]).tolist() for p, v in pts.items()},
             "example_profile_B002": {"label": "EXAMPLE PROFILE (one participant), never a global default", "theta_deg": np.degrees(b002["theta"]).tolist() if b002 else None,
                                      "k": next((r["k"] for r in use if r["participant"] == "B002"), None)},
             "use": "experimental thumb variants (Bc_eff / Ec_eff) as prior centre and spread; per-participant fits remain participant-specific"}
    (ROOT / "spec/priors").mkdir(exist_ok=True)
    (ROOT / "spec/priors/thumb_effective_axes_bham_m7.json").write_text(json.dumps(prior, indent=1))
    # ---------------------------------------------------------------- uncertainty components
    unc = {}
    for f in sorted(glob.glob(str(ROOT / "web/samples/m7_bham_uncertainty_B*.json"))):
        u = json.loads(Path(f).read_text()); unc[u["participant"]] = u
    lopo_p = ROOT / "web/samples/m7_bham_lopo.json"
    lopo = json.loads(lopo_p.read_text()) if lopo_p.exists() else None
    out = {"schema": "gesture-os/bham-population@1", "milestone": "M7", "evidence_level": "R1", "n_usable": len(use), "rows": rows,
           "chirality_impact": impact, "signed_k": signed_k, "decomposition": decomp, "prior_file": "spec/priors/thumb_effective_axes_bham_m7.json",
           "implied_geometry": implied, "uncertainty_participants": sorted(unc), "lopo_summary": lopo["summary"] if lopo else None}
    (ROOT / "web/samples/m7_bham_population.json").write_text(json.dumps(out, indent=1, default=float))
    report_chirality(out)
    report_population(out, prior, unc, lopo)
    print(json.dumps({"impact": {k: v for k, v in impact.items() if k != "rows"}, "signed_k": {k: v for k, v in signed_k.items() if k != "excluded"}, "implied": implied}, indent=1, default=float))


def report_chirality(o):
    im, sk = o["chirality_impact"], o["signed_k"]
    L = ["# M7: impact of the chirality correction on the BHaM thumb results (generated by `python/tools/m7_bham_population.py`)", "",
         "> R1. Hand side from the M7 adjudication (docs/reports/m7-bham-handside.md). M6 values from web/samples/m6_bham_multi_M6_PRE_CHIRALITY_AUDIT.json.", "",
         "## What changed", "",
         f"- Canonicalisation changed for **{im['n_canonicalisation_changed']} / {im['n_compared']}** participants (M6 reflected them; M7 does not).",
         f"- Signed k flipped sign for {im['k_sign_flipped_where_changed']} / {im['n_canonicalisation_changed']} of them; largest change of |k| among them: "
         f"{im['k_abs_change_max_where_changed']:.3f}. Largest k change where the canonicalisation was unchanged: {im['k_change_max_where_unchanged']:.2f} (the k-solver correction below, not chirality).",
         "- Reflection-invariant quantities, largest absolute change over all participants: " + ", ".join(f"{k[2:]} {v:.3f}°" for k, v in im["max_abs_change_invariants_deg"].items()) + ".",
         "- Held-out-task RMS, largest absolute change: hinge " + ", ".join(f"{k} {v:.3f}°" for k, v in im["max_abs_change_hinge_task_rms_deg"].items()) +
         "; CMC " + ", ".join(f"{k} {v:.3f}°" for k, v in im["max_abs_change_cmc_task_rms_deg"].items()) + ".",
         "- Why only the sign: every model family here is closed under reflection; a wrong reflection maps the data to a mirror-image hand that the "
         "same structures fit equally well, flipping only axial (pseudo-vector) quantities such as the sense of coupled axial rotation. Polar "
         "palm-frame coordinates change only in their palmar (z) component; angles between lines are unchanged.", "",
         "## Signed k (participants with resolved side)", "",
         f"- M6 (12 wrong reflections): {im['m6_signed_k']['n_negative']} / {im['m6_signed_k']['n']} negative, median {im['m6_signed_k']['median']:+.2f} — sign confounded with the detected side.",
         f"- **M7: {sk['n_negative']} / {sk['n_participants']} negative, median {sk['median']:+.2f} (participant-bootstrap 95 % CI {sk['median_ci95_participant_bootstrap'][0]:+.2f} … "
         f"{sk['median_ci95_participant_bootstrap'][1]:+.2f}), IQR {sk['iqr'][0]:+.2f} … {sk['iqr'][1]:+.2f}**; trial-bootstrap CI excludes 0 in {sk['n_ci_excludes_zero']} participants.",
         f"- By recorded side: right n={sk['by_recorded_side']['right']['n']} median {sk['by_recorded_side']['right']['median']:+.2f}; "
         f"left n={sk['by_recorded_side']['left']['n']} median {(sk['by_recorded_side']['left']['median'] or float('nan')):+.2f} — no longer separated by side.",
         f"- Random effects: μ = {sk['random_effects']['mu']:+.2f} (se {sk['random_effects']['se']:.2f}), between-participant τ = {sk['random_effects']['tau']:.2f}, "
         f"I² = {100 * sk['random_effects']['I2']:.0f} %, median within-participant (trial) sd {sk['random_effects']['median_within_sd']:.3f}.",
         f"- Structure dependence: median |k(K) − k(FreeK)| = {sk['structure_K_vs_FreeK_median_abs_diff']:.2f} (k depends on the assumed CMC flexion axis).",
         f"- **Solver correction (M7):** the M5/M6 k solver (single start k0 = 0.5, unbounded) stopped in an aliased large-|k| minimum for "
         f"{sk['n_k_solver_changed']} participants (e.g. k ≈ 3–11) with a HIGHER training cost; the robust multi-start bounded fit (tools/m7_bham_kfit.py, "
         "web/samples/m7_bham_kfit.json) is used for every k above. This, not chirality, explains the M6 participants whose |k| looked atypical.",
         f"- FreeK (free CMC flexion axis; its sign gauge canonicalised to a palmar axis component): median k {sk['freek_k_canonical_median']:+.2f}, "
         f"{sk['freek_k_n_negative']}/{sk['n_participants']} negative; fitted axis {sk['freek_axis_to_palm_normal_deg_median']:.0f}° from the palm normal (median).",
         f"- Sign meaning: {sk['sign_meaning']}.", "",
         "Excluded: " + "; ".join(f"{k} ({v})" for k, v in sk["excluded"].items()) + ".", "",
         "## Per participant", "", "| participant | recorded side | source mirrored | M6 reflected | M7 reflected | k M6 | k M7 |", "|---|---|---|---|---|---:|---:|"]
    rows = {r["participant"]: r for r in o["rows"]}
    for x in im["rows"]:
        L.append(f"| {x['participant']} | {x['recorded_side']} | {rows[x['participant']]['source_mirrored']} | {x['m6_reflected']} | {x['m7_reflected']} | {x['k_m6']:+.2f} | {x['k_m7']:+.2f} |")
    (ROOT / "docs/reports/m7-bham-chirality.md").write_text("\n".join(L) + "\n")


def fmt_ci(c):
    return "–" if not c else f"{c[0]:.2f} … {c[1]:.2f}"


def report_population(o, prior, unc, lopo):
    dc = o["decomposition"]
    L = ["# M7: BHaM uncertainty model, population priors and held-out-participant comparison (generated by `python/tools/m7_bham_population.py`)", "",
         "> R1 skin-marker motion capture, 28 participants max, one hand session each. Experimental priors only; GOS-Hand-1 unchanged; Ec not promoted.", "",
         "## 1. Uncertainty components", "",
         "| component | estimable from BHaM? | how | result |", "|---|---|---|---|"]
    if "B002" in unc:
        u = unc["B002"]; m = u["measured"]
        no = m["U1_marker_noise"].get("original", {}); rg = m["U3_cluster_rigidity"]
        sc = u["scenarios"]
        g = lambda s, k: sc[s][k]["sd"] if sc.get(s, {}).get(k) else None
        L += [f"| U1 marker measurement noise | yes | static trial, frame differences (Original export) | B002: {', '.join(f'{k} {v['framediff_noise_sd_mm']:.3f} mm' for k, v in no.items())} (static total sd incl. sway: "
              f"{', '.join(f'{k} {v['static_total_sd_mm']:.2f}' for k, v in no.items())} mm) |",
              f"| U2 skin sliding (rigid, vs bone) | **no** | no co-registered bone reference | propagated as ASSUMED scenarios (below) |",
              f"| U3 cluster non-rigidity | yes | rigid-fit RMS movement vs static | B002 excess: {', '.join(f'{k} {v['nonrigid_excess_mm']:.2f} mm' for k, v in rg.items())} |",
              f"| U4 joint-centre fitting | yes | trial bootstrap with recomputation | B002 centre spread p95: {', '.join(f'{k} {v:.1f} mm' for k, v in sc['U6_trial_bootstrap_recomputed']['centre_spread_mm_p95'].items())} |",
              f"| U5 functional-axis estimation | yes | as U4 | B002 axis spread p95: MCP {sc['U6_trial_bootstrap_recomputed']['axis_spread_deg_p95']['mcp']:.1f}°, IP {sc['U6_trial_bootstrap_recomputed']['axis_spread_deg_p95']['ip']:.1f}° |",
              "| U6 trial-to-trial | yes | trial = resampling unit | table below |",
              "| U7 session-to-session | **no** | one hand session per participant | — |",
              f"| U8 participant-to-participant | yes | random effects + participant bootstrap | τ below |",
              f"| U9 model structure | partly | k under K vs FreeK; solver bias on synthetic known k | median |k(K) − k(FreeK)| = {o['signed_k']['structure_K_vs_FreeK_median_abs_diff']:.2f}; synthetic bias ≈ 0.04 |"]
    L += ["", "### Propagation for the participants run through `m7_bham_uncertainty.py` (sd of each statistic per scenario)", "",
          "| participant | statistic | M6 trial bootstrap, geometry fixed | trial bootstrap, recomputed | marker noise | STA 1 mm/1° (assumed) | STA 3 mm/3° (assumed) | combined trial + noise + STA 1 |", "|---|---|---|---|---|---|---|---|"]
    for p, u in unc.items():
        sc = u["scenarios"]
        for k in ("k_K", "mcp_incl", "ip_incl", "mcp_ip", "len_mc_mm", "len_prox_mm"):
            cell = lambda s: "–" if not sc.get(s, {}).get(k) or sc[s][k]["sd"] is None else f"{sc[s][k]['sd']:.3f} ({fmt_ci(sc[s][k]['ci95'])})"
            m6 = ""
            if k == "k_K" and u.get("m6_trial_bootstrap_fixed_geometry"):
                mm = u["m6_trial_bootstrap_fixed_geometry"]; m6 = f"{mm['sd']:.3f} ({fmt_ci(mm['ci95'])})"
            L.append(f"| {p} | {k} (point {u['point'][k]:.2f}) | {m6 or '–'} | {cell('U6_trial_bootstrap_recomputed')} | {cell('U1_marker_noise_mc')} | {cell('U2_sta_scenario_1mm_1deg')} | "
                     f"{cell('U2_sta_scenario_3mm_3deg')} | {cell('combined_trial_noise_sta1')} |")
    if "B002" in unc:
        u = unc["B002"]; sc = u["scenarios"]
        comb = sc["combined_trial_noise_sta1"]["k_K"]; m6 = u.get("m6_trial_bootstrap_fixed_geometry") or {}
        L += ["", f"**B002 coupling interval re-evaluated.** The M6 method (trial bootstrap, centres/frames/axis fixed, one start; M6 reported +1.51 … +1.53 before the sign correction) gives {fmt_ci(m6.get('ci95'))}. "
              f"With centres, palm frame and metacarpal axis recomputed per resample and 3 starts: {fmt_ci(sc['U6_trial_bootstrap_recomputed']['k_K']['ci95'])}; "
              f"adding marker noise and the 1 mm/1° skin-sliding scenario: {fmt_ci(comb['ci95'])} (sd {comb['sd']:.2f}). Structure (K vs FreeK) moves B002's k by "
              f"{u['structure_U9']['abs_difference']:.2f} (population median {o['signed_k']['structure_K_vs_FreeK_median_abs_diff']:.2f}); the between-participant τ is "
              f"{o['signed_k']['random_effects']['tau']:.2f}. The M6-method sd is ~{(m6.get('sd') or 0) and comb['sd'] / m6['sd']:.0f}× smaller than the combined sd: it measured "
              "only trial-to-trial repeatability under fixed geometry, "
              "not measurement accuracy. Other participants: B024 shows that k can be bimodal under trial resampling (B024 recomputed-bootstrap CI "
              "spans both signs) — per-participant k is not always identifiable from the available trials, which is a further reason to use the population "
              "value as a prior rather than a per-participant constant. Skin sliding of 3 mm/3° (assumed) would make the individual inclinations uncertain by "
              "~10° while the MCP–IP separation stays within ~1.5–3°: separations are more robust than absolute inclinations."]
    L += ["", "## 2. Within- vs between-participant variation (one value per participant; trial-bootstrap variances)", "",
          "| quantity | median (participant-bootstrap 95 % CI) | random-effects μ (se) | between-participant τ | median within-participant sd | I² | n |", "|---|---|---|---:|---:|---:|---:|"]
    for k, lab in (("mcp_incl", "MCP inclination (°)"), ("ip_incl", "IP inclination (°)"), ("mcp_ip", "MCP–IP angle (°)"), ("k", "signed k")):
        v = dc[k]; med = v.get("median", o["signed_k"]["median"]); ci = v.get("median_ci95", o["signed_k"]["median_ci95_participant_bootstrap"])
        L.append(f"| {lab} | {med:.2f} ({fmt_ci(ci)}) | {v['mu']:.2f} ({v['se']:.2f}) | {v['tau']:.2f} | {v['median_within_sd']:.2f} | {100 * v['I2']:.0f} % | {v['n']} |")
    for k, lab in (("seg_mc_mm", "functional metacarpal (mm)"), ("seg_prox_mm", "functional proximal phalanx (mm)")):
        v = dc[k]
        L.append(f"| {lab} | {v['median']:.1f} ({fmt_ci(v['median_ci95'])}) | – | sd {v['between_sd']:.1f} | – | – | {o['n_usable']} |")
    ig = prior["implied_geometry_deg"]
    L += ["", "## 3. Experimental effective-axis prior (spec/priors/thumb_effective_axes_bham_m7.json)", "",
          f"Centre = component-wise median of (mcp_tilt, mcp_incl, ip_tilt, ip_incl) in each participant's functional frame: "
          + ", ".join(f"{k} {v:+.1f}°" for k, v in prior["centre"]["deg"].items()) + f"; sd " + ", ".join(f"{x:.1f}°" for x in prior["sd_deg"]) + ".", "",
          "| geometry | MCP inclination | IP inclination | MCP–IP angle |", "|---|---:|---:|---:|"]
    for k, lab in (("marginal_medians", "marginal medians (M6/M7 per-quantity)"), ("param_median", "implied by the parameter-median centre (used)"), ("chordal_mean", "chordal mean axes")):
        g = ig[k]
        vals = [g.get("mcp_incl", g.get("mcp_incl_deg")), g.get("ip_incl", g.get("ip_incl_deg")), g.get("mcp_ip", g.get("mcp_ip_deg"))]
        L.append(f"| {lab} | {vals[0]:.1f}° | {vals[1]:.1f}° | {vals[2]:.1f}° |")
    L += ["", "The marginal medians are NOT used as a joint configuration: the median of each quantity comes from different participants and "
          "need not be realisable together. The prior centre is a parameter vector (always a valid axis pair); its implied inclinations and separation are "
          "reported above. The prior carries the full participant covariance, the |k| distribution, a PROPOSED signed k (pending review), the functional "
          "lengths, and B002 only as a labelled example profile.", ""]
    if lopo:
        s = lopo["summary"]
        L += ["## 4. Held-out-participant comparison (tools/m7_bham_lopo.py)", "",
              f"{len(lopo['participants'])} participants; population quantities from the other participants only; equal observations per model.", "",
              "| model | parameters fitted on the held-out participant | held-out trials RMS, mean (95 % CI) | held-out task RMS, mean (95 % CI) |", "|---|---:|---|---|"]
        for fam in ("hinge", "cmc"):
            for n, v in s[fam].items():
                L.append(f"| {fam}: {n} | {v['n_params_fitted_on_participant']} | {v['heldout_trials']['mean']:.2f}° ({fmt_ci(v['heldout_trials']['mean_ci95'])}) | "
                         f"{v['heldout_task']['mean']:.2f}° ({fmt_ci(v['heldout_task']['mean_ci95'])}) |")
        L += ["", "| paired difference (first − second; > 0 = second better) | mean (95 % CI) | second better in |", "|---|---|---:|"]
        for k, v in s["paired"].items():
            L.append(f"| {k} | {v['mean_deg']:+.2f}° ({v['ci95'][0]:+.2f} … {v['ci95'][1]:+.2f}) | {v['wins_second']}/{v['n_participants']} |")
        L += ["", "Complexity: Beff-pop calibrates nothing about the axes on the new participant (6 offsets only), Beff-map regularises 4 axis parameters "
              "toward the population, Beff/Eeff fit them freely (Eeff adds a per-frame DOF). Frames are autocorrelated, so information criteria on frame "
              "counts would over-reward parameters; the held-out errors above are the comparison criterion.", "",
              "**Interpretation.** (1) Population-only axes (Beff-pop) are not reliably better than the legacy structure on a new participant; the gain of "
              "effective axes comes from per-participant calibration (Beff vs C). A population prior is therefore a starting point for calibration, not a "
              "replacement for it; Beff-map (prior-regularised, trial-weighted) stays close to the prior with this weighting and does not recover the "
              "individual gain. (2) Eeff is lower than Beff on held-out data for every participant, but Eeff adds a per-frame DOF (MCP abduction): extra "
              "per-frame freedom lowers rotation-space residuals whether or not the joint has that DOF, so this is not evidence of a generalisable structure; "
              "Beff remains the primary comparator until an observation constrains MCP abduction independently. (3) CMC: a FIXED population signed k "
              "(no parameter calibrated on the participant) beats no coupling on the held-out task for all participants and is indistinguishable from "
              "an individually fitted k there — the signed coupling generalises across participants."]
    (ROOT / "docs/reports/m7-bham-population.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
