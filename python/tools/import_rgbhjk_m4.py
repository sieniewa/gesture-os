"""HISTORICAL (M4, PRE_SEMANTIC_AUDIT): frozen M4 import/evaluation, kept only to reproduce the M4 outputs
(now stored as web/samples/rgbhjk_summary_M4_PRE_SEMANTIC_AUDIT.json etc.). Superseded by tools/import_rgbhjk.py (M5).

RGB-HJK import, canonical-model fit and held-out evaluation (M4). Evidence level R1 (MediaPipe estimates).

  python tools/import_rgbhjk.py --root "<extracted dir>/RGB-HJK dataset" [--subjects 01,02] [--hz 5]
  (requires openpyxl to read the workbooks; the dataset itself is NOT committed — see docs/dataset-registry.md)

Writes: web/samples/rgbhjk_summary.json, web/samples/rgbhjk_handlab.json (one subject, one repetition per block, for the
Hand Lab), docs/examples/reference_session_rgbhjk_S01_R1.json (schema example, 2 Hz, CC BY 4.0 attribution),
docs/reports/m4-rgbhjk.md.

Steps: structure + checksums; block-semantics evidence (I1); per-angle noise estimate (robust first differences within
holds); per-frame canonical fits (AngleFitter) on Processed frames downsampled to --hz; residuals, identifiability,
reachability (|residual| > 3 sigma); held-out evaluation:
  H1 leave-one-SUBJECT-out : grasp-block templates from 9 subjects predict the 10th subject's observed angles
  H2 held-out REPETITIONS  : templates from repetitions 1-3 predict repetitions 4-5 of the same subject
  each in two spaces: (a) observed-angle space (mean angle), (b) model space (mean fitted q -> h(q)).
These numbers describe posture repeatability and model representability; they are NOT sensing or tracking accuracy.
"""
from __future__ import annotations
import argparse, glob, hashlib, json, math, os, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.datasets import rgbhjk_v1 as R  # noqa: E402  (HISTORICAL M4 adapter, PRE_SEMANTIC_AUDIT)
from gesture_os.reference_schema import validate  # noqa: E402

D = math.degrees


def read_subject(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb["Data"].iter_rows(values_only=True))
    meta_rows = list(wb["Metadata"].iter_rows(values_only=True))
    meta = dict(zip(meta_rows[0], meta_rows[1])) if len(meta_rows) > 1 else {}
    return list(rows[0]), rows[1:], {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in meta.items()}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def noise_sigma(frames):
    """Robust per-angle noise: 1.4826 * MAD of first differences / sqrt(2), within consecutive frames of one hold."""
    out = {}
    for c in R.COLUMNS:
        d = []
        for a, b in zip(frames, frames[1:]):
            if (a["block"], a["repetition"]) == (b["block"], b["repetition"]) and c in a["angles_rad"] and c in b["angles_rad"] \
                    and b["t_ns"] - a["t_ns"] < 0.06e9:
                d.append(b["angles_rad"][c] - a["angles_rad"][c])
        d = np.array(d)
        out[c] = float(1.4826 * np.median(np.abs(d - np.median(d))) / math.sqrt(2)) if len(d) else float("nan")
    return out


def downsample(frames, hz):
    out, last = [], {}
    for f in frames:
        k = (f["block"], f["repetition"])
        if f["angles_rad"] and (k not in last or f["t_ns"] - last[k] >= 1e9 / hz):
            out.append(f); last[k] = f["t_ns"]
    return out


def fit_trial(args):
    subj, key, frames, sigma = args
    af = R.AngleFitter(HandModel(), sigma_obs_rad=sigma)
    res, x0 = [], None
    for f in frames:
        r = af.fit(f["angles_rad"], x0)
        x0 = [r["q"][j] for j in R.FIT_JOINTS]
        res.append({"t_ns": f["t_ns"], "obs": f["angles_rad"], "q": r["q"], "resid": r["residual_rad"],
                    "ident": r["identifiable"], "at_bound": r["at_bound"]})
    return subj, key, res


def block_semantics(frames_by_subj):
    w, a = [], []
    for fr in frames_by_subj.values():
        M = {}
        for f in fr:
            if f["angles_rad"]:
                M.setdefault(f["grasp_id"], []).append([f["angles_rad"][c] for c in R.COLUMNS if c in f["angles_rad"]])
        X = {g: np.degrees(np.mean(v, axis=0)) for g, v in M.items() if len(v)}
        ids = sorted(X)
        for i in ids:
            for j in ids:
                if i < j:
                    d = float(np.linalg.norm(X[i] - X[j]))
                    if (i - 1) // 5 == (j - 1) // 5: w.append(d)
                    if (i - 1) % 5 == (j - 1) % 5: a.append(d)
    return {"mean_distance_within_trial_block_deg": float(np.mean(w)), "mean_distance_same_position_across_blocks_deg": float(np.mean(a)),
            "conclusion": "Trial_ID groups similar postures (grasp block); Grasp_ID position within a block does not"}


def heldout(fits, model):
    """Template prediction of observed angles. fits[subj][(block, rep)] = list of per-frame results."""
    af = R.AngleFitter(model)

    def templates(items):
        obs, qs = {}, {}
        for (s, (b, rp)), rr in items:
            for r in rr:
                obs.setdefault(b, []).append([r["obs"].get(c, np.nan) for c in R.COLUMNS])
                qs.setdefault(b, []).append([r["q"][j] for j in R.FIT_JOINTS])
        T_obs = {b: np.nanmean(v, axis=0) for b, v in obs.items()}
        T_mod = {b: af.h(np.mean(v, axis=0)) for b, v in qs.items()}
        return T_obs, T_mod

    def score(T, items):
        err = []
        for (s, (b, rp)), rr in items:
            for r in rr:
                y = np.array([r["obs"].get(c, np.nan) for c in R.COLUMNS])
                err.append(T[b] - y)
        e = np.degrees(np.array(err))
        return {"rmse_deg_per_angle": dict(zip(R.COLUMNS, np.sqrt(np.nanmean(e ** 2, axis=0)).round(3).tolist())),
                "rmse_deg_all": float(np.sqrt(np.nanmean(e ** 2))), "n_frames": len(err)}

    allitems = [((s, k), rr) for s, d in fits.items() for k, rr in d.items()]
    loso = {"angle_space": [], "model_space": []}
    for s in sorted(fits):
        tr = [it for it in allitems if it[0][0] != s]; te = [it for it in allitems if it[0][0] == s]
        To, Tm = templates(tr)
        loso["angle_space"].append({"held_out_subject": s, **score(To, te)})
        loso["model_space"].append({"held_out_subject": s, **score(Tm, te)})
    rep = {"angle_space": [], "model_space": []}
    for s in sorted(fits):
        tr = [it for it in allitems if it[0][0] == s and it[0][1][1] <= 3]
        te = [it for it in allitems if it[0][0] == s and it[0][1][1] >= 4]
        if tr and te:
            To, Tm = templates(tr)
            rep["angle_space"].append({"subject": s, **score(To, te)})
            rep["model_space"].append({"subject": s, **score(Tm, te)})
    summ = lambda L: {"mean_rmse_deg": float(np.mean([x["rmse_deg_all"] for x in L])), "min": float(np.min([x["rmse_deg_all"] for x in L])),
                      "max": float(np.max([x["rmse_deg_all"] for x in L]))}
    return {"leave_one_subject_out": loso, "heldout_repetitions_4_5": rep,
            "summary": {"loso_angle": summ(loso["angle_space"]), "loso_model": summ(loso["model_space"]),
                        "reps_angle": summ(rep["angle_space"]), "reps_model": summ(rep["model_space"])}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--subjects", default="")
    ap.add_argument("--hz", type=float, default=5.0)
    a = ap.parse_args()
    t0 = time.time()
    files = sorted(glob.glob(os.path.join(a.root, "Processed", "Subject*.xlsx")))
    if a.subjects:
        want = {f"Subject{s}.xlsx" for s in a.subjects.split(",")}
        files = [f for f in files if os.path.basename(f) in want]
    raw_files = sorted(glob.glob(os.path.join(a.root, "Raw", "Subject*.xlsx")))
    manifest = {os.path.relpath(p, a.root): sha256(p) for p in files + raw_files + [os.path.join(a.root, "cleaning_summary.json")] if os.path.exists(p)}
    frames, metas, raw_counts = {}, {}, {}
    for p in files:
        sid = os.path.basename(p)[7:9]
        h, rows, meta = read_subject(p)
        frames[sid] = R.rows_from_table(h, rows)
        metas[sid] = meta
        rp = os.path.join(a.root, "Raw", os.path.basename(p))
        if os.path.exists(rp):
            hr, rr, _ = read_subject(rp)
            fr = R.rows_from_table(hr, rr)
            raw_counts[sid] = {"raw_rows": len(fr), "raw_rows_all_nan": sum(1 for f in fr if not f["angles_rad"]),
                               "raw_rows_partial": sum(1 for f in fr if f["angles_rad"] and len(f["angles_rad"]) < 11)}
    print(f"read {len(frames)} subjects in {time.time() - t0:.0f}s", flush=True)
    sigma = {s: noise_sigma(fr) for s, fr in frames.items()}
    sig_all = float(np.nanmedian([v for d in sigma.values() for v in d.values()]))
    sig_fit = max(sig_all, math.radians(1.0))
    jobs = []
    for s, fr in frames.items():
        ds = downsample(fr, a.hz)
        by = {}
        for f in ds:
            by.setdefault((f["block"], f["repetition"]), []).append(f)
        jobs += [(s, k, v, sig_fit) for k, v in sorted(by.items())]
    fits = {}
    with Pool(4) as p:
        for s, k, res in p.imap_unordered(fit_trial, jobs, chunksize=1):
            fits.setdefault(s, {})[k] = res
    print(f"fitted {sum(len(v) for d in fits.values() for v in d.values())} frames in {time.time() - t0:.0f}s", flush=True)
    allr = [r for d in fits.values() for v in d.values() for r in v]
    resid = np.degrees(np.array([[r["resid"].get(c, np.nan) for c in R.COLUMNS] for r in allr]))
    thr = 3 * D(sig_fit)
    reach = {c: {"rmse_deg": float(np.sqrt(np.nanmean(resid[:, i] ** 2))), "p95_abs_deg": float(np.nanpercentile(np.abs(resid[:, i]), 95)),
                 "fraction_beyond_3sigma": float(np.nanmean(np.abs(resid[:, i]) > thr))} for i, c in enumerate(R.COLUMNS)}
    ident = {j: float(np.mean([r["ident"][j] for r in allr])) for j in R.FIT_JOINTS}
    bound = {j: float(np.mean([j in r["at_bound"] for r in allr])) for j in R.FIT_JOINTS}
    ho = heldout(fits, HandModel())
    implaus = {c: float(np.mean([f["angles_rad"][c] < math.radians(30) for fr in frames.values() for f in fr if c in f["angles_rad"]]))
               for c in R.COLUMNS}
    obs_range = {c: {"min_deg": float(np.nanmin(v)), "max_deg": float(np.nanmax(v))} for c, v in
                 ((c, np.degrees([f["angles_rad"][c] for fr in frames.values() for f in fr if c in f["angles_rad"]])) for c in R.COLUMNS)}
    summary = {"schema": "gesture-os/rgbhjk-evaluation@1", "milestone": "M4", "adapter": R.ADAPTER_VERSION, "source": R.SOURCE,
               "evidence_level": "R1", "reference_method": "MediaPipe Hands landmarks from monocular RGB -> interior angles (dataset authors)",
               "interpretation": R.INTERPRETATION, "comparable_mapping": R.COMPARABLE, "unobserved_joints": R.UNOBSERVED,
               "declared_assumptions": R.ASSUMPTIONS, "file_sha256": manifest, "subjects": sorted(frames),
               "subject_metadata_kept": {s: {k: metas[s].get(k) for k in ("Total_Trials", "Total_Grips", "Effective_FPS_avg", "Active_Hold_Frames")} for s in metas},
               "raw_file_counts": raw_counts, "block_semantics_evidence": block_semantics(frames),
               "noise_sigma_deg": {s: {c: round(D(v), 3) for c, v in d.items()} for s, d in sigma.items()},
               "noise_sigma_used_deg": D(sig_fit), "fit_hz": a.hz, "n_fitted_frames": len(allr),
               "observed_range_deg": obs_range, "fraction_interior_angle_below_30deg": implaus,
               "implausibility_note": "interior angles < 30 deg (joint folded beyond 150 deg) are not physiologically plausible for these joints; they indicate estimator artefacts (they are kept, not removed)",
               "residuals": reach, "identifiable_fraction": ident, "at_visualization_bound_fraction": bound,
               "heldout": ho, "runtime_s": round(time.time() - t0, 1),
               "disclaimer": "R1: estimator-derived angles from monocular video. Residuals and held-out errors describe model "
                             "representability and posture repeatability, NOT anatomical accuracy and NOT wearable sensing accuracy."}
    (ROOT / "web/samples/rgbhjk_summary_M4_PRE_SEMANTIC_AUDIT.json").write_text(json.dumps(summary, indent=1))
    # Hand Lab sample: first subject, repetition 1 of each block
    s0 = sorted(fits)[0]
    af = R.AngleFitter(HandModel())
    hl = {"schema": "gesture-os/handlab-reference@1", "source": R.SOURCE, "evidence_level": "R1", "subject": f"RGBHJK-S{s0}",
          "adapter": R.ADAPTER_VERSION, "interpretation": R.INTERPRETATION, "columns": R.COLUMNS, "fit_joints": R.FIT_JOINTS,
          "unobserved_joints": [j for j in R.UNOBSERVED if j not in R.ASSUMPTIONS], "assumed": R.ASSUMPTIONS, "hz": a.hz, "trials": []}
    for (b, rp), rr in sorted(fits[s0].items()):
        if rp != 1:
            continue
        hl["trials"].append({"block": b, "label": R.GRASPS[b][0], "label_status": R.INTERPRETATION["I2_block_to_grasp"]["status"],
                             "frames": [{"t_s": round((r["t_ns"] - rr[0]["t_ns"]) / 1e9, 3), "observed_deg": {c: round(D(v), 2) for c, v in r["obs"].items()},
                                         "q": {j: round(v, 5) for j, v in r["q"].items()},
                                         "residual_deg": {c: round(D(v), 2) for c, v in r["resid"].items()},
                                         "non_identifiable": [j for j, ok in r["ident"].items() if not ok], "at_bound": r["at_bound"]} for r in rr]})
    (ROOT / "web/samples/rgbhjk_handlab_M4_PRE_SEMANTIC_AUDIT.json").write_text(json.dumps(hl, separators=(",", ":")))
    sess = R.to_reference_session(s0, frames[s0], "processed", max_hz=2.0)
    probs = validate(sess)
    assert not probs, probs
    (ROOT / "docs/examples/reference_session_rgbhjk_S01_R1_M4_PRE_SEMANTIC_AUDIT.json").write_text(json.dumps(sess, indent=0))
    write_report(summary)
    print(f"done in {time.time() - t0:.0f}s")


def write_report(o):
    L = ["# M4: RGB-HJK real-data integration (generated by `python/tools/import_rgbhjk.py`)", "",
         "> " + o["disclaimer"], "",
         f"Source: {o['source']['name']} — publication doi:{o['source']['doi_publication']}, data doi:{o['source']['doi_dataset']} "
         f"(Kaggle `{o['source']['kaggle_ref']}`), licence {o['source']['licence']}. Adapter `{o['adapter']}`. Evidence level **R1**; "
         f"reference method: {o['reference_method']}.", "",
         f"Subjects {', '.join(o['subjects'])}; fitted frames {o['n_fitted_frames']} (Processed, downsampled to {o['fit_hz']} Hz); runtime {o['runtime_s']} s.", "",
         "## Interpretation applied (and its status)", ""]
    for k, v in o["interpretation"].items():
        L.append(f"- **{k}** — {v['statement']} — `{v['status']}`")
    b = o["block_semantics_evidence"]
    L += ["", f"Block-semantics evidence: mean posture distance within a Trial_ID block {b['mean_distance_within_trial_block_deg']:.1f}° vs "
          f"same position across blocks {b['mean_distance_same_position_across_blocks_deg']:.1f}°.", "",
          "## Mapping to GOS-Hand-1", "", "| observed angle | constrains | note |", "|---|---|---|"]
    for k, v in o["comparable_mapping"].items():
        L.append(f"| {k} | {', '.join(v['joints'])} | {v['note']} |")
    L += ["", f"Unobserved (returned as null, never filled in): {', '.join(j for j in o['unobserved_joints'] if j not in o['declared_assumptions'])}. "
          f"Declared assumption for display/fit only: MCP abduction = 0 ({', '.join(o['declared_assumptions'])}).", "",
          f"## Residuals of the per-frame canonical fit (σ_obs used {o['noise_sigma_used_deg']:.2f}°, robust within-hold estimate)", "",
          "| angle | observed range ° | frames < 30° (implausible) | residual RMSE ° | p95 |res| ° | frames beyond 3σ |", "|---|---|---:|---:|---:|---:|"]
    for c, v in o["residuals"].items():
        r = o["observed_range_deg"][c]
        L.append(f"| {c} | {r['min_deg']:.1f} – {r['max_deg']:.1f} | {100 * o['fraction_interior_angle_below_30deg'][c]:.2f} % | {v['rmse_deg']:.2f} | {v['p95_abs_deg']:.2f} | {100 * v['fraction_beyond_3sigma']:.1f} % |")
    L += ["", o["implausibility_note"] + "."]
    L += ["", "| joint | identifiable (data-only, tol 5°) | at a visualization bound |", "|---|---:|---:|"]
    for j in o["identifiable_fraction"]:
        L.append(f"| {j} | {100 * o['identifiable_fraction'][j]:.0f} % of frames | {100 * o['at_visualization_bound_fraction'][j]:.0f} % |")
    h = o["heldout"]["summary"]
    L += ["", "## Held-out evaluation (template prediction of observed angles; R1, not accuracy)", "",
          "| protocol | angle-space template RMSE ° (mean, min–max over folds) | model-space template RMSE ° |", "|---|---|---|",
          f"| leave-one-subject-out (10 folds) | {h['loso_angle']['mean_rmse_deg']:.2f} ({h['loso_angle']['min']:.2f}–{h['loso_angle']['max']:.2f}) | "
          f"{h['loso_model']['mean_rmse_deg']:.2f} ({h['loso_model']['min']:.2f}–{h['loso_model']['max']:.2f}) |",
          f"| held-out repetitions 4–5 (per subject) | {h['reps_angle']['mean_rmse_deg']:.2f} ({h['reps_angle']['min']:.2f}–{h['reps_angle']['max']:.2f}) | "
          f"{h['reps_model']['mean_rmse_deg']:.2f} ({h['reps_model']['min']:.2f}–{h['reps_model']['max']:.2f}) |", "",
          "Angle-space template = mean observed angle per grasp block over the training folds; model-space template = mean fitted "
          "joint vector mapped through the canonical model's observation function. Differences between the two quantify what is "
          "lost by representing the postures with GOS-Hand-1 (with abduction held at 0)."]
    (ROOT / "docs/reports/m4-rgbhjk_PRE_SEMANTIC_AUDIT.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
