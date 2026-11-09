"""M7 empirical uncertainty model for the BHaM thumb study (one participant per run; R1).

  python tools/m7_bham_uncertainty.py --subset <scratch>/bham_subset/B002 [--reps 20]
Writes web/samples/m7_bham_uncertainty_<pid>.json (the population layer is added by tools/m7_bham_population.py).

Components (each reported as ESTIMATED, SCENARIO or NOT ESTIMABLE from BHaM):
  U1 marker measurement noise ........ ESTIMATED: static trial (Original export), frame-difference noise sigma = sd(diff)/sqrt(2)
                                        and total static sd (noise + postural sway), per cluster
  U2 skin-marker movement vs bone .... NOT ESTIMABLE as a rigid sliding of a whole cluster (no bone reference registered to the
                                        mocap); its NON-RIGID part is bounded by U3. Propagated as labelled SCENARIOS (1 mm/1°, 3 mm/3°
                                        smooth rigid cluster perturbations, ~1 s correlation): assumptions, not measurements
  U3 cluster rigid-fit residual ...... ESTIMATED: movement-trial RMS minus static RMS (non-rigid deformation)
  U4 joint-centre fitting ............ ESTIMATED: centre spread under the trial bootstrap WITH recomputation
  U5 functional-axis estimation ...... ESTIMATED: as U4 (axes, inclinations, MCP-IP angle, k refitted with 3 starts)
  U6 trial-to-trial .................. ESTIMATED: the resampling unit is the TRIAL (frames never treated as independent)
  U7 session-to-session .............. NOT ESTIMABLE: one hand session per participant
  U8 participant-to-participant ...... ESTIMATED in tools/m7_bham_population.py (random-effects, participant bootstrap)
  U9 model structure ................. ESTIMATED as the spread of k across CMC structures (K vs FreeK) and the solver bias on
                                        synthetic data with known k (tests/test_bham_handside.py)
"""
from __future__ import annotations
import argparse, json, math, sys, time
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as Rot

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.datasets import bham_thumb as T  # noqa: E402

D = math.degrees
AX_TASKS = ("RoM_Th_FE", "RoM_Th_Opp_Tip", "RoM_Th_Opp_Base")
CMC_TASKS = ("RoM_Th_FE", "RoM_Th_ABAD_Palmar", "RoM_Th_ABAD_Radial", "RoM_Th_Opp_Tip")
ALL = tuple(sorted(set(AX_TASKS + CMC_TASKS)))
HZ = 100.0


def ang(a, b):
    return D(math.acos(min(1.0, abs(float(np.dot(a, b))) / (np.linalg.norm(a) * np.linalg.norm(b)))))


def trials(tm, n):
    tb = tm.get("TrialBounds")
    if not isinstance(tb, list) or len(tb) < 7:
        e = np.linspace(0, n, 7).astype(int)
        return [(int(e[i]), int(e[i + 1])) for i in range(6)], True
    rows = np.array([float(x) for x in tb]).reshape(-1, 7)
    return [(max(0, int(r[1]) - 1), min(n, int(r[4]))) for r in rows], False


class Study:
    def __init__(self, subset):
        self.z = np.load(subset + ".npz"); self.meta = json.load(open(subset + ".json")); self.pid = self.meta["participant"]
        self.mk = self.meta["tasks"]["Static_Calibration"]["FilteredTrajectories"]["attrs"]["Markers"]
        self.mi = {m: i for i, m in enumerate(self.mk)}
        self.idx = {g: [self.mi[m] for m in names] for g, names in T.GROUPS.items()}
        hd = json.loads((ROOT / "web/samples/m7_bham_handside.json").read_text())["participants"][self.pid]
        S = np.array([-1.0, 1, 1]) if hd["reflect_filtered_to_canonical_right"] else np.ones(3)
        self.hand = hd
        self.X = {t: self.by_name(t, "FilteredTrajectories") * S for t in ALL + ("Static_Calibration",)}
        self.XO = {t: self.by_name(t, "OriginalTrajectories") * S for t in ("Static_Calibration",) + ALL
                   if f"{t}/OriginalTrajectories" in self.z.files}
        self.tr, self.pseudo = {}, []
        for t in ALL:
            self.tr[t], ps = trials(self.meta["tasks"][t], len(self.X[t]))
            if ps:
                self.pseudo.append(t)

    def by_name(self, t, kind):
        tm_ = self.meta["tasks"][t][kind]["attrs"]["Markers"]
        A = self.z[f"{t}/{kind}"][:, 2:].reshape(-1, len(tm_), 3) / 1000.0
        O = np.full((len(A), len(self.mk), 3), np.nan)
        for j, nm in enumerate(tm_):
            if nm in self.mk:
                O[:, self.mk.index(nm)] = A[:, j]
        return O

    # ------------------------------------------------------------------ U1 / U3 measured directly
    def marker_noise(self):
        out = {}
        for kind, X in (("original", self.XO.get("Static_Calibration")), ("filtered", self.X["Static_Calibration"])):
            if X is None:
                continue
            g = {}
            for grp, ii in self.idx.items():
                d = np.diff(X[:, ii], axis=0)
                with np.errstate(all="ignore"):
                    noise = np.nanmedian(np.nanstd(d, axis=0) / math.sqrt(2)) * 1e3
                    sd = np.nanmedian(np.nanstd(X[:, ii], axis=0)) * 1e3
                g[grp] = {"framediff_noise_sd_mm": float(noise), "static_total_sd_mm": float(sd)}
            out[kind] = g
        st = np.nanmean(self.X["Static_Calibration"], axis=0)
        rig = {}
        for grp, ii in self.idx.items():
            ps = T.segment_poses(self.X["Static_Calibration"], ii, st[ii])
            mv = np.concatenate([T.segment_poses(self.X[t][::5], ii, st[ii])["rms"] for t in AX_TASKS])
            rig[grp] = {"static_rms_mm_p50": float(np.nanmedian(ps["rms"]) * 1e3), "movement_rms_mm_p50": float(np.nanmedian(mv) * 1e3),
                        "movement_rms_mm_p95": float(np.nanpercentile(mv, 95) * 1e3),
                        "nonrigid_excess_mm": float(math.sqrt(max(np.nanmedian(mv) ** 2 - np.nanmedian(ps["rms"]) ** 2, 0)) * 1e3)}
        return {"U1_marker_noise": out, "U3_cluster_rigidity": rig, "static_frames": int(len(self.X["Static_Calibration"]))}

    # ------------------------------------------------------------------ full pipeline on a (possibly perturbed) data set
    def pipeline(self, X, sample, k_starts=3, structures=("K",)):
        st = np.nanmean(X["Static_Calibration"], axis=0)
        tpl = {g: st[self.idx[g]] for g in self.idx}
        P = T.palm_frame({m: st[self.mi[m]] for m in ("Radius", "Ulna", "3DistMC", "2DistMC", "5DistMC")})
        poses = {}
        for t in ALL:
            ii = np.concatenate([np.arange(s, e) for s, e in sample[t]]) if sample[t] else np.zeros(0, int)
            poses[t] = {g: T.segment_poses(X[t][ii], self.idx[g], tpl[g]) for g in self.idx}
        cat = lambda g: {k: np.concatenate([poses[t][g][k] for t in AX_TASKS]) for k in ("R", "t", "valid")}
        cen = {n: T.score_centre(cat(a), cat(b)) for n, (a, b) in {"CMC": ("palm", "MC"), "MCP": ("MC", "Prox"), "IP": ("Prox", "Dist")}.items()}
        c_cmc, c_mcp, c_ip = (cen[n]["c_parent"] for n in ("CMC", "MCP", "IP"))
        prox = (c_ip - c_mcp) / np.linalg.norm(c_ip - c_mcp); mc = (c_mcp - c_cmc) / np.linalg.norm(c_mcp - c_cmc)
        rel = lambda t, a, b: T.relative(poses[t][a], poses[t][b])
        Rm = np.concatenate([rel(t, "MC", "Prox")[0] for t in AX_TASKS]); Ri = np.concatenate([rel(t, "Prox", "Dist")[0] for t in AX_TASKS])
        um, ui = T.hinge_axis(Rm)["axis"], T.hinge_axis(Ri)["axis"]
        wr = 0.5 * (st[self.mi["Radius"]] + st[self.mi["Ulna"]])
        out = {"mcp_incl": 90 - ang(um, prox), "ip_incl": 90 - ang(ui, prox), "mcp_ip": ang(um, ui),
               "len_mc_mm": float(np.linalg.norm(c_mcp - c_cmc) * 1e3), "len_prox_mm": float(np.linalg.norm(c_ip - c_mcp) * 1e3),
               "centres_palm_mm": {n: (P.T @ (cen[n]["c_parent"] - wr) * 1e3).tolist() for n in cen},
               "axes_palm": {"mcp": (P.T @ um).tolist(), "ip": (P.T @ ui).tolist()}}
        Rc = []
        for t in CMC_TASKS:
            R_, v = rel(t, "palm", "MC")
            Rc.append(R_[v][::20])
        Rc = np.concatenate(Rc)
        for sname in structures:
            f = T.CmcModels(sname, P, mc).fit(Rc, starts=min(k_starts, 2), k_starts=(-1.5, -0.5, 0.5, 1.5) if k_starts > 1 else (-1.0,), k_bound=3.0)
            out[f"k_{sname}"] = f["k"]
        return out

    def full_sample(self):
        return {t: list(self.tr[t]) for t in ALL}

    def boot_sample(self, rng):
        return {t: [self.tr[t][i] for i in rng.integers(0, len(self.tr[t]), len(self.tr[t]))] for t in ALL}

    # ------------------------------------------------------------------ perturbations
    def add_noise(self, X, sd_m, rng):
        return {t: v + rng.normal(0, sd_m, v.shape) for t, v in X.items()}

    def add_sta(self, X, trans_m, rot_deg, rng, corr_s=1.0):
        """Smooth rigid perturbation of each thumb cluster (MC, Prox, Dist) about its centroid: an ASSUMED skin-sliding scenario."""
        out = {t: v.copy() for t, v in X.items()}
        for t, v in out.items():
            n = len(v)
            for g in ("MC", "Prox", "Dist"):
                ii = self.idx[g]
                sig = corr_s * HZ / 2.0
                w = gaussian_filter1d(rng.normal(size=(n, 3)), sig, axis=0); w /= max(np.std(w), 1e-12)
                d = gaussian_filter1d(rng.normal(size=(n, 3)), sig, axis=0); d /= max(np.std(d), 1e-12)
                if t == "Static_Calibration":
                    w, d = w * 0 + w.mean(0), d * 0 + d.mean(0)          # static: a constant offset only
                R = Rot.from_rotvec(np.radians(rot_deg) / math.sqrt(3) * w).as_matrix()
                c = np.nanmean(v[:, ii], axis=1, keepdims=True)
                v[:, ii] = np.einsum("nij,nmj->nmi", R, v[:, ii] - c) + c + trans_m / math.sqrt(3) * d[:, None, :]
        return out


def summarise(rows, point):
    keys = [k for k in point if isinstance(point[k], float) and rows and all(k in r for r in rows)]
    s = {}
    for k in keys:
        v = np.array([r[k] for r in rows if np.isfinite(r[k])])
        s[k] = {"sd": float(np.std(v, ddof=1)) if len(v) > 1 else None, "ci95": [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) > 2 else None, "n": int(len(v))}
    if rows and "centres_palm_mm" in rows[0]:
        s["centre_spread_mm_p95"] = {n: float(np.percentile([np.linalg.norm(np.array(r["centres_palm_mm"][n]) - np.array(point["centres_palm_mm"][n])) for r in rows], 95))
                                     for n in point["centres_palm_mm"]}
        s["axis_spread_deg_p95"] = {j: float(np.percentile([ang(np.array(r["axes_palm"][j]), np.array(point["axes_palm"][j])) for r in rows], 95)) for j in ("mcp", "ip")}
    return s


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--subset", required=True); ap.add_argument("--reps", type=int, default=20); a = ap.parse_args()
    t0 = time.time()
    S = Study(a.subset)
    meas = S.marker_noise()
    sd_noise = meas["U1_marker_noise"].get("original", meas["U1_marker_noise"]["filtered"])
    sd_noise_m = float(np.median([v["framediff_noise_sd_mm"] for v in sd_noise.values()])) / 1e3
    point = S.pipeline(S.X, S.full_sample(), structures=("K", "FreeK"))
    rng = np.random.default_rng(0)
    sc = {}
    sc["U6_trial_bootstrap_recomputed"] = [S.pipeline(S.X, S.boot_sample(rng)) for _ in range(a.reps)]
    sc["U1_marker_noise_mc"] = [S.pipeline(S.add_noise(S.X, sd_noise_m, rng), S.full_sample(), k_starts=1) for _ in range(max(5, a.reps // 2))]
    sc["U2_sta_scenario_1mm_1deg"] = [S.pipeline(S.add_sta(S.X, 0.001, 1.0, rng), S.full_sample(), k_starts=1) for _ in range(max(5, a.reps // 2))]
    sc["U2_sta_scenario_3mm_3deg"] = [S.pipeline(S.add_sta(S.X, 0.003, 3.0, rng), S.full_sample(), k_starts=1) for _ in range(max(5, a.reps // 2))]
    sc["combined_trial_noise_sta1"] = [S.pipeline(S.add_sta(S.add_noise(S.X, sd_noise_m, rng), 0.001, 1.0, rng), S.boot_sample(rng)) for _ in range(a.reps)]
    m6 = ROOT / f"web/samples/m6_bham_bootstrap_{S.pid}.json"
    out = {"schema": "gesture-os/bham-uncertainty@1", "milestone": "M7", "participant": S.pid, "evidence_level": "R1",
           "hand": {k: S.hand[k] for k in ("recorded_side", "confidence", "reflect_filtered_to_canonical_right")},
           "measured": meas, "noise_sd_used_mm": sd_noise_m * 1e3, "point": point,
           "scenarios": {k: summarise(v, point) for k, v in sc.items()},
           "structure_U9": {"k_K": point["k_K"], "k_FreeK": point["k_FreeK"], "abs_difference": abs(point["k_K"] - point["k_FreeK"]),
                            "synthetic_solver_bias_note": "known k = -0.80 recovered as -0.84 (right) / -0.84 (canonicalised left) on noise-free synthetic data: ~0.04 bias of the CmcModels solver (tests/test_bham_handside.py)"},
           "m6_trial_bootstrap_fixed_geometry": json.loads(m6.read_text())["cmc_k"] if m6.exists() else None,
           "pseudo_trial_tasks": S.pseudo, "reps": a.reps, "runtime_s": round(time.time() - t0, 1),
           "not_estimable": {"U2_rigid_skin_sliding": "no bone reference registered to the motion capture (MRI subset is static and not co-registered)",
                             "U7_session_to_session": "one hand session per participant"},
           "assumptions": ["STA scenarios are assumed magnitudes, not measured", "noise added on top of already-filtered data (conservative)",
                           "trial = resampling unit; frames within a trial never treated as independent"]}
    (ROOT / f"web/samples/m7_bham_uncertainty_{S.pid}.json").write_text(json.dumps(out, indent=1, default=float))
    print(f"{S.pid} done in {out['runtime_s']} s")


if __name__ == "__main__":
    main()
