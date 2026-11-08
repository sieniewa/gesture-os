"""M6 trial-level bootstrap uncertainty for the BHaM thumb study (participant-level resampling needs >1 participant).

  python tools/m6_bham_bootstrap.py --subset <scratch>/bham_subset/B002 [--reps 40] [--reps-k 20]
Writes web/samples/m6_bham_bootstrap_<pid>.json and docs/reports/m6-bham-bootstrap.md.

Resampling unit = TRIAL (TrialBounds), never frames: adjacent frames are not independent. Within each task, trials are drawn
with replacement; all frames of a drawn trial are used. Reported for every statistic: number of participants and trials.
k convention (for cross-participant comparison): axial rotation about the functional metacarpal axis (CMC->MCP centre line)
per radian of CMC flexion about the palm normal, canonical right-hand palm frame (M7: chirality adjudicated; Filtered left arms are pre-mirrored by the authors), fitted
with the CmcModels "K" structure (abduction axis in the palm plane, moving with flexion).
"""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.datasets import bham_thumb as T  # noqa: E402

D = math.degrees
PSEUDO_TRIAL_TASKS: set = set()
NOTE = "**Scope of these intervals.** Trials are resampled; the functional metacarpal axis, the SCoRE centres and the palm frame are held at their point estimates, and each k refit uses one start from the point solution. The intervals therefore express trial-to-trial repeatability within one participant and one session. They are not between-person variability, and they are not measurement accuracy. A narrow k interval means only that this participant's trials agree with each other under this model structure (M7: docs/reports/m7-bham-population.md re-evaluates it with recomputed geometry, marker noise, skin-sliding scenarios and structure)."
AX_TASKS = ("RoM_Th_FE", "RoM_Th_Opp_Tip", "RoM_Th_Opp_Base")
CMC_TASKS = ("RoM_Th_FE", "RoM_Th_ABAD_Palmar", "RoM_Th_ABAD_Radial", "RoM_Th_Opp_Tip")


def ang(a, b):
    return D(math.acos(min(1.0, abs(float(np.dot(a, b))) / (np.linalg.norm(a) * np.linalg.norm(b)))))


def trials(tm, n):
    """Trials from the source TrialBounds; if the source has none, six contiguous time-disjoint blocks are used and the task is
    recorded in PSEUDO_TRIAL_TASKS (labelled 'pseudo-trials, no TrialBounds in source')."""
    tb = tm.get("TrialBounds")
    if not isinstance(tb, list) or len(tb) < 7:
        PSEUDO_TRIAL_TASKS.add(tm.get("TaskName", "?"))
        e = np.linspace(0, n, 7).astype(int)
        return [(int(e[i]), int(e[i + 1])) for i in range(6)]
    rows = np.array([float(x) for x in tb]).reshape(-1, 7)
    return [(max(0, int(r[1]) - 1), min(n, int(r[4]))) for r in rows]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--subset", required=True)
    ap.add_argument("--reps", type=int, default=40); ap.add_argument("--reps-k", type=int, default=20)
    ap.add_argument("--k-only", action="store_true", help="M7: redo only the k bootstrap with the robust k solver; keep the axes block of the existing JSON")
    a = ap.parse_args()
    z = np.load(a.subset + ".npz"); meta = json.load(open(a.subset + ".json")); pid = meta["participant"]
    mk = meta["tasks"]["Static_Calibration"]["FilteredTrajectories"]["attrs"]["Markers"]
    mi = {m: i for i, m in enumerate(mk)}
    def by_name(t):
        tm_ = meta["tasks"][t]["FilteredTrajectories"]["attrs"]["Markers"]
        A = z[f"{t}/FilteredTrajectories"][:, 2:].reshape(-1, len(tm_), 3) / 1000.0
        O = np.full((len(A), len(mk), 3), np.nan)
        for j, nm in enumerate(tm_):
            if nm in mk:
                O[:, mk.index(nm)] = A[:, j]
        return O
    X = {t: by_name(t) for t in set(AX_TASKS + CMC_TASKS + ("Static_Calibration",))}
    idx = {g: [mi[m] for m in names] for g, names in T.GROUPS.items()}

    def setup():
        st_ = np.nanmean(X["Static_Calibration"], axis=0)
        return st_, {g: st_[idx[g]] for g in idx}, T.palm_frame({m: st_[mi[m]] for m in ("Radius", "Ulna", "3DistMC", "2DistMC", "5DistMC")})
    st, tpl, P = setup()
    # hand side (M7): adjudicated reflection flag for the Filtered export (see m5_bham_thumb.py / m7_bham_handside.py)
    HAND_DECISION = json.loads((ROOT / "web/samples/m7_bham_handside.json").read_text())["participants"].get(pid)
    if not HAND_DECISION or HAND_DECISION.get("reflect_filtered_to_canonical_right") is None:
        raise SystemExit(f"{pid}: no hand-side adjudication")
    reflected = bool(HAND_DECISION["reflect_filtered_to_canonical_right"])
    if reflected:                                                  # left hand -> canonical right by explicit reflection
        X = {t: v * np.array([-1.0, 1, 1]) for t, v in X.items()}
        st, tpl, P = setup()
    poses = {t: {g: T.segment_poses(X[t], idx[g], tpl[g]) for g in idx} for t in X if t != "Static_Calibration"}
    rel = {t: {"MCP": T.relative(poses[t]["MC"], poses[t]["Prox"])[0], "IP": T.relative(poses[t]["Prox"], poses[t]["Dist"])[0],
               "CMC": T.relative(poses[t]["palm"], poses[t]["MC"])[0]} for t in poses}
    tr = {t: trials(meta["tasks"][t], len(X[t])) for t in poses}
    # centres (point estimate) for bone axes
    cat = lambda g: {k: np.concatenate([poses[t][g][k] for t in poses]) for k in ("R", "t", "valid")}
    c_cmc = T.score_centre(cat("palm"), cat("MC"))["c_parent"]; c_mcp = T.score_centre(cat("MC"), cat("Prox"))["c_parent"]
    c_ip = T.score_centre(cat("Prox"), cat("Dist"))["c_parent"]
    prox_axis = (c_ip - c_mcp) / np.linalg.norm(c_ip - c_mcp); mc_axis = (c_mcp - c_cmc) / np.linalg.norm(c_mcp - c_cmc)

    def axes_stats(sample):
        Rm = np.concatenate([rel[t]["MCP"][s:e] for t, s, e in sample]); Ri = np.concatenate([rel[t]["IP"][s:e] for t, s, e in sample])
        um, ui = T.hinge_axis(Rm)["axis"], T.hinge_axis(Ri)["axis"]
        return um, ui, {"mcp_incl": 90 - ang(um, prox_axis), "ip_incl": 90 - ang(ui, prox_axis), "mcp_ip": ang(um, ui)}
    rng = np.random.default_rng(0)
    if a.k_only:
        axes = json.loads((ROOT / f"web/samples/m6_bham_bootstrap_{pid}.json").read_text())["axes"]
    else:
        full = [(t, s, e) for t in AX_TASKS for s, e in tr[t]]
        um0, ui0, s0 = axes_stats(full)
        boots = []
        for _ in range(a.reps):
            samp = [(t, *tr[t][i]) for t in AX_TASKS for i in rng.integers(0, len(tr[t]), len(tr[t]))]
            um, ui, s = axes_stats(samp)
            boots.append({"mcp_axis_dev": ang(um, um0), "ip_axis_dev": ang(ui, ui0), **s})
        q = lambda k: [float(np.percentile([b[k] for b in boots], 2.5)), float(np.percentile([b[k] for b in boots], 97.5))]
        axes = {"n_participants": 1, "n_trials": {t: len(tr[t]) for t in AX_TASKS}, "reps": a.reps,
                "point": s0, "ci95": {k: q(k) for k in ("mcp_incl", "ip_incl", "mcp_ip")},
                "axis_direction_deviation_p95_deg": {"mcp": float(np.percentile([b["mcp_axis_dev"] for b in boots], 95)),
                                                     "ip": float(np.percentile([b["ip_axis_dev"] for b in boots], 95))}}

    # k bootstrap (trial resampling across the four CMC tasks), 10 Hz -> 20 frames step to bound runtime
    # M7 robust solver: point = multi-start in k (|k| <= 3); each resample starts from the point estimate (bounded)
    def k_fit(sample, step=20, k_starts=(-1.5, -0.5, 0.5, 1.5), starts=2):
        Rc = np.concatenate([rel[t]["CMC"][s:e:step] for t, s, e in sample])
        Rc = Rc[np.isfinite(Rc).all(axis=(1, 2))]
        return T.CmcModels("K", P, mc_axis).fit(Rc, starts=starts, k_starts=k_starts, k_bound=3.0)["k"], len(Rc)
    k0, n0 = k_fit([(t, s, e) for t in CMC_TASKS for s, e in tr[t]])
    ks = []
    for _ in range(a.reps_k):
        samp = [(t, *tr[t][i]) for t in CMC_TASKS for i in rng.integers(0, len(tr[t]), len(tr[t]))]
        ks.append(k_fit(samp, k_starts=(k0,), starts=1)[0])
    kres = {"n_participants": 1, "n_trials": {t: len(tr[t]) for t in CMC_TASKS}, "reps": a.reps_k, "frames_per_fit": n0,
            "point": k0, "ci95": [float(np.percentile(ks, 2.5)), float(np.percentile(ks, 97.5))], "sd": float(np.std(ks, ddof=1)),
            "m5_naive_gauss_newton_sd": 0.02 if pid == "B002" else None, "solver": "M7 robust (multi-start k, |k| <= 3; resamples start at the point estimate)", "convention": __doc__.split("k convention")[1].split('"""')[0].strip()}
    out = {"schema": "gesture-os/bham-bootstrap@1", "milestone": "M7 (rerun after the chirality audit)", "participant": pid, "evidence_level": "R1",
           "hand_reflected_to_canonical_right": bool(reflected), "hand_decision": HAND_DECISION,
           "resampling_unit": "trial", "axes": axes, "cmc_k": kres, "pseudo_trial_tasks": sorted(PSEUDO_TRIAL_TASKS),
           "participant_level": "trial-level only here; participant-level analysis in tools/m7_bham_population.py",
           "disclaimer": "Within-participant (trial-level) uncertainty only, geometry held fixed (see m7_bham_uncertainty.py for recomputed geometry); no population inference."}
    (ROOT / f"web/samples/m6_bham_bootstrap_{pid}.json").write_text(json.dumps(out, indent=1))
    L = [f"# M6: trial-level bootstrap for the BHaM thumb study — {pid} (generated by `python/tools/m6_bham_bootstrap.py`)", "", "> " + out["disclaimer"], "",
         f"Resampling unit: trial (frames within a trial are never treated as independent). Participants: 1. {out['participant_level']}.", "",
         "| statistic | point | 95 % CI (trial bootstrap) | trials used | reps |", "|---|---:|---|---|---:|"]
    nt = ", ".join(f"{t} {n}" for t, n in axes["n_trials"].items())
    for k, lab in (("mcp_incl", "MCP axis inclination to proximal bone (°)"), ("ip_incl", "IP axis inclination to proximal bone (°)"), ("mcp_ip", "MCP–IP axis angle (°)")):
        L.append(f"| {lab} | {axes['point'][k]:.1f} | {axes['ci95'][k][0]:.1f} … {axes['ci95'][k][1]:.1f} | {nt} | {axes['reps']} |")
    L.append(f"| CMC coupled axial k (rad/rad) | {kres['point']:.2f} | {kres['ci95'][0]:.2f} … {kres['ci95'][1]:.2f} (sd {kres['sd']:.2f}" + ("; M5 framewise GN sd 0.02" if pid == "B002" else "") + ") | "
             + ", ".join(f"{t} {n}" for t, n in kres["n_trials"].items()) + f" | {kres['reps']} |")
    L += ["", f"Axis-direction deviation (95th percentile of bootstrap axes from the point estimate): MCP {axes['axis_direction_deviation_p95_deg']['mcp']:.1f}°, "
          f"IP {axes['axis_direction_deviation_p95_deg']['ip']:.1f}°.", "", f"k convention: {kres['convention']}", "", NOTE]
    name = "m6-bham-bootstrap.md" if pid == "B002" else f"bham/m6-bham-bootstrap-{pid}.md"
    (ROOT / "docs/reports" / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/reports" / name).write_text("\n".join(L) + "\n")
    print("done")


if __name__ == "__main__":
    main()
