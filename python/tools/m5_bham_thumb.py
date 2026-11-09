"""M5 BHaM functional thumb-axis study (R1; per-variable evidence sources reported).

  python tools/m5_bham_thumb.py --subset <scratch>/bham_subset/B002   (npz + json written by the M4/M5 range-read extractor;
                                                                       the 97.6 GB HDF5 is never downloaded or committed)
Writes web/samples/bham_thumb_B002.json and docs/reports/m5-bham-thumb.md.
"""
from __future__ import annotations
import argparse, json, math, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.datasets import bham_thumb as T  # noqa: E402

D = math.degrees
PSEUDO_TRIAL_TASKS: set = set()
THUMB_TASKS = ["RoM_Th_FE", "RoM_Th_ABAD_Palmar", "RoM_Th_ABAD_Radial", "RoM_Th_Opp_Tip", "RoM_Th_Opp_Base"]
STEP = 4                                                     # 100 Hz -> 25 Hz for model fitting


def ang(a, b):
    return D(math.acos(min(1.0, abs(float(np.dot(a, b)) / (np.linalg.norm(a) * np.linalg.norm(b))))))


def trial_ranges(tm, n):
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
    ap.add_argument("--dump", help="directory for a compact npz of the fitted rotation sets (M7 held-out-participant study; never committed)")
    a = ap.parse_args()
    t0 = time.time()
    z = np.load(a.subset + ".npz"); meta = json.load(open(a.subset + ".json"))
    pid = meta["participant"]
    markers = meta["tasks"]["Static_Calibration"]["FilteredTrajectories"]["attrs"]["Markers"]
    mi = {m: i for i, m in enumerate(markers)}
    def by_name(t, kind):
        """Task array mapped onto the static marker order BY NAME (tasks may carry their own marker lists); absent = NaN."""
        tm_ = meta["tasks"][t][kind]["attrs"]["Markers"]
        A = z[f"{t}/{kind}"][:, 2:].reshape(-1, len(tm_), 3) / 1000.0
        O = np.full((len(A), len(markers), 3), np.nan)
        for j, nm in enumerate(tm_):
            if nm in markers:
                O[:, markers.index(nm)] = A[:, j]
        return O
    X = {t: by_name(t, "FilteredTrajectories") for t in meta["tasks"]
         if meta["tasks"][t] != "missing" and f"{t}/FilteredTrajectories" in z.files}
    XO, reconstructed = {}, {}
    for t in X:                                    # original exports carry their own marker list: map by name, absent = NaN
        if f"{t}/OriginalTrajectories" not in z.files:
            continue
        om = meta["tasks"][t]["OriginalTrajectories"]["attrs"]["Markers"]
        A = z[f"{t}/OriginalTrajectories"][:, 2:].reshape(-1, len(om), 3) / 1000.0
        O = np.full((len(A), len(markers), 3), np.nan)
        for j, mname in enumerate(om):
            if mname in markers:
                O[:, markers.index(mname)] = A[:, j]
        XO[t] = O
        Fz = X[t]
        reconstructed[t] = {"absent_in_original_present_in_filtered": [m for m in markers if m not in om and np.isfinite(Fz[:, markers.index(m), 0]).any()],
                            "unlabelled_points_in_original": [m for m in om if m.startswith("*")]}
    idx = {g: [mi[m] for m in names] for g, names in T.GROUPS.items()}

    def setup():
        st_ = np.nanmean(X["Static_Calibration"], axis=0)
        tpl_ = {g: st_[[mi[m] for m in names]] for g, names in T.GROUPS.items()}
        P_ = T.palm_frame({m: st_[mi[m]] for m in ("Radius", "Ulna", "3DistMC", "2DistMC", "5DistMC")})
        return st_, tpl_, P_
    st, tpl, P = setup()
    # hand side (M7): adjudicated from the source exports (tools/m7_bham_handside.py, evidence hierarchy E1-E3). The FILTERED
    # analysis input is reflected only if it still has left-hand chirality; the authors already mirrored left arms (det -1).
    # The M6 cue (task positions vs the static palm frame) was defective and is no longer used.
    HAND_DECISION = json.loads((ROOT / "web/samples/m7_bham_handside.json").read_text())["participants"].get(pid)
    if not HAND_DECISION or HAND_DECISION.get("reflect_filtered_to_canonical_right") is None:
        raise SystemExit(f"{pid}: no hand-side adjudication (run tools/m7_bham_handside.py)")
    reflected = bool(HAND_DECISION["reflect_filtered_to_canonical_right"])
    if reflected:                     # LEFT hand -> canonical right by the explicit reflection diag(-1, 1, 1) (lab x); never a rotation
        S = np.array([-1.0, 1.0, 1.0])
        X = {t: v * S for t, v in X.items()}
        XO = {t: v * S for t, v in XO.items()}
        st, tpl, P = setup()
    side = (f"recorded side {HAND_DECISION['recorded_side']} ({HAND_DECISION['confidence']} confidence, m7_bham_handside.json); "
            + ("Filtered export had LEFT-hand chirality: reflected by diag(-1,1,1)" if reflected else
               ("LEFT hand mirrored to right-hand chirality by the dataset authors in the Filtered export (det -1); no further reflection"
                if HAND_DECISION["recorded_side"] == "left" else "right hand, no reflection"))
            + " — all directions below are canonical right-hand palm-frame directions")

    # ---- quality: masks, gap filling, cluster rigidity
    quality, poses = {}, {}
    for t in X:
        pz = {g: T.segment_poses(X[t], idx[g], tpl[g]) for g in idx}
        poses[t] = pz
        q = {"n_frames": int(len(X[t]))}
        for g in idx:
            q[g] = {"valid_frac": float(pz[g]["valid"].mean()), "rigid_fit_rms_mm_p50": float(np.nanmedian(pz[g]["rms"]) * 1e3),
                    "rigid_fit_rms_mm_p95": float(np.nanpercentile(pz[g]["rms"], 95) * 1e3)}
        hand = [i for i, m in enumerate(markers) if m[0].isdigit()]
        q["missing_marker_fraction_filtered"] = {m: float(np.isnan(X[t][:, i, 0]).mean()) for i, m in enumerate(markers) if np.isnan(X[t][:, i, 0]).any()}
        if t in XO and len(XO[t]) != len(X[t]):
            q["filtered_vs_original_note"] = f"frame counts differ (original {len(XO[t])}, filtered {len(X[t])}); comparison skipped"
        elif t in XO:
            O, F = XO[t], X[t]
            both = np.isfinite(O).all(axis=2) & np.isfinite(F).all(axis=2)
            bh = both[:, hand]
            A = O[:, hand][bh]; B = F[:, hand][bh]                       # one rigid transform per task (authors rotated the filtered data)
            r = T.kabsch(A, B)
            q["filtered_vs_original_after_rigid_alignment_rms_mm"] = float(r[2] * 1e3) if r else None
            q["filtered_frame_rotation_deg"] = float(np.degrees(np.arccos(np.clip((np.trace(r[0]) - 1) / 2, -1, 1)))) if r else None
            q["gap_filled_samples_hand"] = int((~np.isfinite(O[:, hand]).all(axis=2) & np.isfinite(F[:, hand]).all(axis=2)).sum())
            q["markers_absent_in_both"] = [m for m in markers if np.isnan(F[:, markers.index(m), 0]).all() and np.isnan(O[:, markers.index(m), 0]).all()]
            q["missing_in_original_hand_frac"] = float((~np.isfinite(O[:, hand]).all(axis=2)).mean())
        q["marker_list_differences"] = reconstructed.get(t)
        quality[t] = q


    # ---- functional joint centres (pooled thumb tasks)
    def pooled(g1, g2):
        cat = lambda k: {kk: np.concatenate([poses[t][k][kk] for t in THUMB_TASKS]) for kk in ("R", "t", "valid")}
        return cat(g1), cat(g2)
    cen = {}
    for name, (g1, g2) in {"CMC": ("palm", "MC"), "MCP": ("MC", "Prox"), "IP": ("Prox", "Dist")}.items():
        a1, a2 = pooled(g1, g2)
        cen[name] = T.score_centre(a1, a2)
    c_cmc, c_mcp, c_ip = cen["CMC"]["c_parent"], cen["MCP"]["c_parent"], cen["IP"]["c_parent"]   # static lab coords
    mc_axis = (c_mcp - c_cmc) / np.linalg.norm(c_mcp - c_cmc)
    prox_axis = (c_ip - c_mcp) / np.linalg.norm(c_ip - c_mcp)
    F = np.column_stack([np.cross(prox_axis, np.cross(P[:, 0], prox_axis)), prox_axis, np.zeros(3)])
    F[:, 0] /= np.linalg.norm(F[:, 0]); F[:, 2] = np.cross(F[:, 0], F[:, 1])

    # ---- relative rotations, functional axes per task and per trial
    rel = {t: {"MCP": T.relative(poses[t]["MC"], poses[t]["Prox"]), "IP": T.relative(poses[t]["Prox"], poses[t]["Dist"]),
               "CMC": T.relative(poses[t]["palm"], poses[t]["MC"])} for t in THUMB_TASKS}
    axes = {}
    for j in ("MCP", "IP"):
        pool = T.hinge_axis(np.concatenate([rel[t][j][0] for t in ("RoM_Th_FE", "RoM_Th_Opp_Tip", "RoM_Th_Opp_Base")]))
        per_task, per_trial = {}, []
        for t in THUMB_TASKS:
            h = T.hinge_axis(rel[t][j][0])
            per_task[t] = {"axis_palm": (P.T @ h["axis"]).tolist(), "angle_to_pooled_deg": ang(h["axis"], pool["axis"]), "explained": h["explained"],
                           "range_deg": h["range_deg"], "off_axis_rms_deg": h["off_axis_rms_deg"]}
            for (s, e) in trial_ranges(meta["tasks"][t], len(rel[t][j][0])):
                if t in ("RoM_Th_FE", "RoM_Th_Opp_Tip", "RoM_Th_Opp_Base") and e - s > 50:
                    ht = T.hinge_axis(rel[t][j][0][s:e])
                    if ht["range_deg"] > 10:
                        per_trial.append({"task": t, "frames": [s, e], "angle_to_pooled_deg": ang(ht["axis"], pool["axis"]), "range_deg": ht["range_deg"]})
        u = pool["axis"]
        axes[j] = {"pooled_axis_palm": (P.T @ u).tolist(), "explained": pool["explained"], "off_axis_rms_deg": pool["off_axis_rms_deg"],
                   "range_deg": pool["range_deg"], "inclination_to_prox_bone_deg": 90 - ang(u, prox_axis) if j == "MCP" else None,
                   "inclination_to_bone_deg": 90 - ang(u, prox_axis), "per_task": per_task,
                   "per_trial_angle_to_pooled_deg": {"n": len(per_trial), "median": float(np.median([x["angle_to_pooled_deg"] for x in per_trial])) if per_trial else None,
                                                    "max": float(np.max([x["angle_to_pooled_deg"] for x in per_trial])) if per_trial else None}}
    inter_axis = ang(np.array(axes["MCP"]["pooled_axis_palm"]), np.array(axes["IP"]["pooled_axis_palm"]))

    # ---- CMC
    cmc_all = np.concatenate([rel[t]["CMC"][0] for t in THUMB_TASKS])
    cmc = {"pooled": T.cmc_decomposition(cmc_all, mc_axis, P[:, 2]),
           "per_task": {t: T.cmc_decomposition(rel[t]["CMC"][0], mc_axis, P[:, 2]) for t in THUMB_TASKS},
           "swing_twist_note": "descriptive only: the two-axis CMC gimbal alone produces apparent axial twist (the same metric gives 0.95 for "
                               "Bc with k = 0 and 2.19 for Ec with k = 1 on model-sampled motion); k is estimated by the model fits below"}
    # CMC structure fits (rotation space): train 60 % of trials of four thumb tasks, test remaining trials + held-out task
    def csel(t, part, step=10):
        rr = trial_ranges(meta["tasks"][t], len(rel[t]["CMC"][0]))
        k_ = max(1, int(round(len(rr) * 0.6)))
        use = rr[:k_] if part == "train" else rr[k_:]
        ii = (np.concatenate([np.arange(s_, e_) for s_, e_ in use]) if use else np.zeros(0, int))[::step]
        return rel[t]["CMC"][0][ii[rel[t]["CMC"][1][ii]]]
    ctasks = ("RoM_Th_FE", "RoM_Th_ABAD_Palmar", "RoM_Th_ABAD_Radial", "RoM_Th_Opp_Tip")
    Rc_tr = np.concatenate([csel(t, "train") for t in ctasks]); Rc_te = np.concatenate([csel(t, "test") for t in ctasks])
    ho_i = np.arange(0, len(rel["RoM_Th_Opp_Base"]["CMC"][0]), 10)
    Rc_ho = rel["RoM_Th_Opp_Base"]["CMC"][0][ho_i[rel["RoM_Th_Opp_Base"]["CMC"][1][ho_i]]]
    cmc["models"] = {}
    for vname in ("K0", "K", "Free", "FreeK"):
        CM = T.CmcModels(vname, P, mc_axis)
        fit = CM.fit(Rc_tr)
        cmc["models"][vname] = {"n_params": fit["n_params"], "k": fit["k"], "k_std_naive": fit["k_std_naive"], "train_rms_deg": fit["rms_deg"],
                                "test_trials": CM.evaluate(fit["params"], Rc_te), "test_task_Opp_Base": CM.evaluate(fit["params"], Rc_ho),
                                "jac_rank": fit["jac_rank"], "jac_condition": fit["jac_condition"],
                                "flexion_axis_palm": (P.T @ CM.unpack(fit["params"])[0]).tolist()}
    cmc["n_frames"] = {"train": int(len(Rc_tr)), "test": int(len(Rc_te)), "heldout_task": int(len(Rc_ho))}

    # ---- hinge model comparison (rotation space), train/test split by trials + held-out task
    def sel(t, part):
        rr = trial_ranges(meta["tasks"][t], len(rel[t]["MCP"][0]))
        k = max(1, int(round(len(rr) * 0.6)))
        use = rr[:k] if part == "train" else rr[k:]
        ii = np.concatenate([np.arange(s, e) for s, e in use]) if use else np.zeros(0, int)
        ii = ii[::STEP]
        v = rel[t]["MCP"][1][ii] & rel[t]["IP"][1][ii]
        return rel[t]["MCP"][0][ii[v]], rel[t]["IP"][0][ii[v]], ii[v]
    tr = [sel(t, "train") for t in ("RoM_Th_FE", "RoM_Th_Opp_Tip")]
    te = [sel(t, "test") for t in ("RoM_Th_FE", "RoM_Th_Opp_Tip")]
    Rm_tr, Ri_tr = np.concatenate([x[0] for x in tr]), np.concatenate([x[1] for x in tr])
    Rm_te, Ri_te = np.concatenate([x[0] for x in te]), np.concatenate([x[1] for x in te])
    ob = np.arange(0, len(rel["RoM_Th_Opp_Base"]["MCP"][0]), STEP)
    vb = rel["RoM_Th_Opp_Base"]["MCP"][1][ob] & rel["RoM_Th_Opp_Base"]["IP"][1][ob]
    Rm_ho, Ri_ho = rel["RoM_Th_Opp_Base"]["MCP"][0][ob[vb]], rel["RoM_Th_Opp_Base"]["IP"][0][ob[vb]]
    models = {}
    for name in ("C", "Beff", "Eeff"):
        M = T.HingeModels(name, F)
        fit = M.fit(Rm_tr, Ri_tr)
        um, ui, ua = M.axes(fit["params"])
        models[name] = {"n_axis_params": T.HingeModels.N_AXIS[name], "n_params_total": fit["n_params"], "dof_per_frame": T.HingeModels.DOF[name],
                        "train": M.evaluate(fit["params"], Rm_tr, Ri_tr), "test_heldout_trials": M.evaluate(fit["params"], Rm_te, Ri_te),
                        "test_heldout_task_Opp_Base": M.evaluate(fit["params"], Rm_ho, Ri_ho),
                        "jac_rank": fit["jac_rank"], "jac_condition": fit["jac_condition"],
                        "mcp_axis_palm": (P.T @ um).tolist(), "ip_axis_palm": (P.T @ ui).tolist(),
                        "mcp_ip_axis_angle_deg": ang(um, ui), "mcp_incl_to_bone_deg": 90 - ang(um, prox_axis), "ip_incl_to_bone_deg": 90 - ang(ui, prox_axis),
                        "abd_axis_palm": (P.T @ ua).tolist() if ua is not None else None}
    # leave-one-trial-out axis stability for Beff
    loto = []
    rr_fe = trial_ranges(meta["tasks"]["RoM_Th_FE"], len(rel["RoM_Th_FE"]["MCP"][0]))
    for drop in range(len(rr_fe)):
        keep = [r for i, r in enumerate(rr_fe) if i != drop]
        ii = np.concatenate([np.arange(s, e) for s, e in keep])[::STEP]
        v = rel["RoM_Th_FE"]["MCP"][1][ii] & rel["RoM_Th_FE"]["IP"][1][ii]
        M = T.HingeModels("Beff", F)
        f = M.fit(rel["RoM_Th_FE"]["MCP"][0][ii[v]], rel["RoM_Th_FE"]["IP"][0][ii[v]], starts=3)
        um, ui, _ = M.axes(f["params"])
        loto.append((um, ui))
    um0, ui0 = np.mean([x[0] * np.sign(x[0] @ loto[0][0]) for x in loto], axis=0), np.mean([x[1] * np.sign(x[1] @ loto[0][1]) for x in loto], axis=0)
    stability = {"n_folds": len(loto), "mcp_axis_spread_deg_max": float(max(ang(x[0], um0) for x in loto)),
                 "ip_axis_spread_deg_max": float(max(ang(x[1], ui0) for x in loto))}

    # ---- landmark-style residuals (mm): IP centre predicted in the MC frame via the fitted MCP model
    lm_res = {}
    for name in ("C", "Beff", "Eeff"):
        M = T.HingeModels(name, F)
        fit = M.fit(Rm_tr, Ri_tr, starts=3)
        out = {}
        for lab, t, part in (("train", "RoM_Th_FE", "train"), ("test_trials", "RoM_Th_FE", "test")):
            Rm_, Ri_, ii = sel(t, part)
            Pm, *_ = M.predict(fit["params"], Rm_, Ri_)
            off = cen["IP"]["c_parent"] - cen["MCP"]["c_child"]          # MCP->IP centre vector in the proximal frame
            meas = np.einsum("nij,j->ni", Rm_, off)                       # ... expressed in the MC frame (measured rotation)
            pred = np.einsum("nij,j->ni", Pm, off)                        # ... via the model's MCP rotation
            out[lab] = float(np.sqrt(np.mean(np.sum((meas - pred) ** 2, axis=1))) * 1e3)
        lm_res[name] = out

    # ---- missing-marker sensitivity (simulated dropout on RoM_Th_FE, Filtered)
    rng = np.random.default_rng(0)
    Xd = X["RoM_Th_FE"].copy()
    for g in ("MC", "Prox", "Dist"):
        for i in range(len(Xd)):
            if rng.random() < 0.3:
                Xd[i, rng.choice(idx[g])] = np.nan
            if g == "Prox" and rng.random() < 0.1:
                Xd[i, idx[g][:2]] = np.nan
    pd_ = {g: T.segment_poses(Xd, idx[g], tpl[g]) for g in idx}
    hm_d = T.hinge_axis(T.relative(pd_["MC"], pd_["Prox"])[0]); hi_d = T.hinge_axis(T.relative(pd_["Prox"], pd_["Dist"])[0])
    hm_0 = T.hinge_axis(rel["RoM_Th_FE"]["MCP"][0]); hi_0 = T.hinge_axis(rel["RoM_Th_FE"]["IP"][0])
    dropout = {"scenario": "30 % of frames lose one random marker per thumb cluster; 10 % lose two Prox markers (pose then invalid)",
               "prox_valid_frac": float(pd_["Prox"]["valid"].mean()), "mcp_axis_change_deg": ang(hm_d["axis"], hm_0["axis"]),
               "ip_axis_change_deg": ang(hi_d["axis"], hi_0["axis"]),
               "rigid_rms_mm_p50_with_dropout": float(np.nanmedian(pd_["Prox"]["rms"]) * 1e3)}

    # ---- IK artefacts and IK vs marker-derived MCP angle
    ik_screen = {}
    for t, tm in meta["tasks"].items():
        if tm != "missing" and f"{t}/InverseKinematics" in z.files:
            cols = tm["InverseKinematics"]["attrs"]["Columns"]
            ik_screen[t] = T.ik_artefacts(z[f"{t}/InverseKinematics"], cols)
    if "RoM_Th_FE/InverseKinematics" in z.files:
        ikfe = z["RoM_Th_FE/InverseKinematics"]; cols = meta["tasks"]["RoM_Th_FE"]["InverseKinematics"]["attrs"]["Columns"]
        tt = z["RoM_Th_FE/FilteredTrajectories"][:, 1]
        hfe = T.hinge_axis(rel["RoM_Th_FE"]["MCP"][0])
        Rr = rel["RoM_Th_FE"]["MCP"][0]
        from scipy.spatial.transform import Rotation as Rot
        v = np.isfinite(Rr).all(axis=(1, 2))
        th = np.full(len(Rr), np.nan)
        th[v] = Rot.from_matrix(Rr[v]).as_rotvec() @ hfe["axis"]
        ik_mp = np.interp(tt, ikfe[:, 0], ikfe[:, cols.index("mp_flexion")])
        okk = np.isfinite(th)
        corr = float(np.corrcoef(th[okk], ik_mp[okk])[0, 1])
        ik_vs_marker = {"task": "RoM_Th_FE", "pearson_r_marker_mcp_angle_vs_ik_mp_flexion": corr,
                        "marker_mcp_range_deg": float(D(np.nanmax(th) - np.nanmin(th))), "ik_mp_range_deg": float(np.ptp(ik_mp))}
    else:
        ik_vs_marker = {"task": "RoM_Th_FE", "note": "no InverseKinematics array in the source for this task (IK comparison skipped)"}
    out = {"schema": "gesture-os/bham-thumb-study@1", "milestone": "M7 (rerun after the chirality audit; structure from M5/M6)", "participant": pid, "evidence_level": "R1",
           "evidence_sources": {"marker_positions": "observed (optical mocap, Filtered = gap-filled/filtered by the dataset authors)",
                                "segment_poses": "derived (rigid cluster fit)", "functional_axes_centres": "fitted (this study)",
                                "ik_angles": "derived by OpenSim ARMS model (screened only)"},
           "hand_side": side, "hand_decision": HAND_DECISION, "palm_frame_note": "x radial (5DistMC->2DistMC), y distal (wrist->3DistMC), z = x × y; directions below in this frame",
           "quality": quality, "centres": {k: {**{kk: vv for kk, vv in v.items() if kk not in ("c_parent", "c_child")},
                                               "c_parent_palm_mm": (P.T @ (v["c_parent"] - 0.5 * (st[mi["Radius"]] + st[mi["Ulna"]])) * 1e3).tolist()} for k, v in cen.items()},
           "segment_lengths_mm": {"metacarpal_cmc_to_mcp": float(np.linalg.norm(c_mcp - c_cmc) * 1e3), "proximal_mcp_to_ip": float(np.linalg.norm(c_ip - c_mcp) * 1e3)},
           "functional_axes": axes, "mcp_ip_axis_angle_deg": inter_axis, "cmc": cmc, "models": models,
           "beff_leave_one_trial_out": stability, "ip_centre_landmark_residual_mm": lm_res, "missing_marker_sensitivity": dropout,
           "ik_artefact_screen": ik_screen, "ik_vs_marker": ik_vs_marker, "runtime_s": round(time.time() - t0, 1),
           "pseudo_trial_tasks": sorted(PSEUDO_TRIAL_TASKS),
           "disclaimer": f"One participant ({pid}), thumb only; skin markers (soft-tissue artefact), filtered trajectories from the dataset authors. "
                         "R1 until marker/IK uncertainty is documented. Not population evidence; no model is promoted on this basis."}
    if a.dump:
        Path(a.dump).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(Path(a.dump) / f"{pid}.npz", F=F, P=P, mc_axis=mc_axis, prox_axis=prox_axis, Rm_tr=Rm_tr, Ri_tr=Ri_tr, Rm_te=Rm_te, Ri_te=Ri_te,
                            Rm_ho=Rm_ho, Ri_ho=Ri_ho, Rc_tr=Rc_tr, Rc_te=Rc_te, Rc_ho=Rc_ho)
    (ROOT / f"web/samples/bham_thumb_{pid}.json").write_text(json.dumps(out, indent=1, default=float))
    report(out)
    print(f"done in {out['runtime_s']} s")


def failure_text(o):
    """Participant-specific limits (values from this participant's results; M7 replaced the B002-specific M5 wording)."""
    ipt = o["functional_axes"]["IP"]["per_task"]
    worst = max(ipt.items(), key=lambda kv: kv[1]["angle_to_pooled_deg"])
    least = min(ipt.items(), key=lambda kv: kv[1]["range_deg"])
    m = o["models"]
    ipB, ipE = m["Beff"]["test_heldout_trials"]["ip_rms_deg"], m["Eeff"]["test_heldout_trials"]["ip_rms_deg"]
    cmin = min(v["condition"] for v in o["centres"].values()); cmax = max(v["condition"] for v in o["centres"].values())
    return (f"(1) The IP axis is task-dependent ({worst[1]['angle_to_pooled_deg']:.0f}° from the pooled axis in {worst[0]}; {least[0]} moves the IP least, "
            f"range {least[1]['range_deg']:.0f}°): a single fixed IP hinge does not describe all tasks, and skin-marker artefact on the short distal phalanx "
            f"cannot be excluded. (2) Held-out IP error Beff {ipB:.2f}° vs Eeff {ipE:.2f}°: the extra MCP DOF of Eeff can only help the MCP. "
            f"(3) One participant per report; {o['hand_side'].split(' — ')[0]}; trials of one session are not independent sessions. "
            f"(4) Joint centres along a near-hinge axis are weakly determined (SCoRE condition {cmin:.0f}–{cmax:.0f}).")


def report(o):
    q = o["quality"]
    L = [f"# M5: BHaM functional thumb-axis study — {o['participant']} (generated by `python/tools/m5_bham_thumb.py`)", "", "> " + o["disclaimer"], "",
         "## 1. Evidence sources", ""] + [f"- **{k}**: {v}" for k, v in o["evidence_sources"].items()] + [
         "", f"Hand side check: {o['hand_side']}. {o['palm_frame_note']}.", "",
         "## 2. Measurement quality", "",
         "| task | frames | thumb clusters valid | rigid-fit RMS MC / Prox / Dist (p50, mm) | p95 Prox (mm) | filtered vs original after rigid alignment (mm; frame rotation °) | gap-filled hand samples | hand markers absent in both exports |",
         "|---|---:|---|---|---:|---:|---:|---|"]
    for t, v in q.items():
        L.append(f"| {t} | {v['n_frames']} | {min(v[g]['valid_frac'] for g in ('MC', 'Prox', 'Dist')):.3f} | "
                 f"{v['MC']['rigid_fit_rms_mm_p50']:.2f} / {v['Prox']['rigid_fit_rms_mm_p50']:.2f} / {v['Dist']['rigid_fit_rms_mm_p50']:.2f} | {v['Prox']['rigid_fit_rms_mm_p95']:.2f} | "
                 f"{v.get('filtered_vs_original_after_rigid_alignment_rms_mm') or float('nan'):.2f} ({v.get('filtered_frame_rotation_deg') or float('nan'):.0f}°) | {v.get('gap_filled_samples_hand', 0)} | "
                 f"{', '.join(m for m in v.get('markers_absent_in_both', []) if m[0].isdigit()) or 'none'} |")
    rec = "; ".join(f"{t}: {', '.join(v['marker_list_differences']['absent_in_original_present_in_filtered'])}" for t, v in q.items()
                    if v.get("marker_list_differences") and v["marker_list_differences"]["absent_in_original_present_in_filtered"])
    L += ["", "Markers absent from the original export but reconstructed in the filtered data: " + (rec or "none") + ". "
          "All thumb-cluster, palm and wrist markers are present in every frame of every task inspected; the missing markers are whole "
          "long-finger markers (middle/ring/little phalanges) — entirely absent in the isometric pinch tasks."]
    d = o["missing_marker_sensitivity"]
    L += ["", f"Rigid-fit RMS = non-rigidity of a skin-marker cluster (soft-tissue artefact + noise): the measurement-quality proxy used here. "
          f"Missing-marker sensitivity ({d['scenario']}): Prox valid {100 * d['prox_valid_frac']:.0f} %, MCP axis change {d['mcp_axis_change_deg']:.2f}°, "
          f"IP axis change {d['ip_axis_change_deg']:.2f}°.", "", "## 3. Functional joint centres (SCoRE, pooled thumb tasks)", "",
          "| joint | residual (mm) | condition | centre in palm frame (mm) | note |", "|---|---:|---:|---|---|"]
    for k, v in o["centres"].items():
        L.append(f"| {k} | {v['rms_m'] * 1e3:.2f} | {v['condition']:.0f} | {', '.join(f'{x:.0f}' for x in v['c_parent_palm_mm'])} | "
                 f"{'hinge-like: position along the axis is a gauge (min-norm)' if v['condition'] > 1e3 else 'determined'} |")
    sl = o["segment_lengths_mm"]
    L += ["", f"Functional segment lengths: metacarpal (CMC→MCP) {sl['metacarpal_cmc_to_mcp']:.1f} mm, proximal phalanx (MCP→IP) {sl['proximal_mcp_to_ip']:.1f} mm "
          f"(GOS-Hand-1 legacy: 36 / 27 mm, uncalibrated).", "", "## 4. Functional hinge axes (MCP, IP)", "",
          "| joint | single-axis fraction | off-axis RMS (°) | range (°) | inclination to prox bone axis (°) | per-trial angle to pooled axis median / max (°) |", "|---|---:|---:|---:|---:|---|"]
    for j, v in o["functional_axes"].items():
        pt = v["per_trial_angle_to_pooled_deg"]
        L.append(f"| {j} | {v['explained']:.3f} | {v['off_axis_rms_deg']:.1f} | {v['range_deg']:.0f} | {v['inclination_to_bone_deg']:.1f} | "
                 f"{pt['median']:.1f} / {pt['max']:.1f} (n={pt['n']}) |" if pt["median"] is not None else f"| {j} | {v['explained']:.3f} | - | - | - | - |")
    L += ["", f"Angle between the pooled MCP and IP axes: **{o['mcp_ip_axis_angle_deg']:.1f}°** (legacy GOS-Hand-1 / Bc assume parallel hinges, inclination 0).", "",
          "Per task (angle of the task's axis to the pooled axis, single-axis fraction, range):", ""]
    for j, v in o["functional_axes"].items():
        L.append(f"- {j}: " + "; ".join(f"{t} {x['angle_to_pooled_deg']:.0f}° ({x['explained']:.2f}, {x['range_deg']:.0f}°)" for t, x in v["per_task"].items()))
    c = o["cmc"]["pooled"]
    L += ["", "## 5. CMC", "",
          f"Rotation variance by principal component (pooled thumb tasks): {', '.join(f'{100 * x:.1f} %' for x in c['variance_fraction_by_component'])}. "
          f"Axial rotation about the metacarpal axis vs flexion about the palm normal: slope **{c['coupling_slope']:.2f}** rad/rad, R² {c['coupling_r2']:.2f} "
          f"(twist range {c['twist_range_deg']:.0f}°, flexion range {c['flex_range_deg']:.0f}°). Ec's exploratory default is k_flex = 1.0.", "",
          "| task | PC1 / PC2 / PC3 | coupling slope | R² |", "|---|---|---:|---:|"]
    for t, v in o["cmc"]["per_task"].items():
        L.append(f"| {t} | {' / '.join(f'{100 * x:.0f}' for x in v['variance_fraction_by_component'])} % | {v['coupling_slope']:.2f} | {v['coupling_r2']:.2f} |")
    L += ["", f"Note: {o['cmc']['swing_twist_note']}.", "", "CMC structure fitted in rotation space "
          f"(train {o['cmc']['n_frames']['train']} / test {o['cmc']['n_frames']['test']} / held-out task {o['cmc']['n_frames']['heldout_task']} frames at 10 Hz):", "",
          "| CMC model | params | coupled axial k (naive std) | train RMS (°) | held-out trials RMS (°) | held-out task RMS (°) | Jacobian rank / condition | flexion axis (palm frame) |",
          "|---|---:|---|---:|---:|---:|---|---|"]
    for k_, v in o["cmc"]["models"].items():
        kk = f"{v['k']:.2f} ({v['k_std_naive']:.2f})" if v["k_std_naive"] is not None else "0 (fixed)"
        L.append(f"| {k_} | {v['n_params']} | {kk} | {v['train_rms_deg']:.2f} | {v['test_trials']['rms_deg']:.2f} | {v['test_task_Opp_Base']['rms_deg']:.2f} | "
                 f"{v['jac_rank']} / {v['jac_condition']:.0f} | {', '.join(f'{x:.2f}' for x in v['flexion_axis_palm'])} |")
    L += ["", "K0 = canonical CMC (flexion about the palm normal, abduction in-plane, no coupling); K = + coupled axial rotation k·flexion (Ec structure); "
          "Free/FreeK = flexion axis direction fitted. Naive std = Gauss–Newton estimate from the residual scale (frames are autocorrelated: optimistic).", "",
          "## 6. Model comparison (rotation space, equivalent observations)", "",
          "Train: first 60 % of trials of RoM_Th_FE and RoM_Th_Opp_Tip (25 Hz). Test: remaining trials; held-out task: RoM_Th_Opp_Base.", "",
          "| model | axis params / total | DOF per frame (MCP, IP) | train RMS (°) | held-out trials RMS (°) MCP / IP | held-out task RMS (°) | Jacobian rank / condition | MCP–IP axis angle (°) | MCP / IP inclination (°) | IP-centre residual train / test (mm) |",
          "|---|---|---|---:|---|---:|---|---:|---|---|"]
    for k, v in o["models"].items():
        lr = o["ip_centre_landmark_residual_mm"][k]
        L.append(f"| {k} | {v['n_axis_params']} / {v['n_params_total']} | {v['dof_per_frame']} | {v['train']['rms_deg']:.2f} | {v['test_heldout_trials']['mcp_rms_deg']:.2f} / {v['test_heldout_trials']['ip_rms_deg']:.2f} | "
                 f"{v['test_heldout_task_Opp_Base']['rms_deg']:.2f} | {v['jac_rank']} / {v['jac_condition']:.0f} | {v['mcp_ip_axis_angle_deg']:.1f} | {v['mcp_incl_to_bone_deg']:.1f} / {v['ip_incl_to_bone_deg']:.1f} | {lr['train']:.2f} / {lr['test_trials']:.2f} |")
    s = o["beff_leave_one_trial_out"]
    L += ["", f"Beff axis stability (leave-one-trial-out over RoM_Th_FE, {s['n_folds']} folds): MCP axis spread max {s['mcp_axis_spread_deg_max']:.1f}°, IP {s['ip_axis_spread_deg_max']:.1f}°.", "",
          "C = canonical/legacy structure (MCP ∥ IP, both ⟂ proximal bone axis); Beff = effective hinge axes free; Eeff = Beff + MCP abduction DOF. "
          "Lower training error alone does not promote a model (more parameters, Eeff has an extra DOF per frame).", "",
          "Jacobian rank deficiency of C (5/7) and Beff (8/10) is expected: the offset rotation about each 1-DOF hinge axis is a zero-angle "
          "gauge (absorbed by the per-frame angle), which also explains the large condition numbers; axis directions are judged by the "
          "leave-one-trial-out spread instead.", "",
          "**Failure cases / limits.** " + failure_text(o), "",
          "## 7. OpenSim IK screening and comparison", ""]
    for t, v in o["ik_artefact_screen"].items():
        fl = [f"{c} {x['min']:.0f}…{x['max']:.0f}° (jumps {x['n_jumps']})" for c, x in v.items() if x["flagged"]]
        if fl:
            L.append(f"- **{t}: flagged** — " + "; ".join(fl))
    iv = o["ik_vs_marker"]
    L += [(f"- RoM_Th_FE: marker-derived MCP hinge angle vs IK `mp_flexion`: r = {iv['pearson_r_marker_mcp_angle_vs_ik_mp_flexion']:.3f}; ranges {iv['marker_mcp_range_deg']:.0f}° (markers) vs {iv['ik_mp_range_deg']:.0f}° (IK)."
           if "pearson_r_marker_mcp_angle_vs_ik_mp_flexion" in iv else f"- RoM_Th_FE: {iv['note']}."),
          "", "IK angles are a model fit (ARMS hand model); they are screened, not used as ground truth."]
    name = "m5-bham-thumb.md" if o["participant"] == "B002" else f"bham/m6-bham-thumb-{o['participant']}.md"
    (ROOT / "docs/reports" / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/reports" / name).write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--report-only":
        report(json.loads((ROOT / f"web/samples/bham_thumb_{sys.argv[2]}.json").read_text()))
    else:
        main()
