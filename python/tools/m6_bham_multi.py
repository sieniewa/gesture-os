"""HISTORICAL (M6, PRE_CHIRALITY_AUDIT): superseded by tools/m7_bham_population.py. Its committed outputs were renamed
web/samples/m6_bham_multi_M6_PRE_CHIRALITY_AUDIT.json and docs/reports/m6-bham-multi_M6_PRE_CHIRALITY_AUDIT.md; re-running it on the
M7 per-participant files writes to those names with an _M7_INPUTS suffix instead of overwriting them.

M6 multi-participant aggregation of the BHaM functional thumb study (R1).

  python tools/m6_bham_multi.py      (reads web/samples/bham_thumb_<pid>.json and m6_bham_bootstrap_<pid>.json)
Writes web/samples/m6_bham_multi_M7_INPUTS.json and docs/reports/m6-bham-multi_M7_INPUTS.md (never the archived M6 names).

Participant = independent unit. Summary statistics use one value per participant; uncertainty of the population mean comes
from a participant-level bootstrap (2000 resamples of participants). Within-participant uncertainty is the trial-level
bootstrap of m6_bham_bootstrap.py. Every statistic reports n participants (and trials per participant in the table).
"""
from __future__ import annotations
import glob, json, math, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
USABLE_MIN_VALID = 0.9
CHIRALITY_NOTE = ("OPEN: the SIGN of k is fully confounded with the detected recorded side (left-detected hands, explicitly reflected: k > 0; "
                  "right-detected: k < 0), while |k| is similar in both groups. The pipeline passes a synthetic mirror test "
                  "(tests/test_bham_thumb.py::test_left_right_mirror_pipeline_recovers_same_coupling), so the conflict lies in determining the "
                  "recorded side / chirality from the data (static thumb-cluster position and motion cues disagree for the left-detected group). "
                  "Signed k is therefore NOT compared across participants; |k| and all reflection-invariant quantities (inclinations, MCP–IP angle, "
                  "single-axis fractions, segment lengths, held-out model comparisons including K vs K0) are unaffected.")


def load():
    rows = []
    for p in sorted(glob.glob(str(ROOT / "web/samples/bham_thumb_B*.json"))):
        d = json.loads(Path(p).read_text())
        pid = d["participant"]
        bp = ROOT / f"web/samples/m6_bham_bootstrap_{pid}.json"
        b = json.loads(bp.read_text()) if bp.exists() else None
        q = d["quality"]
        valid = min(q[t][g]["valid_frac"] for t in q if t.startswith("RoM_Th") for g in ("MC", "Prox", "Dist"))
        m, c = d["models"], d["cmc"]["models"]
        rows.append({
            "participant": pid, "reflected": d["hand_side"].startswith("LEFT"), "min_thumb_cluster_valid": valid,
            "usable": valid >= USABLE_MIN_VALID,
            "trials": {t: v["per_trial_angle_to_pooled_deg"]["n"] for t, v in [("MCP", d["functional_axes"]["MCP"]), ("IP", d["functional_axes"]["IP"])]},
            "rigid_rms_prox_p50_mm": float(np.median([q[t]["Prox"]["rigid_fit_rms_mm_p50"] for t in q if t.startswith("RoM_Th")])),
            "mcp_explained": d["functional_axes"]["MCP"]["explained"], "ip_explained": d["functional_axes"]["IP"]["explained"],
            "mcp_incl": d["functional_axes"]["MCP"]["inclination_to_bone_deg"], "ip_incl": d["functional_axes"]["IP"]["inclination_to_bone_deg"],
            "mcp_ip_angle": d["mcp_ip_axis_angle_deg"],
            "seg_mc_mm": d["segment_lengths_mm"]["metacarpal_cmc_to_mcp"], "seg_prox_mm": d["segment_lengths_mm"]["proximal_mcp_to_ip"],
            "k": c["K"]["k"], "cmc_heldout_task": {v: c[v]["test_task_Opp_Base"]["rms_deg"] for v in c},
            "cmc_heldout_trials": {v: c[v]["test_trials"]["rms_deg"] for v in c},
            "hinge_heldout_task": {v: m[v]["test_heldout_task_Opp_Base"]["rms_deg"] for v in m},
            "hinge_heldout_trials_mcp": {v: m[v]["test_heldout_trials"]["mcp_rms_deg"] for v in m},
            "hinge_heldout_trials_ip": {v: m[v]["test_heldout_trials"]["ip_rms_deg"] for v in m},
            "bootstrap": None if b is None else {"point": {**b["axes"]["point"], "k": b["cmc_k"]["point"]},
                                                 "mcp_incl_ci": b["axes"]["ci95"]["mcp_incl"], "ip_incl_ci": b["axes"]["ci95"]["ip_incl"],
                                                 "mcp_ip_ci": b["axes"]["ci95"]["mcp_ip"], "k_ci": b["cmc_k"]["ci95"],
                                                 "n_trials_axes": b["axes"]["n_trials"], "n_trials_k": b["cmc_k"]["n_trials"]},
            "pseudo_trial_tasks": d.get("pseudo_trial_tasks", []),
            "ik_flags": sorted({f"{t}:{c_}" for t, v in d["ik_artefact_screen"].items() for c_, x in v.items() if x["flagged"]})})
    return rows


def harmonise(rows):
    """Use the bootstrap tool's point estimates (same centres/frames as its CIs) where available."""
    for r in rows:
        if r["bootstrap"]:
            p = r["bootstrap"]["point"]
            r["mcp_incl"], r["ip_incl"], r["mcp_ip_angle"], r["k"] = p["mcp_incl"], p["ip_incl"], p["mcp_ip"], p["k"]
            r["point_source"] = "m6_bham_bootstrap (same estimation as the CI)"
        else:
            r["point_source"] = "m5_bham_thumb (no bootstrap yet)"
    return rows


def handside():
    p = ROOT / "web/samples/m6_bham_handside_M6_PRE_CHIRALITY_AUDIT.json"
    return json.loads(p.read_text()) if p.exists() else {}


def pboot(vals, reps=2000, seed=0):
    v = np.asarray(vals, float)
    if len(v) < 2:
        return [float("nan"), float("nan")]
    rng = np.random.default_rng(seed)
    means = [np.mean(v[rng.integers(0, len(v), len(v))]) for _ in range(reps)]
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def main():
    rows = harmonise(load())
    hs = handside()
    for r in rows:
        r["handside_check"] = hs.get(r["participant"])
    use = [r for r in rows if r["usable"]]
    n = len(use)
    stat = lambda key: {"n_participants": n, "median": float(np.median([r[key] for r in use])), "iqr": [float(np.percentile([r[key] for r in use], 25)), float(np.percentile([r[key] for r in use], 75))],
                        "mean": float(np.mean([r[key] for r in use])), "mean_ci95_participant_bootstrap": pboot([r[key] for r in use]),
                        "min": float(min(r[key] for r in use)), "max": float(max(r[key] for r in use))}
    for r in use:
        r["abs_k"] = abs(r["k"])
    summary = {k: stat(k) for k in ("mcp_incl", "ip_incl", "mcp_ip_angle", "abs_k", "mcp_explained", "ip_explained", "seg_mc_mm", "seg_prox_mm", "rigid_rms_prox_p50_mm")}
    k_by_side = {}
    for side in ("left", "right"):
        ks = [r["k"] for r in use if (r["handside_check"] or {}).get("side") == side]
        k_by_side[side] = {"n_participants": len(ks), "median_k": float(np.median(ks)) if ks else None, "n_positive": int(sum(k > 0 for k in ks)),
                           "k_values": [round(k, 3) for k in ks]}
    wins = {"Beff_better_than_C_heldout_task": sum(r["hinge_heldout_task"]["Beff"] < r["hinge_heldout_task"]["C"] for r in use),
            "Eeff_better_than_Beff_heldout_task": sum(r["hinge_heldout_task"]["Eeff"] < r["hinge_heldout_task"]["Beff"] for r in use),
            "Eeff_better_than_Beff_heldout_trials_IP": sum(r["hinge_heldout_trials_ip"]["Eeff"] < r["hinge_heldout_trials_ip"]["Beff"] - 0.1 for r in use),
            "K_better_than_K0_heldout_task": sum(r["cmc_heldout_task"]["K"] < r["cmc_heldout_task"]["K0"] for r in use),
            "k_positive": sum(r["k"] > 0 for r in use), "mcp_incl_ci_excludes_0": sum(1 for r in use if r["bootstrap"] and r["bootstrap"]["mcp_incl_ci"][0] > 0),
            "n_participants": n}
    diff = lambda a, b, key: [r[key][a] - r[key][b] for r in use]
    deltas = {"C_minus_Beff_heldout_task_deg": {"mean": float(np.mean(diff("C", "Beff", "hinge_heldout_task"))), "ci95": pboot(diff("C", "Beff", "hinge_heldout_task"))},
              "Beff_minus_Eeff_heldout_task_deg": {"mean": float(np.mean(diff("Beff", "Eeff", "hinge_heldout_task"))), "ci95": pboot(diff("Beff", "Eeff", "hinge_heldout_task"))},
              "K0_minus_K_cmc_heldout_task_deg": {"mean": float(np.mean(diff("K0", "K", "cmc_heldout_task"))), "ci95": pboot(diff("K0", "K", "cmc_heldout_task"))}}
    out = {"schema": "gesture-os/bham-multi@1", "milestone": "M6", "evidence_level": "R1", "participants_total": len(rows),
           "participants_usable": n, "usable_rule": f"min thumb-cluster valid fraction over RoM_Th tasks >= {USABLE_MIN_VALID}",
           "rows": rows, "summary": summary, "wins": wins, "paired_differences": deltas, "k_by_detected_side": k_by_side,
           "chirality_issue": CHIRALITY_NOTE,
           "disclaimer": "Skin-marker optical mocap + OpenSim-independent functional fits; R1 until marker/IK uncertainty is documented. "
                         "Participant sample from BHaM (healthy adults); not a population estimate for product use; no model promotion."}
    (ROOT / "web/samples/m6_bham_multi_M7_INPUTS.json").write_text(json.dumps(out, indent=1))
    L = ["# M6: BHaM functional thumb study across participants (generated by `python/tools/m6_bham_multi.py`)", "", "> " + out["disclaimer"], "",
         f"Participants analysed: {len(rows)} ({', '.join(r['participant'] for r in rows)}); usable: **{n}** ({out['usable_rule']}). "
         "Per-participant reports: `docs/reports/bham/` (B002: `m5-bham-thumb.md`, `m6-bham-bootstrap.md`).", "",
         "## Per participant", "",
         "| participant | hand (cues: opposition dz / index-flexion dz, m) | MCP / IP single-axis | MCP incl. (95 % trial CI) | IP incl. (CI) | MCP–IP angle (CI) | CMC k (CI) | held-out task RMS C / Beff / Eeff | CMC held-out task K0 / K | IK flags |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    ci = lambda r, k, f=1: f"{r['bootstrap'][k][0]:.{f}f}…{r['bootstrap'][k][1]:.{f}f}" if r["bootstrap"] else "—"
    for r in rows:
        h, cm = r["hinge_heldout_task"], r["cmc_heldout_task"]
        hc = r["handside_check"]
        hcs = f" ({hc['opp_dz_m']:+.3f} / {hc['index_flex_dz_m']:+.3f}{'' if hc['agree'] else ' DISAGREE'})" if hc and hc.get("index_flex_dz_m") is not None else (f" ({hc['opp_dz_m']:+.3f} / —)" if hc else "")
        L.append(f"| {r['participant']}{'' if r['usable'] else ' (excluded)'} | {'L→R' if r['reflected'] else 'R'}{hcs} | {r['mcp_explained']:.2f} / {r['ip_explained']:.2f} | "
                 f"{r['mcp_incl']:.1f}° ({ci(r, 'mcp_incl_ci')}) | {r['ip_incl']:.1f}° ({ci(r, 'ip_incl_ci')}) | {r['mcp_ip_angle']:.1f}° ({ci(r, 'mcp_ip_ci')}) | "
                 f"{r['k']:.2f} ({ci(r, 'k_ci', 2)}) | {h['C']:.2f} / {h['Beff']:.2f} / {h['Eeff']:.2f} | {cm['K0']:.2f} / {cm['K']:.2f} | {', '.join(r['ik_flags']) or '—'} |")
    L += ["", f"## Across participants (n = {n}; one value per participant; mean CI = participant bootstrap)", "",
          "| statistic | median (IQR) | mean (95 % CI) | range |", "|---|---|---|---|"]
    lab = {"mcp_incl": "MCP axis inclination to proximal bone (°)", "ip_incl": "IP axis inclination (°)", "mcp_ip_angle": "MCP–IP axis angle (°)",
           "abs_k": "CMC coupled axial |k| (rad/rad; sign not comparable, see chirality note)", "mcp_explained": "MCP single-axis fraction", "ip_explained": "IP single-axis fraction",
           "seg_mc_mm": "functional metacarpal length (mm)", "seg_prox_mm": "functional proximal phalanx length (mm)", "rigid_rms_prox_p50_mm": "Prox cluster rigid-fit RMS (mm)"}
    for k, s in summary.items():
        L.append(f"| {lab[k]} | {s['median']:.2f} ({s['iqr'][0]:.2f}–{s['iqr'][1]:.2f}) | {s['mean']:.2f} ({s['mean_ci95_participant_bootstrap'][0]:.2f}–{s['mean_ci95_participant_bootstrap'][1]:.2f}) | {s['min']:.2f}–{s['max']:.2f} |")
    w, dd = wins, deltas
    L += ["", "## Model comparison across participants (identical observations per participant; held-out task = RoM_Th_Opp_Base)", "",
          f"- Beff better than C (legacy parallel/perpendicular hinges) on the held-out task: **{w['Beff_better_than_C_heldout_task']}/{n}**; "
          f"paired C − Beff = {dd['C_minus_Beff_heldout_task_deg']['mean']:.2f}° (95 % CI {dd['C_minus_Beff_heldout_task_deg']['ci95'][0]:.2f}…{dd['C_minus_Beff_heldout_task_deg']['ci95'][1]:.2f}).",
          f"- Eeff better than Beff on the held-out task: {w['Eeff_better_than_Beff_heldout_task']}/{n}; paired Beff − Eeff = {dd['Beff_minus_Eeff_heldout_task_deg']['mean']:.2f}° "
          f"({dd['Beff_minus_Eeff_heldout_task_deg']['ci95'][0]:.2f}…{dd['Beff_minus_Eeff_heldout_task_deg']['ci95'][1]:.2f}); Eeff has 2 more axis parameters AND an extra DOF per frame, "
          f"so part of its gain is flexibility. IP improvement by Eeff (> 0.1°) on held-out trials: {w['Eeff_better_than_Beff_heldout_trials_IP']}/{n}.",
          f"- CMC with coupled axial rotation (K) better than without (K0) on the held-out task: **{w['K_better_than_K0_heldout_task']}/{n}**; paired K0 − K = "
          f"{dd['K0_minus_K_cmc_heldout_task_deg']['mean']:.2f}° ({dd['K0_minus_K_cmc_heldout_task_deg']['ci95'][0]:.2f}…{dd['K0_minus_K_cmc_heldout_task_deg']['ci95'][1]:.2f}).",
          f"- Signed k by detected side: left n={k_by_side['left']['n_participants']} median {k_by_side['left']['median_k']:.2f}, positive {k_by_side['left']['n_positive']}; "
          f"right n={k_by_side['right']['n_participants']} median {k_by_side['right']['median_k']:.2f}, positive {k_by_side['right']['n_positive']}.",
          "", "**Chirality issue (open).** " + CHIRALITY_NOTE,
          "", "k convention: axial rotation about the functional CMC→MCP axis per radian of CMC flexion about the palm normal, canonical right-hand palm frame "
          "(left hands explicitly reflected); identical for every participant."]
    L += ["", "## Data issues and decisions", "",
          "- **Recorded hand varies by participant** (both left and right hands occur). Side = sign of the stronger of two cues (opposition moves the "
          "distal thumb cluster palmar; index flexion moves the index fingertip marker palmar), |dz| < 1 cm = ambiguous. Left hands are converted to "
          "the canonical right hand by the explicit reflection diag(−1,1,1).",
          "- Cue disagreements / ambiguous: " + (", ".join(f"{k} ({'disagree' if v.get('agree') is False else ''}{' ambiguous' if v.get('ambiguous') else ''})"
                                                       for k, v in hs.items() if v.get("agree") is False or v.get("ambiguous")) or "none") + ".",
          "- Tasks without TrialBounds in the source (split into six contiguous time blocks = pseudo-trials): " +
          (", ".join(f"{r['participant']}: {', '.join(r['pseudo_trial_tasks'])}" for r in rows if r["pseudo_trial_tasks"]) or "none") + ".",
          "- Participants extracted but without a usable static calibration: " + (", ".join(k for k, v in hs.items() if v.get("side") is None) or "none") + "."]
    (ROOT / "docs/reports/m6-bham-multi_M7_INPUTS.md").write_text("\n".join(L) + "\n")
    print(f"participants {len(rows)}, usable {n}")


if __name__ == "__main__":
    main()
