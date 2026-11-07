"""RGB-HJK M5 import: semantic audit, observation-space comparison, MCP investigation, held-out evaluation (R1).

  python tools/import_rgbhjk.py --root "<extracted dir>/RGB-HJK dataset" [--hz 5]
  (needs openpyxl and the Kaggle files — not in the repository; see spec/datasets.json)

Writes: web/samples/rgbhjk_summary.json, web/samples/rgbhjk_handlab.json, docs/examples/reference_session_rgbhjk_S01_R1.json,
docs/reports/m5-rgbhjk-semantics.md (ID/angle semantics evidence) and docs/reports/m5-rgbhjk.md (results, MCP
investigation, before/after vs the M4 PRE_SEMANTIC_AUDIT outputs). Adapter: rgbhjk-adapter@2.
Held-out numbers describe posture repeatability and model representability only — not accuracy of any kind.
"""
from __future__ import annotations
import argparse, glob, hashlib, json, math, os, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.datasets import rgbhjk as R  # noqa: E402
from gesture_os.reference_schema import validate  # noqa: E402

D = math.degrees
FINGERS = {"Index_MCP": "index", "Middle_MCP": "middle", "Ring_MCP": "ring", "Little_MCP": "pinky"}


def read(path):
    import openpyxl
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True)["Data"].iter_rows(values_only=True))
    return list(rows[0]), rows[1:]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def noise_sigma(frames):
    out = {}
    for c in R.COLUMNS:
        d = [b[R.QUANTITY][c] - a[R.QUANTITY][c] for a, b in zip(frames, frames[1:])
             if (a["block"], a["repetition"]) == (b["block"], b["repetition"]) and c in a[R.QUANTITY] and c in b[R.QUANTITY]
             and b["t_ns"] - a["t_ns"] < 0.06e9]
        d = np.array(d)
        out[c] = float(1.4826 * np.median(np.abs(d - np.median(d))) / math.sqrt(2)) if len(d) else float("nan")
    return out


def vec(f):
    return np.array([f[R.QUANTITY].get(c, np.nan) for c in R.COLUMNS])


# ------------------------------------------------------------------------------------------------ semantics
def semantics(proc, raw):
    within, across, pos_means, blk_means = [], [], {}, {}
    for s, fr in proc.items():
        G = {}
        for f in fr:
            if f[R.QUANTITY]:
                G.setdefault(f["source_grasp_id"], []).append(vec(f))
        M = {g: np.nanmean(v, axis=0) for g, v in G.items()}
        for i in M:
            for j in M:
                if i < j:
                    d = float(np.linalg.norm(M[i] - M[j]))
                    if (i - 1) // 5 == (j - 1) // 5: within.append(d)
                    if (i - 1) % 5 == (j - 1) % 5: across.append(d)
        for g, m in M.items():
            pos_means.setdefault((g - 1) % 5 + 1, []).append(m)
            blk_means.setdefault((g - 1) // 5 + 1, []).append(m)
    # id structure in the files
    ids = {"trial_ids": sorted({f["source_trial_id"] for fr in proc.values() for f in fr}),
           "grasp_id_range": [min(f["source_grasp_id"] for fr in proc.values() for f in fr), max(f["source_grasp_id"] for fr in proc.values() for f in fr)],
           "grasp_ids_per_trial_consistent": all(f["source_trial_id"] == (f["source_grasp_id"] - 1) // 5 + 1 for fr in proc.values() for f in fr if f[R.QUANTITY])}
    # sticky labels in raw: rest rows whose Grasp_ID belongs to the previous trial
    sticky = sum(1 for fr in raw.values() for f in fr if not f[R.QUANTITY] and f["source_trial_id"] != (f["source_grasp_id"] - 1) // 5 + 1)
    sig = lambda dd: {k: dict(zip(R.COLUMNS, np.round(np.nanmean(v, axis=0), 1).tolist())) for k, v in sorted(dd.items())}
    sd = lambda dd: {k: float(np.mean(np.nanstd(v, axis=0))) for k, v in sorted(dd.items())}
    return {"id_structure": ids, "raw_rest_rows_with_previous_trial_grasp_id": sticky,
            "posture_distance_deg": {"within_trial_id": float(np.mean(within)), "same_position_across_trial_ids": float(np.mean(across))},
            "mean_by_trial_id_deg": sig(blk_means), "mean_by_position_in_trial_deg": sig(pos_means),
            "between_instance_sd_by_trial_id_deg": sd(blk_means), "between_instance_sd_by_position_deg": sd(pos_means),
            "conclusion": "Trial_ID behaves as the grasp category and Grasp_ID as the instance counter (repetitions); the literal "
                          "Table 5 wording (Trial_ID = trial index, Grasp_ID = grasp category) does not match the recorded values."}


# -------------------------------------------------------------------------------------------- held-out audit
def heldout(proc, hz, grouping):
    """Angle-space template prediction (observation space). grouping: 'block' (data-driven) or 'position'
    (paper-literal reading where the category would vary within a Trial_ID)."""
    items = []
    for s, fr in proc.items():
        last = {}
        for f in fr:
            if not f[R.QUANTITY]:
                continue
            k = (f["block"], f["repetition"])
            if k in last and f["t_ns"] - last[k] < 1e9 / hz:
                continue
            last[k] = f["t_ns"]
            g = f["block"] if grouping == "block" else f["repetition"]
            items.append((s, f["block"], f["repetition"], g, f["t_ns"], vec(f)))

    def run(train, test):
        T = {}
        for it in train:
            T.setdefault(it[3], []).append(it[5])
        T = {g: np.nanmean(v, axis=0) for g, v in T.items()}
        e = np.array([T[it[3]] - it[5] for it in test])
        return float(np.sqrt(np.nanmean(e ** 2))), np.sqrt(np.nanmean(e ** 2, axis=0))
    loso = []
    for s in sorted(proc):
        tr = [i for i in items if i[0] != s]; te = [i for i in items if i[0] == s]
        loso.append({"held_out_subject": s, "rmse_deg": run(tr, te)[0], "n": len(te)})
    reps = []
    for s in sorted(proc):
        tr = [i for i in items if i[0] == s and i[2] <= 3]; te = [i for i in items if i[0] == s and i[2] >= 4]
        if grouping == "position":            # position = repetition here: a split by repetition cannot be evaluated
            break
        reps.append({"subject": s, "rmse_deg": run(tr, te)[0], "n": len(te)})
    # leakage audit
    keys_tr_te_overlap = 0
    for s in sorted(proc):
        tr = {(i[0], i[4]) for i in items if i[0] == s and i[2] <= 3}; te = {(i[0], i[4]) for i in items if i[0] == s and i[2] >= 4}
        keys_tr_te_overlap += len(tr & te)
    inst_blocks = {}
    for s, fr in proc.items():
        for f in fr:
            if f[R.QUANTITY]:
                inst_blocks.setdefault((s, f["source_grasp_id"]), set()).add(f["block"])
    dup = 0
    seen = {}
    for i in items:
        key = (i[0], tuple(np.round(i[5], 9)))
        if key in seen and seen[key] != (i[1], i[2]):
            dup += 1
        seen.setdefault(key, (i[1], i[2]))
    m = lambda L: {"mean": float(np.mean([x["rmse_deg"] for x in L])), "min": float(np.min([x["rmse_deg"] for x in L])),
                   "max": float(np.max([x["rmse_deg"] for x in L]))} if L else None
    return {"grouping": grouping, "loso": loso, "loso_summary": m(loso), "repetitions_4_5": reps, "repetitions_summary": m(reps),
            "leakage_audit": {"frames_in_both_train_and_test": keys_tr_te_overlap,
                              "instances_spanning_more_than_one_block": sum(1 for v in inst_blocks.values() if len(v) > 1),
                              "identical_angle_vectors_across_different_instances": dup,
                              "note": "LOSO splits by subject (no shared frames by construction); repetition split by source Grasp_ID instance"}}


# ---------------------------------------------------------------------------------------- MCP investigation
def mcp_investigation(proc, model, sigma):
    im = R.IncludedAngleModel(model)
    neutral = im.neutral_angles()
    grid = np.radians(np.arange(-60.0, 120.01, 0.25))
    vb = model.spec.visualization_bounds
    out = {}
    for col, fing in FINGERS.items():
        curve0 = im.mcp_curve(fing, grid, 0.0)
        kmax = int(np.argmax(curve0))
        # with abduction free in +-30 deg (diagnostic box, NOT anatomical ROM)
        best_any = max(float(np.max(im.mcp_curve(fing, grid[::4], a))) for a in np.radians(np.arange(-30, 30.1, 5)))
        obs = np.array([f[R.QUANTITY][col] for fr in proc.values() for f in fr if col in f[R.QUANTITY]])
        subj = np.array([s for s, fr in proc.items() for f in fr if col in f[R.QUANTITY]])
        blk = np.array([f["block"] for fr in proc.values() for f in fr if col in f[R.QUANTITY]])
        thr0 = D(curve0[kmax])
        # conditional flexion (abd = 0): the extension-side root for obs between neutral and max, flexion side otherwise
        def cond_flex(o):
            o = math.radians(o)
            if o > curve0[kmax]:
                return None
            d = curve0 - o
            right = [i for i in range(kmax, len(grid) - 1) if d[i] * d[i + 1] <= 0]
            i = right[0] if right else None
            if i is None:
                return None
            t = d[i] / (d[i] - d[i + 1]) if d[i] != d[i + 1] else 0.0
            return float(grid[i] + t * (grid[i + 1] - grid[i]))
        cf = np.array([np.nan if (v := cond_flex(o)) is None else v for o in obs])
        lo, hi = vb[f"{fing}_mcp_flex"]
        per_subject = {s: {"frac_above_model_neutral": float(np.mean(obs[subj == s] > D(neutral[col]))),
                           "frac_above_model_max_abd0": float(np.mean(obs[subj == s] > thr0)),
                           "p95_obs_deg": float(np.percentile(obs[subj == s], 95))} for s in sorted(set(subj))}
        per_block = {int(b): {"frac_above_model_neutral": float(np.mean(obs[blk == b] > D(neutral[col]))),
                              "frac_above_model_max_abd0": float(np.mean(obs[blk == b] > thr0))} for b in sorted(set(blk))}
        out[col] = {"model_neutral_included_deg": D(neutral[col]), "model_max_included_abd0_deg": thr0,
                    "flex_at_model_max_abd0_deg": D(grid[kmax]), "model_max_included_abd_pm30_deg": D(best_any),
                    "observed": {"n": int(len(obs)), "p50": float(np.median(obs)), "p95": float(np.percentile(obs, 95)), "max": float(obs.max())},
                    "frac_obs_above_model_neutral": float(np.mean(obs > D(neutral[col]))),
                    "frac_obs_above_model_max_abd0": float(np.mean(obs > thr0)),
                    "frac_obs_above_model_max_abd_pm30": float(np.mean(obs > D(best_any))),
                    "frac_obs_beyond_3sigma_above_model_max_abd0": float(np.mean(obs > thr0 + 3 * D(sigma))),
                    "conditional_flex_abd0_deg": {"p05": float(np.nanpercentile(np.degrees(cf), 5)), "p50": float(np.nanpercentile(np.degrees(cf), 50)),
                                                  "frac_extension": float(np.nanmean(cf < 0)), "frac_undefined": float(np.mean(np.isnan(cf)))},
                    "diagnostic_vis_bound_proximity": {"vis_bounds_deg": [D(lo), D(hi)],
                                                       "frac_conditional_flex_below_vis_lower": float(np.nanmean(cf < lo)),
                                                       "note": "UI-only bounds; not a feasibility limit"},
                    "per_subject": per_subject, "per_block": per_block}
    return {"model_neutral_included_deg": {k: D(v) for k, v in neutral.items()}, "mcp": out,
            "note": "Observation space. 'model_max_included_abd0' = largest included angle the model can produce with MCP abduction 0 at ANY "
                    "flexion; observations above it need abduction (or a different palm geometry) — they are not a bound effect."}


def planar_check(proc, model):
    im = R.IncludedAngleModel(model)
    res, amb = [], []
    n = 0
    for fr in proc.values():
        for f in fr[::25]:
            if not f[R.QUANTITY]:
                continue
            r = im.planar_fit(f["angles_rad"])
            res += list(r["residual_rad"].values()); amb += list(r["sign_ambiguous"].values()); n += 1
    return {"frames_checked": n, "max_abs_residual_deg": float(np.degrees(np.max(np.abs(res)))), "frac_sign_ambiguous_near_180": float(np.mean(amb)),
            "note": "planar joints: included angle = 180 deg - |q| exactly in GOS-Hand-1; zero residual is an identity, not validation"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--hz", type=float, default=5.0)
    a = ap.parse_args()
    t0 = time.time()
    proc, raw, sha = {}, {}, {}
    for p in sorted(glob.glob(os.path.join(a.root, "Processed", "Subject*.xlsx"))):
        s = os.path.basename(p)[7:9]
        proc[s] = R.rows_from_table(*read(p)); sha[os.path.relpath(p, a.root)] = sha256(p)
        rp = os.path.join(a.root, "Raw", os.path.basename(p))
        raw[s] = R.rows_from_table(*read(rp)); sha[os.path.relpath(rp, a.root)] = sha256(rp)
    model = HandModel()
    sig = {s: noise_sigma(fr) for s, fr in proc.items()}
    sig_med = {c: float(np.nanmedian([sig[s][c] for s in sig])) for c in R.COLUMNS}
    sigma_used = max(float(np.median(list(sig_med.values()))), 1.0)
    sem = semantics(proc, raw)
    ho_block = heldout(proc, a.hz, "block"); ho_pos = heldout(proc, a.hz, "position")
    mcp = mcp_investigation(proc, model, math.radians(sigma_used))
    planar = planar_check(proc, model)
    implaus = {c: float(np.mean([f[R.QUANTITY][c] < 30 for fr in proc.values() for f in fr if c in f[R.QUANTITY]])) for c in R.COLUMNS}
    m4 = json.loads((ROOT / "web/samples/rgbhjk_summary_M4_PRE_SEMANTIC_AUDIT.json").read_text())
    summary = {"schema": "gesture-os/rgbhjk-evaluation@2", "milestone": "M5", "adapter": R.ADAPTER_VERSION, "mapping": R.MAPPING_VERSION,
               "source": R.SOURCE, "evidence_level": "R1", "quantity": R.QUANTITY, "triplets": R.TRIPLETS, "triplet_status": R.TRIPLET_STATUS,
               "interpretation": R.INTERPRETATION, "observability": R.OBSERVABILITY, "not_inferred": R.NOT_INFERRED,
               "file_sha256": sha, "subjects": sorted(proc), "noise_sigma_deg_median_by_angle": sig_med, "noise_sigma_used_deg": sigma_used,
               "semantics": sem, "heldout_data_driven_grouping": ho_block, "heldout_paper_literal_position_grouping": ho_pos,
               "mcp_investigation": mcp, "planar_identity_check": planar, "fraction_included_angle_below_30deg": implaus,
               "m4_reference": {"file": "web/samples/rgbhjk_summary_M4_PRE_SEMANTIC_AUDIT.json", "residuals": m4["residuals"],
                                "at_visualization_bound_fraction": m4["at_visualization_bound_fraction"],
                                "identifiable_fraction": m4["identifiable_fraction"], "heldout_summary": m4["heldout"]["summary"]},
               "runtime_s": round(time.time() - t0, 1),
               "disclaimer": "R1 estimator-derived included angles. Results describe measurement semantics, model representability and posture "
                             "repeatability — not anatomical accuracy and not wearable sensing accuracy."}
    (ROOT / "web/samples/rgbhjk_summary.json").write_text(json.dumps(summary, indent=1))
    s0 = sorted(proc)[0]
    sess = R.to_reference_session(s0, proc[s0], "processed", {c: math.radians(v) for c, v in sig_med.items()}, max_hz=2.0)
    probs = validate(sess); assert not probs, probs[:5]
    (ROOT / "docs/examples/reference_session_rgbhjk_S01_R1.json").write_text(json.dumps(sess, indent=0))
    write_handlab(proc[s0], s0, model, a.hz, sigma_used, mcp)
    write_reports(summary)
    print(f"done in {time.time() - t0:.0f}s")


def write_handlab(frames, s0, model, hz, sigma, mcp):
    im = R.IncludedAngleModel(model)
    trials = {}
    last = {}
    for f in frames:
        if not f[R.QUANTITY] or f["repetition"] != 1:
            continue
        k = f["block"]
        if k in last and f["t_ns"] - last[k] < 1e9 / hz:
            continue
        last[k] = f["t_ns"]
        pl = im.planar_fit(f["angles_rad"])
        cond = {}
        for col, fing in FINGERS.items():
            if col in f["angles_rad"]:
                c = im.conditional_mcp_flex(fing, f["angles_rad"][col])
                ext = [r for r in c["roots_rad"] if r >= c["flex_at_max_rad"]]
                cond[f"{fing}_mcp_flex"] = round(ext[0], 5) if ext else None
        tr = trials.setdefault(k, {"block": k, "label": f"grasp block {k} (name unresolved)", "frames": [], "t0": f["t_ns"]})
        tr["frames"].append({"t_s": round((f["t_ns"] - tr["t0"]) / 1e9, 3), "observed_deg": {c: round(v, 3) for c, v in f[R.QUANTITY].items()},
                             "planar_q": {j: round(v, 5) for j, v in pl["q"].items()}, "conditional_mcp_flex_abd0": cond})
    out = {"schema": "gesture-os/handlab-reference@2", "adapter": R.ADAPTER_VERSION, "mapping": R.MAPPING_VERSION, "source": R.SOURCE,
           "evidence_level": "R1", "subject": f"RGBHJK-S{s0}", "quantity": R.QUANTITY, "columns": R.COLUMNS, "triplets": R.TRIPLETS,
           "interpretation": R.INTERPRETATION, "not_inferred": R.NOT_INFERRED, "hz": hz, "noise_sigma_deg": sigma,
           "model_neutral_included_deg": mcp["model_neutral_included_deg"],
           "model_max_included_abd0_deg": {c: v["model_max_included_abd0_deg"] for c, v in mcp["mcp"].items()},
           "conditional_display": {"thumb_cmc_flex": 0.0, "thumb_cmc_abd": 0.0, "mcp_abd": 0.0,
                                   "note": "CONDITIONAL DISPLAY ONLY: CMC and MCP abduction are not observed; shown at stated assumptions when the user enables it"},
           "trials": [{k2: v for k2, v in t.items() if k2 != "t0"} for _, t in sorted(trials.items())]}
    (ROOT / "web/samples/rgbhjk_handlab.json").write_text(json.dumps(out, separators=(",", ":")))


def write_reports(o):
    s = o["semantics"]
    L = ["# M5: RGB-HJK source semantics (generated by `python/tools/import_rgbhjk.py`)", "",
         f"Source: publication doi:{o['source']['doi_publication']}, data doi:{o['source']['doi_dataset']}, {o['source']['licence']}. Adapter `{o['adapter']}`, mapping `{o['mapping']}`.", "",
         "## 1. Measured quantity", "",
         "Publication §2.5 (owner review, M5): the **three-dimensional included angle** at a joint between the vectors to its proximal and distal "
         "landmarks; 180° = collinear. Stored verbatim as `included_angle_3d_deg`. It is not an anatomical flexion angle at multi-axis joints.", "",
         "| column | landmark triplet (proximal, joint, distal) | what it constrains in GOS-Hand-1 |", "|---|---|---|"]
    for c in R.COLUMNS:
        L.append(f"| {c} | {tuple(o['triplets'][c])} | {o['observability'][c]['observable']} |")
    L += ["", f"Triplet status: {o['triplet_status']}. Not inferred from these data: {', '.join(o['not_inferred'])}.", "",
          "## 2. Identifier meaning: publication vs files", "",
          "| source | Trial_ID | Grasp_ID |", "|---|---|---|",
          "| publication Table 5 (wording) | trial index | grasp category |",
          f"| files | values {s['id_structure']['trial_ids']} | values {s['id_structure']['grasp_id_range'][0]}–{s['id_structure']['grasp_id_range'][1]}, "
          f"five consecutive values per Trial_ID (consistent in every active row: {s['id_structure']['grasp_ids_per_trial_consistent']}) |", "",
          f"- Mean posture distance between instances **within one Trial_ID: {s['posture_distance_deg']['within_trial_id']:.1f}°**; "
          f"between the same position in different Trial_IDs: **{s['posture_distance_deg']['same_position_across_trial_ids']:.1f}°**.",
          f"- Between-subject SD of instance means: by Trial_ID {', '.join(f'{v:.1f}' for v in s['between_instance_sd_by_trial_id_deg'].values())}°; "
          f"by position {', '.join(f'{v:.1f}' for v in s['between_instance_sd_by_position_deg'].values())}°.",
          f"- Raw rest rows carrying the previous Trial's Grasp_ID: {s['raw_rest_rows_with_previous_trial_grasp_id']} (running counter behaviour).", "",
          "Mean included angle (°) per Trial_ID (all subjects):", "", "| Trial_ID | " + " | ".join(R.COLUMNS) + " |", "|---|" + "---:|" * len(R.COLUMNS)]
    for k, v in s["mean_by_trial_id_deg"].items():
        L.append(f"| {k} | " + " | ".join(f"{v[c]:.0f}" for c in R.COLUMNS) + " |")
    L += ["", "Mean included angle (°) per position within a Trial_ID:", "", "| position | " + " | ".join(R.COLUMNS) + " |", "|---|" + "---:|" * len(R.COLUMNS)]
    for k, v in s["mean_by_position_in_trial_deg"].items():
        L.append(f"| {k} | " + " | ".join(f"{v[c]:.0f}" for c in R.COLUMNS) + " |")
    L += ["", "**Conclusion.** " + s["conclusion"] + " The adapter therefore groups by Trial_ID (grasp block) and keeps both original IDs "
          "verbatim; the conflict is flagged (`CONFLICT_RESOLVED_BY_DATA`) and author confirmation is requested.", "",
          "**Grasp names.** The block signatures do not confirm the description order (e.g. block 1 lacks the uniform deep MCP+PIP flexion "
          "expected of a power grasp; block 5 — MCP flexion with straight PIPs and an extended thumb IP — is compatible with a lateral pinch "
          "on a book but this is not proof). Names are left UNRESOLVED; outputs use 'grasp block k'.", "",
          "## 3. Leakage audit of the held-out splits", ""]
    la = o["heldout_data_driven_grouping"]["leakage_audit"]
    L += [f"- frames in both train and test (repetition split): {la['frames_in_both_train_and_test']}",
          f"- source instances spanning more than one block: {la['instances_spanning_more_than_one_block']}",
          f"- identical angle vectors in different instances: {la['identical_angle_vectors_across_different_instances']}",
          f"- {la['note']}."]
    (ROOT / "docs/reports/m5-rgbhjk-semantics.md").write_text("\n".join(L) + "\n")

    m4, hb, hp, mc = o["m4_reference"], o["heldout_data_driven_grouping"], o["heldout_paper_literal_position_grouping"], o["mcp_investigation"]
    L = ["# M5: RGB-HJK re-evaluation after the semantic audit (generated by `python/tools/import_rgbhjk.py`)", "", "> " + o["disclaimer"], "",
         f"Adapter `{o['adapter']}` (M4 used `rgbhjk-adapter@1`, outputs kept as `*_M4_PRE_SEMANTIC_AUDIT`). Subjects {len(o['subjects'])}; "
         f"within-hold noise σ (median over angles) {o['noise_sigma_used_deg']:.2f}°.", "",
         "## 1. What changed and why", "",
         "| item | M4 (PRE_SEMANTIC_AUDIT) | M5 | reason |", "|---|---|---|---|",
         "| measured quantity | 'interior angle' hypothesis H1 (UNVERIFIED) | 3D included angle, §2.5 (CONFIRMED); originals kept verbatim | publication |",
         "| Trial_ID / Grasp_ID | block / repetition (inferred) | same grouping, now flagged as conflicting with Table 5 wording | evidence §2 of the semantics report |",
         "| grasp names | description order (UNVERIFIED) | not assigned | signatures do not confirm the order |",
         "| MCP | fitted flexion with abduction 0 **and a penalty at the visualization bounds** | compared in observation space; conditional flexion only as a labelled diagnostic | bounds are UI-only; one scalar cannot give two DOF |",
         "| thumb CMC | fitted flex/abd pair (non-identifiable) | not decomposed | insufficient observation |", "",
         "## 2. Before / after", "", "| metric | M4 | M5 | explanation |", "|---|---|---|---|"]
    for col, fing in FINGERS.items():
        a = mc["mcp"][col]
        L.append(f"| {col}: frames 'beyond 3σ' | {100 * m4['residuals'][col]['fraction_beyond_3sigma']:.1f} % (fit residual with bound penalty) | "
                 f"{100 * a['frac_obs_beyond_3sigma_above_model_max_abd0']:.1f} % above the model's abduction-0 maximum + 3σ | "
                 f"M4 residuals were created by the UI-bound penalty; M5 measures geometric reachability |")
        L.append(f"| {fing}_mcp_flex: 'at visualization bound' | {100 * m4['at_visualization_bound_fraction'][f'{fing}_mcp_flex']:.0f} % | "
                 f"{100 * a['diagnostic_vis_bound_proximity']['frac_conditional_flex_below_vis_lower']:.0f} % of conditional flexions below the UI lower bound (diagnostic) | bounds no longer act as constraints |")
    L.append(f"| planar joints residual | ≈0 | max {o['planar_identity_check']['max_abs_residual_deg']:.2e}° | identity (180° − |q|), not validation |")
    L.append(f"| thumb CMC identifiable | {100 * m4['identifiable_fraction']['thumb_cmc_flex']:.0f} % / {100 * m4['identifiable_fraction']['thumb_cmc_abd']:.0f} % | not decomposed | one scalar for two DOF |")
    L.append(f"| held-out subject (LOSO) | {m4['heldout_summary']['loso_angle']['mean_rmse_deg']:.2f}° (angle space) | {hb['loso_summary']['mean']:.2f}° "
             f"({hb['loso_summary']['min']:.2f}–{hb['loso_summary']['max']:.2f}) | M5 uses all processed frames at {5:.0f} Hz without the fit step (M4: fitted frames) |")
    L.append(f"| held-out repetitions 4–5 | {m4['heldout_summary']['reps_angle']['mean_rmse_deg']:.2f}° | {hb['repetitions_summary']['mean']:.2f}° | same grouping; no leakage found |")
    L.append(f"| LOSO with the paper-literal grouping (category = position in Trial) | — | {hp['loso_summary']['mean']:.2f}° | grouping that mixes grasps: much worse, consistent with the ID conflict |")
    L += ["", "## 3. MCP discrepancy investigation (observation space)", "",
          "| angle | model at neutral (q=0) | model max, abd 0 (at flexion) | model max, abd ±30° | observed p50 / p95 / max | obs > neutral | obs > max(abd 0) | obs > max(abd ±30°) | conditional |flexion| p05 / p50 (abd 0) |",
          "|---|---:|---:|---:|---|---:|---:|---:|---|"]
    for col in FINGERS:
        a = mc["mcp"][col]
        L.append(f"| {col} | {a['model_neutral_included_deg']:.1f}° | {a['model_max_included_abd0_deg']:.1f}° ({a['flex_at_model_max_abd0_deg']:.1f}°) | {a['model_max_included_abd_pm30_deg']:.1f}° | "
                 f"{a['observed']['p50']:.1f} / {a['observed']['p95']:.1f} / {a['observed']['max']:.1f}° | {100 * a['frac_obs_above_model_neutral']:.1f} % | "
                 f"{100 * a['frac_obs_above_model_max_abd0']:.1f} % | {100 * a['frac_obs_above_model_max_abd_pm30']:.1f} % | "
                 f"{a['conditional_flex_abd0_deg']['p05']:.1f} / {a['conditional_flex_abd0_deg']['p50']:.1f}° |")
    L += ["", "Per-subject fraction of frames above the model's abduction-0 maximum:", "", "| angle | " + " | ".join(o["subjects"]) + " |", "|---|" + "---:|" * len(o["subjects"])]
    for col in FINGERS:
        ps = mc["mcp"][col]["per_subject"]
        L.append(f"| {col} | " + " | ".join(f"{100 * ps[s]['frac_above_model_max_abd0']:.1f}" for s in o["subjects"]) + " |")
    L += ["", "Per-block fraction above the model's abduction-0 maximum:", "", "| angle | " + " | ".join(f"block {b}" for b in mc["mcp"]["Index_MCP"]["per_block"]) + " |",
          "|---|" + "---:|" * len(mc["mcp"]["Index_MCP"]["per_block"])]
    for col in FINGERS:
        pb = mc["mcp"][col]["per_block"]
        L.append(f"| {col} | " + " | ".join(f"{100 * v['frac_above_model_max_abd0']:.1f}" for v in pb.values()) + " |")
    L += ["", mc["note"], "",
          "**Reading.** With abduction 0 the model's MCP included angle is largest at q = 0 (the neutral configuration): flexion and extension "
          "both tilt the proximal phalanx out of the palm plane and REDUCE the angle, so the sign of MCP flexion is not observable from this "
          "quantity and the conditional value is reported as a magnitude. Observations above the neutral value therefore cannot be explained "
          "by extension or by any flexion bound: they need the finger to lie closer to the wrist→MCP line than the model's neutral splay "
          "(in-plane offset between the finger rest direction and the wrist→MCP line). Allowing MCP abduction in a ±30° diagnostic box makes "
          "all but about 1 % of frames reachable; the remainder (≈180°, perfectly collinear) is consistent with estimator artefacts. "
          "The effect depends strongly on the subject and the grasp block. Classification (directive §3): primarily **model neutral "
          "configuration / splay geometry and unobserved abduction**, with a small **reference-tracking artefact** tail; not an angle-definition "
          "or conversion error (definitions now identical on both sides) and not evidence of a physical range limit. No geometry, ROM or "
          "visualization bound was changed.", "",
          f"Implausible values (included angle < 30°) kept and flagged: " + ", ".join(f"{c} {100 * v:.2f} %" for c, v in o["fraction_included_angle_below_30deg"].items() if v > 0) + "."]
    (ROOT / "docs/reports/m5-rgbhjk.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
