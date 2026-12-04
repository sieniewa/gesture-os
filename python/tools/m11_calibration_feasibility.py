"""M11 calibration feasibility update on GRABMyo (software research; NOT E1 evidence; P2 remains NOT DEMONSTRATED).

  python tools/m11_calibration_feasibility.py --root <GRABMyo P1-10> --heldout-root <P11-20> [--cache-dir D]

The M10 features cache (`m10_feats_p1_10.npz`, `m10_feats_p11_20.npz`) is reused when present. The features are causal
20-450 Hz, 200 ms windows / 100 ms step, onset 0.5 s skipped, TD features, for mono12 and bip6.

1. Total calibration time = instruction screen + n_prompts x (lead-in + hold + rest) + processing.
   * Processing (feature extraction for the calibration holds + fitting) is MEASURED on this machine, a developer container
     CPU. It is not the Raspberry Pi, which was not measured.
   * Lead-in, rest and instruction times are ASSUMED (central 1.0 / 1.5 / 5 s; ranges 0.5-2 / 1-2 / 3-10 s) until the
     timed guided procedure RC3 runs in E1.
   * 8 prompted classes incl. rest. k = examples per class. Hold H in {2, 3, 5} s.
   * A total <= 60 s is labelled "quick"; anything longer is "extended". Extended is allowed for E1a setup, but labelled.
2. Truncated-hold proxy. Calibration uses only the first H s of each target-day calibration hold: the windows that end
   <= H s. Test trials 4-7 are full 5 s holds, scored by trial accuracy (majority vote), as in M10. This is a PROXY: a
   real 2-3 s prompt differs from the start of a 5 s hold (anticipation, no sustained-contraction phase).
   Families per k in {1, 2, 3}: cal_only; weighted w = 0.5 and w = 0.05 (previous-session windows down-weighted); and the
   M10 frozen selection for that k (mono12 k = 2: adapt_stale lambda = 0.5, beta = 0.5). The previous session is session 1
   (day 1), all 7 trials at full length, as in M10. Negative transfer (weighted < cal_only) is counted per participant.
3. Calibration-quality estimation before interaction is enabled. Each estimator uses calibration data only:
   * split-half: fit on one half of every calibration hold (plus the weighted previous session) and score the other half;
     one window is dropped at the split so the halves do not overlap;
   * stale-on-calibration: accuracy of the previous-session model on the new calibration windows (a drift indicator);
   * Fisher ratio: between-class / within-class scatter of the calibration windows in the fitted model's standardised space;
   * training margin: mean top-1 minus top-2 posterior of the calibration windows.
   Each estimator is compared with the true test trial accuracy: Spearman rho, and AUC for detecting "test accuracy < 0.90".
   Added after the estimators above proved uninformative (reported as such): a cued VERIFICATION block, one extra trial per
   class (test trial 4), scored by the calibrated model. It is compared with the accuracy on trials 5-7. The block costs 8
   more prompts.
   Primary estimator (declared before evaluation): split-half accuracy, for the primary configuration mono12 k = 1 weighted
   w = 0.5, H = 3 s. Its warning threshold is chosen on development units (P1-10, day 8) by Youden's J. Test A (P1-10,
   day 29) and Test B (P11-20, days 8 and 29) are never used for any choice.
"""
from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr, beta as beta_dist

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m8_grabmyo_baseline import read_record, FS  # noqa: E402
from m10_calibration_study import extract, CLASSES, TEST_TRIALS, features_for_record  # noqa: E402
from gesture_os.sensing.calibration import CalLDA, adapt, calibration_time_s, label_calibration, QUICK_TARGET_S  # noqa: E402
from gesture_os.sensing.emg_baseline import majority  # noqa: E402
from gesture_os.rt.layout import load_layout, LayoutMontage  # noqa: E402

HOLDS = (2.0, 3.0, 5.0)
KS = (1, 2, 3)
MONTAGES = ("mono12", "bip6")
TIMING = {"lead_s": {"central": 1.0, "range": (0.5, 2.0)}, "rest_s": {"central": 1.5, "range": (1.0, 2.0)},
          "instruction_s": {"central": 5.0, "range": (3.0, 10.0)}}
PRIMARY = {"montage": "mono12", "k": 1, "family": "weighted_0.5", "hold_s": 3.0, "estimator": "split_half"}
M10_FROZEN = {"mono12": {1: ("weighted", {"w": 0.5}), 2: ("adapt_stale", {"lam": 0.5, "beta": 0.5}), 3: ("weighted", {"w": 0.05})},
              "bip6": {1: ("adapt_stale", {"lam": 1.0, "beta": 0.5}), 2: ("cal_only", {}), 3: ("weighted", {"w": 0.05})}}
OUT = ROOT / "web/samples/m11_calibration_feasibility.json"
REPORT = ROOT / "docs/reports/m11-calibration-feasibility.md"


def n_windows(hold_s: float) -> int:
    """Windows (200 ms, 100 ms step, from 0.5 s) that end <= hold_s."""
    return int(np.floor((hold_s - 0.7) / 0.1 + 1e-9)) + 1


def stack(F, keys, hold_s=None):
    Xs, ys, gs = [], [], []
    for i, k in enumerate(keys):
        f = F[k] if hold_s is None else F[k][:n_windows(hold_s)]
        Xs.append(f); ys += [k[2]] * len(f); gs += [i] * len(f)
    return np.concatenate(Xs).astype(float), np.array(ys), np.array(gs)


def keys(s, p, trials):
    return [(s, p, g, t) for g in CLASSES for t in trials]


def fit_family(fam, hp, Xold, yold, Xc, yc, stale):
    if fam == "cal_only":
        return CalLDA().fit(Xc, yc)
    if fam == "weighted":
        return CalLDA().fit(np.concatenate([Xold, Xc]), np.concatenate([yold, yc]),
                            np.concatenate([np.full(len(Xold), hp["w"]), np.ones(len(Xc))]))
    if fam == "adapt_stale":
        return adapt(stale, Xc, yc, hp["lam"], hp["beta"])
    raise ValueError(fam)


def families(montage, k):
    fams = {"cal_only": ("cal_only", {}), "weighted_0.5": ("weighted", {"w": 0.5}), "weighted_0.05": ("weighted", {"w": 0.05})}
    f, hp = M10_FROZEN[montage][k]
    fams["m10_frozen"] = (f, hp)
    return fams


def trial_acc(model, Xte, yte, gte):
    ids, dec = majority(model.predict(Xte), gte)
    truth = np.array([yte[gte == i][0] for i in ids])
    return float(np.mean(dec == truth))


def split_half(fam, hp, Xold, yold, F, ck, hold_s, stale):
    """Fit on one half of every calibration hold, score the other half (one window dropped at the split)."""
    n = n_windows(hold_s)
    h = n // 2
    A = [F[k][:h - 1] for k in ck]; B = [F[k][h:n] for k in ck]
    accs = []
    for tr, te in ((A, B), (B, A)):
        Xtr = np.concatenate(tr).astype(float); ytr = np.concatenate([[k[2]] * len(f) for k, f in zip(ck, tr)])
        Xte = np.concatenate(te).astype(float); yte = np.concatenate([[k[2]] * len(f) for k, f in zip(ck, te)])
        m = fit_family(fam, hp, Xold, yold, Xtr, ytr, stale)
        accs.append(float(np.mean(m.predict(Xte) == yte)))
    return float(np.mean(accs))


def fisher_ratio(model, Xc, yc):
    Z = (Xc - model.mu_) / model.sd_
    mu = Z.mean(0)
    sb = sum(np.sum(yc == c) * np.sum((Z[yc == c].mean(0) - mu) ** 2) for c in np.unique(yc))
    sw = sum(np.sum((Z[yc == c] - Z[yc == c].mean(0)) ** 2) for c in np.unique(yc))
    return float(sb / sw)


def train_margin(model, Xc):
    d = model.decision(Xc)
    P = np.exp(d - d.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
    s = np.sort(P, axis=1)
    return float(np.mean(s[:, -1] - s[:, -2]))


def evaluate_unit(F, p, target, montage):
    Fm = F[montage]
    Xold, yold, _ = stack(Fm, keys(1, p, range(1, 8)))
    stale = CalLDA().fit(Xold, yold)
    Xte, yte, gte = stack(Fm, keys(target, p, TEST_TRIALS))
    res = {"stale": trial_acc(stale, Xte, yte, gte), "configs": {}}
    for k in KS:
        ck = keys(target, p, range(1, k + 1))
        for H in HOLDS:
            Xc, yc, _ = stack(Fm, ck, H)
            for name, (fam, hp) in families(montage, k).items():
                m = fit_family(fam, hp, Xold, yold, Xc, yc, stale)
                r = {"test_trial_acc": trial_acc(m, Xte, yte, gte)}
                if (montage, k, name, H) == (PRIMARY["montage"], PRIMARY["k"], PRIMARY["family"], PRIMARY["hold_s"]) or (
                        montage == "mono12" and name in ("weighted_0.5", "cal_only") and H in (2.0, 3.0, 5.0)):
                    r["estimators"] = {"split_half": split_half(fam, hp, Xold, yold, Fm, ck, H, stale),
                                       "stale_on_calibration": float(np.mean(stale.predict(Xc) == yc)),
                                       "fisher_ratio": fisher_ratio(m, Xc, yc), "train_margin": train_margin(m, Xc)}
                if "estimators" in r:
                    Xv, yv, gv = stack(Fm, keys(target, p, (4,)))
                    Xr, yr, gr = stack(Fm, keys(target, p, (5, 6, 7)))
                    r["verification"] = {"trial4_acc": trial_acc(m, Xv, yv, gv), "trials5_7_acc": trial_acc(m, Xr, yr, gr)}
                res["configs"][f"k={k}|H={H}|{name}"] = r
    return res


def processing_time(root: Path) -> dict:
    """Median wall time on THIS machine: features for 8 holds of H s + a weighted fit with the previous session (k = 1)."""
    x, names = read_record(root / "session2_participant1_gesture17_trial1")
    w = [names.index(f"W{i}") for i in range(1, 13)]
    bip = LayoutMontage(load_layout("grabmyo-wrist12-v1"), "bipolar_longitudinal")
    rng = np.random.default_rng(0)
    Xold = rng.normal(size=(2400, 60)); yold = np.repeat(np.arange(8), 300)
    out = {}
    for H in HOLDS:
        seg = x[:int(H * FS), w]
        ts = []
        for _ in range(5):
            t0 = time.perf_counter()
            fs = [features_for_record(seg, bip)["mono12"] for _ in range(8)]       # 8 prompted holds (one per class, k = 1)
            Xc, yc = np.concatenate(fs), np.repeat(np.arange(8), [len(f) for f in fs])
            CalLDA().fit(np.concatenate([Xold, Xc]), np.concatenate([yold, yc]),
                         np.concatenate([np.full(len(Xold), 0.5), np.ones(len(Xc))]))
            ts.append(time.perf_counter() - t0)
        out[str(H)] = float(np.median(ts))
    return {"seconds_by_hold": out, "machine": "developer container CPU (NOT the Raspberry Pi; Pi unmeasured)",
            "what": "8 calibration holds: causal filter + windows + TD features (mono12 and bip6 derivation) + weighted CalLDA fit"}


def timing_table(proc: dict) -> list[dict]:
    rows = []
    for k in KS:
        for H in HOLDS:
            c = {n: v["central"] for n, v in TIMING.items()}
            lo = {n: v["range"][0] for n, v in TIMING.items()}
            hi = {n: v["range"][1] for n, v in TIMING.items()}
            ps = proc["seconds_by_hold"][str(H)]
            tc, tl, th = (calibration_time_s(8, k, H, d["lead_s"], d["rest_s"], d["instruction_s"], ps) for d in (c, lo, hi))
            rows.append({"k": k, "hold_s": H, "hold_time_s": 8 * k * H, "total_s_central": tc, "total_s_range": [tl, th],
                         "label_central": label_calibration(tc), "label_best_case": label_calibration(tl), "label_worst_case": label_calibration(th)})
    return rows


def auc(scores_bad, scores_good):
    """P(score of a good unit > score of a bad unit): higher estimator = better quality."""
    if not len(scores_bad) or not len(scores_good):
        return None
    s = [(a > b) + 0.5 * (a == b) for a in scores_good for b in scores_bad]
    return float(np.mean(s))


def cp_lower(x, n, conf=0.95):
    return float(beta_dist.ppf((1 - conf) / 2, x, n - x + 1)) if x > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--heldout-root", required=True); ap.add_argument("--cache-dir")
    a = ap.parse_args()
    t0 = time.time()
    cd = Path(a.cache_dir) if a.cache_dir else None
    F1 = extract(Path(a.root), range(1, 11), cd / "m10_feats_p1_10.npz" if cd else None)
    F2 = extract(Path(a.heldout_root), range(11, 21), cd / "m10_feats_p11_20.npz" if cd else None)
    units = {"dev_P1-10_day8": (F1, range(1, 11), 2), "testA_P1-10_day29": (F1, range(1, 11), 3),
             "testB_P11-20_day8": (F2, range(11, 21), 2), "testB_P11-20_day29": (F2, range(11, 21), 3)}
    R = {m: {u: {p: evaluate_unit(F, p, s, m) for p in ps} for u, (F, ps, s) in units.items()} for m in MONTAGES}
    print(f"evaluated {time.time() - t0:.0f}s", flush=True)
    proc = processing_time(Path(a.root))
    # ---- accuracy tables
    acc = {}
    for m in MONTAGES:
        for u in units:
            parts = R[m][u]
            cfgs = next(iter(parts.values()))["configs"]
            for c in cfgs:
                v = np.array([parts[p]["configs"][c]["test_trial_acc"] for p in parts])
                n_trials = 8 * len(TEST_TRIALS)
                correct = int(round(sum(v * n_trials)))
                acc[f"{m}|{u}|{c}"] = {"mean": float(v.mean()), "min": float(v.min()), "participants_ge_0.90": int(np.sum(v >= 0.9)),
                                       "participants": len(v), "pooled_trials": n_trials * len(v), "pooled_correct": correct,
                                       "pooled_cp_lower_95": cp_lower(correct, n_trials * len(v))}
            acc[f"{m}|{u}|stale"] = {"mean": float(np.mean([parts[p]["stale"] for p in parts]))}
    # ---- negative transfer (weighted vs cal_only, same k and H)
    neg = {}
    for m in MONTAGES:
        for u in units:
            for k in KS:
                for H in HOLDS:
                    for wname in ("weighted_0.5", "weighted_0.05"):
                        d = np.array([R[m][u][p]["configs"][f"k={k}|H={H}|{wname}"]["test_trial_acc"]
                                      - R[m][u][p]["configs"][f"k={k}|H={H}|cal_only"]["test_trial_acc"] for p in R[m][u]])
                        neg[f"{m}|{u}|k={k}|H={H}|{wname}-cal_only"] = {"mean_diff": float(d.mean()), "participants_worse": int(np.sum(d < 0)),
                                                                        "participants": len(d)}
    # ---- quality estimators (mono12 only)
    qual = {}
    for cfgname in [f"k=1|H={H}|weighted_0.5" for H in HOLDS] + [f"k={k}|H=3.0|{f}" for k in KS for f in ("weighted_0.5", "cal_only")]:
        pts = {u: [(R["mono12"][u][p]["configs"][cfgname].get("estimators"), R["mono12"][u][p]["configs"][cfgname]["test_trial_acc"])
                   for p in R["mono12"][u]] for u in units}
        if any(e is None for u in pts for e, _ in pts[u]):
            continue
        Q = {}
        for est in ("split_half", "stale_on_calibration", "fisher_ratio", "train_margin"):
            row = {}
            for grp, us in (("dev", ["dev_P1-10_day8"]), ("test", ["testA_P1-10_day29", "testB_P11-20_day8", "testB_P11-20_day29"])):
                e = np.array([x[est] for u in us for x, _ in pts[u]]); y = np.array([t for u in us for _, t in pts[u]])
                rho = spearmanr(e, y).statistic if np.std(e) > 0 and np.std(y) > 0 else None
                row[grp] = {"n_units": len(e), "spearman_rho": None if rho is None else float(rho),
                            "auc_detect_below_0.90": auc(e[y < 0.9], e[y >= 0.9]), "units_below_0.90": int(np.sum(y < 0.9))}
            Q[est] = row
        # warning threshold for split-half, chosen on dev (Youden), evaluated on test
        e_dev = np.array([x["split_half"] for x, _ in pts["dev_P1-10_day8"]]); y_dev = np.array([t for _, t in pts["dev_P1-10_day8"]])
        cands = np.unique(e_dev)
        def youden(th, e, y):
            bad, good = y < 0.9, y >= 0.9
            sens = np.mean(e[bad] < th) if bad.any() else np.nan
            spec = np.mean(e[good] >= th) if good.any() else np.nan
            return sens, spec
        best = max(cands, key=lambda th: np.nansum(youden(th, e_dev, y_dev)) - 1) if len(cands) else None
        e_te = np.array([x["split_half"] for u in units if u != "dev_P1-10_day8" for x, _ in pts[u]])
        y_te = np.array([t for u in units if u != "dev_P1-10_day8" for _, t in pts[u]])
        se, sp = youden(best, e_te, y_te) if best is not None else (None, None)
        Q["split_half_warning_rule"] = {"threshold_from_dev": None if best is None else float(best),
                                        "dev_units_below_0.90": int(np.sum(y_dev < 0.9)),
                                        "test_sensitivity_for_below_0.90": None if se is None or np.isnan(se) else float(se),
                                        "test_specificity": None if sp is None or np.isnan(sp) else float(sp),
                                        "test_units_below_0.90": int(np.sum(y_te < 0.9)), "test_units": len(y_te)}
        ver = [R["mono12"][u][p]["configs"][cfgname]["verification"] for u in units if u != "dev_P1-10_day8" for p in R["mono12"][u]]
        v4, v57 = np.array([v["trial4_acc"] for v in ver]), np.array([v["trials5_7_acc"] for v in ver])
        flag = v4 < 0.875                                           # pre-declared: > 1 of 8 verification trials wrong
        Q["verification_block"] = {"test_units": len(v4), "spearman_rho_vs_trials5_7": float(spearmanr(v4, v57).statistic),
                                   "auc_detect_trials5_7_below_0.90": auc(v4[v57 < 0.9], v4[v57 >= 0.9]),
                                   "units_trials5_7_below_0.90": int(np.sum(v57 < 0.9)),
                                   "rule_flag_if_more_than_1_of_8_wrong": {"sensitivity": float(np.mean(flag[v57 < 0.9])) if np.any(v57 < 0.9) else None,
                                                                           "specificity": float(np.mean(~flag[v57 >= 0.9])) if np.any(v57 >= 0.9) else None},
                                   "added_time_s_central": 8 * (TIMING["lead_s"]["central"] + 5.0 + TIMING["rest_s"]["central"])}
        qual[cfgname] = Q
    out = {"schema": "gesture-os/m11-calibration-feasibility@1",
           "provenance": {"kind": "replay of public data", "dataset": "GRABMyo v1.1.0 (CC BY 4.0)", "evidence_level": "R0/replay",
                          "evidence": "offline trial accuracy on wet-electrode static holds; truncated-hold proxy; prompt overheads ASSUMED; "
                                      "processing measured on a developer container, not the Pi; NOT E1 evidence; P2 NOT DEMONSTRATED"},
           "primary": PRIMARY, "timing_assumptions": TIMING, "quick_target_s": QUICK_TARGET_S, "processing": proc,
           "timing": timing_table(proc), "accuracy": acc, "negative_transfer": neg, "quality_estimation": qual,
           "method": __doc__, "runtime_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, indent=1, default=float))
    report(out)


def report(o):
    A, T = o["accuracy"], o["timing"]
    pk = o["primary"]
    L = ["# M11 calibration feasibility (GRABMyo; generated by `python/tools/m11_calibration_feasibility.py`)", "",
         "> Offline replay on wet-electrode static holds; **not E1 evidence**.",
         "> - **k = 1 is the preferred experimental quick-calibration condition, not a pass. P2 remains NOT DEMONSTRATED.**",
         "> - Prompt overheads are ASSUMED until the timed guided procedure (RC3) runs.",
         f"> - Processing was measured on a {o['processing']['machine']}.",
         "> - Short holds are a truncated-hold PROXY (the first H s of 5 s holds).", "",
         "## 1. Total calibration time (8 prompted classes incl. rest)", "",
         f"Central assumption: lead-in {o['timing_assumptions']['lead_s']['central']} s, rest/transition {o['timing_assumptions']['rest_s']['central']} s "
         f"per prompt, instruction {o['timing_assumptions']['instruction_s']['central']} s. The range uses the low/high ends of all three.", "",
         "| k | hold s | hold time s | processing s (measured) | total s, central (range) | label central / best / worst |", "|---:|---:|---:|---:|---|---|"]
    for r in T:
        L.append(f"| {r['k']} | {r['hold_s']:.0f} | {r['hold_time_s']:.0f} | {o['processing']['seconds_by_hold'][str(r['hold_s'])]:.2f} | "
                 f"{r['total_s_central']:.0f} ({r['total_s_range'][0]:.0f}–{r['total_s_range'][1]:.0f}) | {r['label_central']} / {r['label_best_case']} / {r['label_worst_case']} |")
    L += ["", "## 2. Accuracy after re-donning by k, family and hold length (mono12)", "",
          "Trial accuracy (majority vote over full 5 s test holds). Values are participant means, with the worst participant, the "
          "number of participants ≥ 90 %, and the pooled exact lower 95 % bound. The stale previous-session model is shown for reference.", "",
          "| unit | k | hold s | cal-only | weighted w = 0.5 | weighted w = 0.05 | M10 frozen for this k |", "|---|---:|---:|---|---|---|---|"]
    for u in ("dev_P1-10_day8", "testA_P1-10_day29", "testB_P11-20_day8", "testB_P11-20_day29"):
        L.append(f"| {u} | 0 (stale) | – | {100 * A[f'mono12|{u}|stale']['mean']:.1f} % | | | |")
        for k in KS:
            for H in HOLDS:
                cell = lambda f: (lambda v: f"{100 * v['mean']:.1f} % (min {100 * v['min']:.0f}, {v['participants_ge_0.90']}/{v['participants']} ≥ 90, LB {100 * v['pooled_cp_lower_95']:.1f})")(A[f"mono12|{u}|k={k}|H={H}|{f}"])  # noqa: E731
                L.append(f"| {u} | {k} | {H:.0f} | {cell('cal_only')} | {cell('weighted_0.5')} | {cell('weighted_0.05')} | {cell('m10_frozen')} |")
    L += ["", "## 3. Negative transfer (weighted minus cal-only, trial accuracy)", "",
          "| montage | unit | k | hold s | w = 0.5: mean diff (participants worse) | w = 0.05: mean diff (participants worse) |", "|---|---|---:|---:|---|---|"]
    for m in MONTAGES:
        for u in ("dev_P1-10_day8", "testA_P1-10_day29", "testB_P11-20_day8", "testB_P11-20_day29"):
            for k in KS:
                for H in HOLDS:
                    a5 = o["negative_transfer"][f"{m}|{u}|k={k}|H={H}|weighted_0.5-cal_only"]
                    a05 = o["negative_transfer"][f"{m}|{u}|k={k}|H={H}|weighted_0.05-cal_only"]
                    L.append(f"| {m} | {u} | {k} | {H:.0f} | {100 * a5['mean_diff']:+.1f} pp ({a5['participants_worse']}/{a5['participants']}) | "
                             f"{100 * a05['mean_diff']:+.1f} pp ({a05['participants_worse']}/{a05['participants']}) |")
    L += ["", "## 4. Can calibration quality be estimated before interaction is enabled? (mono12)", "",
          "Spearman ρ between each estimator and the true test accuracy. The AUC is for detecting a unit below 90 % (0.5 = chance). "
          "Dev = 10 units (P1–10, day 8); test = 30 units (Test A + Test B).", "",
          "| configuration | estimator | dev ρ | dev AUC | test ρ | test AUC (units < 90 %) |", "|---|---|---:|---:|---:|---|"]
    for c, Q in o["quality_estimation"].items():
        for est in ("split_half", "stale_on_calibration", "fisher_ratio", "train_margin"):
            d, t = Q[est]["dev"], Q[est]["test"]
            f = lambda v: "–" if v is None else f"{v:.2f}"  # noqa: E731
            L.append(f"| `{c}` | {est} | {f(d['spearman_rho'])} | {f(d['auc_detect_below_0.90'])} | {f(t['spearman_rho'])} | "
                     f"{f(t['auc_detect_below_0.90'])} ({t['units_below_0.90']}/{t['n_units']}) |")
    pc = f"k={pk['k']}|H={pk['hold_s']}|{pk['family']}"
    if pc in o["quality_estimation"]:
        w = o["quality_estimation"][pc]["split_half_warning_rule"]
        f = lambda v: "–" if v is None else f"{100 * v:.0f} %"  # noqa: E731
        L += ["", f"Primary warning rule (split-half accuracy, `{pc}`): threshold {w['threshold_from_dev']:.3f} chosen on dev, where "
              f"{w['dev_units_below_0.90']} of 10 units were below 90 %. On the test units: sensitivity {f(w['test_sensitivity_for_below_0.90'])} "
              f"for the {w['test_units_below_0.90']} units below 90 %, and specificity {f(w['test_specificity'])}."]
        v = o["quality_estimation"][pc]["verification_block"]
        r = v["rule_flag_if_more_than_1_of_8_wrong"]
        L += ["", f"Verification block (added after the estimators above proved uninformative): one cued 5 s trial per class after "
              f"calibration, scored by the calibrated model (`{pc}`), compared with trials 5–7. On {v['test_units']} test units: Spearman ρ "
              f"{v['spearman_rho_vs_trials5_7']:.2f}; AUC {v['auc_detect_trials5_7_below_0.90']:.2f} for the {v['units_trials5_7_below_0.90']} units below 90 %. "
              f"Rule 'flag if > 1 of 8 wrong': sensitivity {f(r['sensitivity'])}, specificity {f(r['specificity'])}. "
              f"Cost: about {v['added_time_s_central']:.0f} s more (central assumption), so calibration plus verification exceeds 60 s."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L[:60]))


if __name__ == "__main__":
    main()
