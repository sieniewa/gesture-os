"""M7 abduction-resolving neutral-splay feasibility study on BHaM long-finger markers (R1; S0 is NOT changed).

  python tools/m7_splay_feasibility.py --subsets <scratch>/bham_subset
Writes web/samples/m7_splay_feasibility.json and docs/reports/m7-splay-feasibility.md.

Quantity: in-plane angle of the proximal-phalanx marker line (nDistMC -> nProx, dorsal skin markers) about the palm normal,
measured in the palm frame of the SAME frame (x radial, y distal, z = x × y; canonical right hand after the M7 chirality
adjudication). Sign: + = toward the THUMB (radial) for every finger (anatomical, not the legacy stored sign). Two references:
  ref_meta  : the metacarpal marker line (nProxMC -> nDistMC); the little finger has no 5ProxMC marker -> 4ProxMC is used as a
              labelled proxy (ring/little metacarpals then share a proximal point).
  ref_wrist : the wrist-centre -> nDistMC line (comparable with GOS-Hand-1's wrist -> MCP neutral direction).
Requirements checked (M7 directive §4): (1) independently observed lateral movement, (2) explicit zero / rest definition,
(3) separability of MCP abduction and splay offset or a gauge convention, (4) held-out participant/session validation,
(5) sensitivity to marker placement and calibration.
"""
from __future__ import annotations
import argparse, glob, json, math, os, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.datasets import bham_handside as H  # noqa: E402

D = math.degrees
FING = {"index": ("2ProxMC", "2DistMC", "2Prox", "2Med", (5, 6)), "middle": ("3ProxMC", "3DistMC", "3Prox", "3Med", (9, 10)),
        "ring": ("4ProxMC", "4DistMC", "4Prox", "4Med", (13, 14)), "little": ("4ProxMC", "5DistMC", "5Prox", "5Med", (17, 18))}
PLACEMENT_SD_M = 0.002          # ASSUMED lateral skin-marker placement sd (scenario, not measured)


def load(meta, z, t, S):
    k = f"{t}/FilteredTrajectories"
    if k not in z.files or meta["tasks"].get(t) in (None, "missing"):
        return None
    names = meta["tasks"][t]["FilteredTrajectories"]["attrs"]["Markers"]
    A = z[k][:, 2:].reshape(len(z[k]), len(names), 3) / 1000.0 * S
    return {n: A[:, i] for i, n in enumerate(names)}


def angles(M, fing, ref):
    """Per-frame signed in-plane angle (deg, + radial) and out-of-plane (flexion-like) angle of the phalanx line."""
    pm, dm, pr, _, _ = FING[fing]
    if pr not in M or dm not in M:
        return None, None
    x, y, z = H.palm_axes_rh(M)
    u = M[pr] - M[dm]
    r = (M[dm] - M[pm]) if ref == "meta" else (M[dm] - 0.5 * (M["Radius"] + M["Ulna"]))
    pu = np.stack([np.sum(u * x, -1), np.sum(u * y, -1)], -1); prf = np.stack([np.sum(r * x, -1), np.sum(r * y, -1)], -1)
    # + = toward the thumb (radial = +x): rotation from ref to u that moves toward +x is clockwise viewed from +z
    th = -np.degrees(np.arctan2(prf[:, 0] * pu[:, 1] - prf[:, 1] * pu[:, 0], np.sum(prf * pu, -1)))
    oop = np.degrees(np.arcsin(np.clip(np.sum(u * z, -1) / np.linalg.norm(u, axis=-1), -1, 1)))
    return th, oop


def trials(tm, n):
    tb = tm.get("TrialBounds")
    if not isinstance(tb, list) or len(tb) < 7:
        e = np.linspace(0, n, 7).astype(int)
        return [(int(e[i]), int(e[i + 1])) for i in range(6)]
    rows = np.array([float(x) for x in tb]).reshape(-1, 7)
    return [(max(0, int(r[1]) - 1), min(n, int(r[4]))) for r in rows]


def participant(f, hs):
    pid = os.path.basename(f)[:4]
    if pid not in hs or hs[pid].get("reflect_filtered_to_canonical_right") is None:
        return None
    meta, z = json.load(open(f)), np.load(f[:-5] + ".npz")
    S = np.array([-1.0, 1, 1]) if hs[pid]["reflect_filtered_to_canonical_right"] else np.ones(3)
    st = load(meta, z, "Static_Calibration", S)
    ab = load(meta, z, "RoM_Ind_ABAD", S)
    if st is None:
        return None
    out = {"participant": pid, "recorded_side": hs[pid]["recorded_side"], "rest": {}, "rest_repeat": {}, "abad": None, "placement_sd_deg": {}}
    rng = np.random.default_rng(int(pid[1:]))
    for fing in FING:
        for ref in ("meta", "wrist"):
            th, oop = angles(st, fing, ref)
            if th is None or not np.isfinite(th).any():
                continue
            out["rest"].setdefault(fing, {})[ref] = {"deg": float(np.nanmedian(th)), "static_sd_deg": float(np.nanstd(th)),
                                                     "out_of_plane_deg": float(np.nanmedian(oop))}
        # within-session repeat of the rest posture: first 0.3 s of every thumb-task trial (fingers not instructed to move)
        reps = []
        for t in ("RoM_Th_FE", "RoM_Th_ABAD_Palmar", "RoM_Th_ABAD_Radial"):
            M = load(meta, z, t, S)
            if M is None:
                continue
            th, _ = angles(M, fing, "meta")
            if th is None:
                continue
            for s, e in trials(meta["tasks"][t], len(th)):
                v = th[s:min(e, s + 30)]
                if np.isfinite(v).sum() > 5:
                    reps.append(float(np.nanmedian(v)))
        if reps:
            out["rest_repeat"][fing] = {"n_trials": len(reps), "median_deg": float(np.median(reps)), "sd_deg": float(np.std(reps, ddof=1)) if len(reps) > 1 else None}
        # marker placement scenario: lateral (in-plane, perpendicular) offsets of the 3 markers, sd PLACEMENT_SD_M
        pm, dm, pr, _, _ = FING[fing]
        if pr in st:
            base = {k: np.nanmedian(v, axis=0) for k, v in st.items()}
            x, y, zz = H.palm_axes_rh(base)
            sims = []
            for _ in range(200):
                b = dict(base)
                for mname in (pm, dm, pr):
                    b[mname] = base[mname] + rng.normal(0, PLACEMENT_SD_M) * x
                th, _ = angles({k: v[None] for k, v in b.items()}, fing, "meta")
                sims.append(th[0])
            out["placement_sd_deg"][fing] = float(np.std(sims))
    if ab is not None:
        th, oop = angles(ab, "index", "meta")
        thm, _ = angles(ab, "middle", "meta")
        tr = trials(meta["tasks"]["RoM_Ind_ABAD"], len(th))
        per = []
        for s, e in tr:
            v, o = th[s:e], oop[s:e]
            ok = np.isfinite(v) & np.isfinite(o)
            if ok.sum() < 20:
                continue
            per.append({"min": float(np.percentile(v[ok], 2)), "max": float(np.percentile(v[ok], 98)), "mid": float(0.5 * (np.percentile(v[ok], 2) + np.percentile(v[ok], 98))),
                        "flex_range": float(np.ptp(o[ok])), "corr_lateral_flex": float(np.corrcoef(v[ok], o[ok])[0, 1]) if np.std(o[ok]) > 0 else None,
                        "middle_range": float(np.nanpercentile(thm[s:e], 98) - np.nanpercentile(thm[s:e], 2)) if thm is not None else None})
        if per:
            out["abad"] = {"n_trials": len(per), "range_deg_median": float(np.median([p["max"] - p["min"] for p in per])),
                           "mid_deg_median": float(np.median([p["mid"] for p in per])), "mid_deg_sd": float(np.std([p["mid"] for p in per], ddof=1)) if len(per) > 1 else None,
                           "min_deg_median": float(np.median([p["min"] for p in per])), "max_deg_median": float(np.median([p["max"] for p in per])),
                           "flex_range_deg_median": float(np.median([p["flex_range"] for p in per])),
                           "abs_corr_lateral_flex_median": float(np.median([abs(p["corr_lateral_flex"]) for p in per if p["corr_lateral_flex"] is not None])),
                           "middle_finger_range_deg_median": float(np.median([p["middle_range"] for p in per if p["middle_range"] is not None]))}
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--subsets", required=True); a = ap.parse_args()
    hs = json.loads((ROOT / "web/samples/m7_bham_handside.json").read_text())["participants"]
    rows = [r for r in (participant(f, hs) for f in sorted(glob.glob(os.path.join(a.subsets, "B0??.json")))) if r]
    rows = [r for r in rows if r["participant"] not in ("B001", "B018")]
    model = HandModel()
    L = model.forward(model.preset("neutral"), "right").landmarks
    ex, ey = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    def sgn(r, u):
        a_, b_ = np.array([r @ ex, r @ ey]), np.array([u @ ex, u @ ey])
        return -D(math.atan2(a_[0] * b_[1] - a_[1] * b_[0], a_ @ b_))
    model_neutral = {f: sgn(np.asarray(L[lm[0]]) - np.asarray(L[0]), np.asarray(L[lm[1]]) - np.asarray(L[lm[0]])) for f, (*_, lm) in FING.items()}
    pop = {}
    for fing in FING:
        for ref in ("meta", "wrist"):
            v = np.array([r["rest"][fing][ref]["deg"] for r in rows if fing in r["rest"] and ref in r["rest"][fing]])
            if not len(v):
                continue
            loo = np.array([abs(v[i] - np.median(np.delete(v, i))) for i in range(len(v))])
            pop.setdefault(fing, {})[ref] = {"n": int(len(v)), "median_deg": float(np.median(v)), "iqr_deg": [float(np.percentile(v, 25)), float(np.percentile(v, 75))],
                                             "between_participant_sd_deg": float(np.std(v, ddof=1)), "lopo_abs_error_median_deg": float(np.median(loo)),
                                             "lopo_rmse_deg": float(np.sqrt(np.mean(loo ** 2)))}
        rr = [r["rest_repeat"][fing]["sd_deg"] for r in rows if fing in r["rest_repeat"] and r["rest_repeat"][fing]["sd_deg"] is not None]
        pop[fing]["within_session_rest_sd_deg_median"] = float(np.median(rr)) if rr else None
        diff = [r["rest_repeat"][fing]["median_deg"] - r["rest"][fing]["meta"]["deg"] for r in rows if fing in r["rest_repeat"] and fing in r["rest"]]
        pop[fing]["rest_static_vs_task_start_median_abs_deg"] = float(np.median(np.abs(diff))) if diff else None
        ps = [r["placement_sd_deg"][fing] for r in rows if fing in r["placement_sd_deg"]]
        pop[fing]["placement_scenario_sd_deg_median"] = float(np.median(ps)) if ps else None
        pop[fing]["model_neutral_wrist_ref_deg"] = model_neutral[fing]
    ab = [r["abad"] for r in rows if r["abad"]]
    abs_ = {k: float(np.median([x[k] for x in ab])) for k in ("range_deg_median", "mid_deg_median", "min_deg_median", "max_deg_median", "flex_range_deg_median",
                                                              "abs_corr_lateral_flex_median", "middle_finger_range_deg_median")}
    abs_["n_participants"] = len(ab)
    abs_["mid_minus_rest_deg"] = [float(r["abad"]["mid_deg_median"] - r["rest"]["index"]["meta"]["deg"]) for r in rows if r["abad"] and "index" in r["rest"]]
    abs_["mid_minus_rest_median_deg"] = float(np.median(abs_["mid_minus_rest_deg"]))
    out = {"schema": "gesture-os/splay-feasibility@1", "milestone": "M7", "evidence_level": "R1", "source": "BHaM Filtered marker trajectories (chirality adjudicated, M7)",
           "sign": "+ = toward the thumb (radial), anatomical; NOT the legacy stored abduction sign", "placement_sd_assumed_mm": PLACEMENT_SD_M * 1e3,
           "participants": rows, "population": pop, "index_abad": abs_, "decision": "S0 unchanged (M7 directive)"}
    (ROOT / "web/samples/m7_splay_feasibility.json").write_text(json.dumps(out, indent=1, default=float))
    report(out)
    print(json.dumps({f: {k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk in ('median_deg', 'between_participant_sd_deg', 'lopo_rmse_deg')}) for k, v in p.items()} for f, p in pop.items()}, indent=1))
    print(json.dumps({k: v for k, v in abs_.items() if k != "mid_minus_rest_deg"}, indent=1))


def report(o):
    p, ab = o["population"], o["index_abad"]
    n = len(o["participants"])
    L = ["# M7: abduction-resolving neutral-splay feasibility (BHaM long fingers; generated by `python/tools/m7_splay_feasibility.py`)", "",
         "> R1, skin markers (one marker per long-finger phalanx). Decision: **S0 unchanged**. This study asks whether BHaM CAN resolve splay "
         "separately from MCP abduction; it does not calibrate the model.", "",
         f"Participants: {n} (B001 not recommended, B018 no Filtered static calibration). Sign: {o['sign']}. Chirality: M7 adjudication (no M6 reflections).", "",
         "## 1. Rest-posture in-plane angle of the proximal phalanx (static calibration)", "",
         "| finger | vs metacarpal marker line: median (IQR) | between-participant sd | leave-one-participant-out RMSE | vs wrist→MCP line: median (IQR) | GOS-Hand-1 neutral (wrist→MCP ref) | within-session repeat sd | static vs task-start | placement scenario sd |",
         "|---|---|---:|---:|---|---:|---:|---:|---:|"]
    for f, v in p.items():
        m, w = v.get("meta"), v.get("wrist")
        L.append(f"| {f}{' (4ProxMC proxy)' if f == 'little' else ''} | {m['median_deg']:+.1f}° ({m['iqr_deg'][0]:+.1f}…{m['iqr_deg'][1]:+.1f}) | {m['between_participant_sd_deg']:.1f}° | {m['lopo_rmse_deg']:.1f}° | "
                 f"{w['median_deg']:+.1f}° ({w['iqr_deg'][0]:+.1f}…{w['iqr_deg'][1]:+.1f}) | {v['model_neutral_wrist_ref_deg']:+.1f}° | "
                 f"{(v['within_session_rest_sd_deg_median'] or float('nan')):.1f}° | {(v['rest_static_vs_task_start_median_abs_deg'] or float('nan')):.1f}° | {(v['placement_scenario_sd_deg_median'] or float('nan')):.1f}° |")
    L += ["", "Within-session repeat = sd over the first 0.3 s of the thumb-task trials (long fingers not instructed to move), median over participants; "
          f"static vs task-start = |median task-start angle − static angle|. Placement scenario = ASSUMED {o['placement_sd_assumed_mm']:.0f} mm lateral sd per marker (not measured).", "",
          "## 2. Independently observed lateral movement (RoM_Ind_ABAD, index)", "",
          f"- Participants with the task: {ab['n_participants']}. Index lateral range per trial (2nd–98th percentile, median over participants): **{ab['range_deg_median']:.1f}°**; "
          f"limits {ab['min_deg_median']:+.1f}° … {ab['max_deg_median']:+.1f}° relative to the metacarpal marker line.",
          f"- Simultaneous out-of-plane (flexion-like) range {ab['flex_range_deg_median']:.1f}°, |correlation lateral vs out-of-plane| median {ab['abs_corr_lateral_flex_median']:.2f}: "
          + ("the lateral motion is observed largely independently of flexion." if ab["abs_corr_lateral_flex_median"] < 0.5 else
             "the lateral angle is STRONGLY correlated with the out-of-plane angle within trials — either a genuine abduction–extension coupling of the movement "
             "or a projection artefact of single dorsal markers. With one marker per phalanx the two cannot be told apart, so requirement 1 is only partly met "
             "(index finger only; no abduction task for middle/ring/little)."),
          f"- Middle-finger lateral range during the index task: {ab['middle_finger_range_deg_median']:.1f}° (neighbour coupling / marker artefact).",
          f"- ROM centre minus rest angle (index): median {ab['mid_minus_rest_median_deg']:+.1f}° — the rest posture is not the centre of the abduction range.", "",
          "## 3. Requirements (M7 §4)", "",
          "| requirement | status from BHaM |", "|---|---|",
          "| 1. independently observed lateral movement | **partly, index only**: lateral range observed, but coupled with out-of-plane motion (see §2); middle/ring/little: rest posture only |",
          "| 2. explicit anatomical zero and rest posture | zero must be DEFINED: candidates Z1 metacarpal marker line, Z2 wrist→MCP line, Z3 abduction-ROM centre; rest = static calibration posture (protocol posture, not a verified neutral) |",
          "| 3. separable MCP abduction and splay offset | **not separable**: observed angle = offset + abduction(t); every frame (rest included) constrains only the sum. Separation requires a gauge (e.g. abduction = 0 at Z1, or at the rest posture), which fixes the offset by convention, not by measurement |",
          "| 4. held-out participant/session validation | participant: leave-one-out RMSE above (comparable to between-participant sd: no shared value predicts individuals well); session: NOT POSSIBLE (one hand session) |",
          "| 5. marker placement / calibration sensitivity | placement scenario sd above (assumed 2 mm); dorsal markers sit out of the palm plane (out-of-plane column in JSON); metacarpal line of the little finger is a proxy |", "",
          "## 4. Conclusion", "",
          "BHaM observes index-finger lateral motion (coupled with out-of-plane motion in the marker lines) and gives a population distribution of the rest-posture angle for all four "
          "fingers relative to marker-defined references. It cannot identify a splay offset separately from MCP abduction: that split is a gauge choice. "
          "The rest-posture angles vary between participants by several degrees, depend on the reference line (metacarpal vs wrist→MCP), and an "
          "assumed 2 mm marker-placement error alone moves them by a comparable amount (short DistMC→Prox marker baselines), "
          "so they do not support replacing S0. A future splay change needs a defined anatomical zero (e.g. calibrated metacarpal frames from imaging or "
          "multi-marker metacarpal clusters), abduction tasks for every finger, a second session, and a stated gauge. **S0 stays unchanged.**", "",
          "The RGB-HJK upper envelope is not used here and is not evidence that long fingers are collinear with their wrist→MCP lines."]
    (ROOT / "docs/reports/m7-splay-feasibility.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
