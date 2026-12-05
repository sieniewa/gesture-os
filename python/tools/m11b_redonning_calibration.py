"""M11b post-re-donning calibration analysis on GRABMyo (software research; NOT E1 evidence; P2 remains NOT DEMONSTRATED).

  python tools/m11b_redonning_calibration.py --root <GRABMyo P1-10> --heldout-root <P11-20> [--cache-dir D]
  python tools/m11b_redonning_calibration.py --report-only

Directive M11b §6: k = 1 short-hold calibration is the preferred experiment; k = 2/3 and longer holds are comparisons;
the >= 90 % post-re-donning target is retained; a point estimate of 90 % without a sufficient lower confidence bound is not
a demonstrated pass; 65 s is EXTENDED_CALIBRATION (E1a and diagnostic E1b only); <= 60 s is the proposed quick target; if
calibration quality is uncertain, stay in shadow mode.

Method. The M11 evaluation (`m11_calibration_feasibility.evaluate_unit`, unchanged: previous session = day 1, calibration on
the first H s of trials 1..k of the target day, test trials 4-7 scored by majority vote) is re-run to obtain per-participant
trial counts, which the M11 output did not store. Every GRABMyo session is a separate donning (days 1, 8, 29). No choice is
made here: the primary configuration (mono12, k = 1, H = 3 s, weighted w = 0.5) and the split-half quality estimator with
its development threshold were declared and frozen in M11. The M11 pooled counts are reproduced as a check.

Per participant: correct / 32 test trials, two-sided 95 % Clopper-Pearson interval, status DEMONSTRATED (lower bound >= 0.90),
POINT_ESTIMATE_ONLY or BELOW_TARGET (`calibration.recognition_status`), and the default-deny mode decision
(`calibration.interaction_mode_after_calibration`) using the calibration time class and the frozen split-half warning.
Design: probability of demonstrating >= 90 % per participant as a function of trials and true accuracy (exact binomial).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import binom

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing.calibration import (RECOGNITION_TARGET, calibration_class, interaction_mode_after_calibration,  # noqa: E402
                                            recognition_status)
from gesture_os.sensing.gates import clopper_pearson  # noqa: E402
from gesture_os.sensing.gates_v2 import _homogeneity  # noqa: E402

OUT = ROOT / "web/samples/m11b_redonning_calibration.json"
REPORT = ROOT / "docs/reports/m11b-redonning-calibration.md"
M11 = ROOT / "web/samples/m11_calibration_feasibility.json"
N_TEST = 32                     # 8 classes x test trials 4-7 per participant and session
CONFIGS = [("k=1|H=2.0|weighted_0.5", "k = 1, 2 s holds (short-hold)"),
           ("k=1|H=3.0|weighted_0.5", "k = 1, 3 s holds (PRIMARY, M11-frozen)"),
           ("k=1|H=5.0|weighted_0.5", "k = 1, 5 s holds (the 65 s EXTENDED_CALIBRATION case)"),
           ("k=1|H=3.0|cal_only", "k = 1, 3 s, calibration data only"),
           ("k=2|H=3.0|weighted_0.5", "k = 2, 3 s holds (comparison)"),
           ("k=3|H=3.0|weighted_0.5", "k = 3, 3 s holds (comparison)"),
           ("k=3|H=5.0|weighted_0.5", "k = 3, 5 s holds (longest comparison)")]
UNITS = {"dev_P1-10_day8": "development: P1-10, day 8", "testA_P1-10_day29": "test A: P1-10, day 29",
         "testB_P11-20_day8": "test B: P11-20, day 8 (held-out)", "testB_P11-20_day29": "test B: P11-20, day 29 (held-out)"}
PRIMARY = "k=1|H=3.0|weighted_0.5"
TRUE_ACC = (0.93, 0.95, 0.97, 0.99)
DESIGN_N = (32, 36, 48, 64, 80, 96, 128, 160)


def min_successes(n: int, target: float = RECOGNITION_TARGET, conf: float = 0.95) -> int | None:
    """Smallest k whose Clopper-Pearson lower bound (k of n) is >= target; None if even n of n is not enough.
    The lower bound increases with k, so a binary search suffices."""
    if clopper_pearson(n, n, conf)[0] < target:
        return None
    lo, hi = 0, n
    while lo < hi:
        mid = (lo + hi) // 2
        if clopper_pearson(mid, n, conf)[0] >= target:
            hi = mid
        else:
            lo = mid + 1
    return lo


def p_demonstrate(n: int, p_true: float, target: float = RECOGNITION_TARGET, conf: float = 0.95) -> float:
    """Exact probability that n trials at true accuracy p give a Clopper-Pearson lower bound >= target."""
    k = min_successes(n, target, conf)
    return 0.0 if k is None else float(binom.sf(k - 1, n, p_true))


def n_for_power(p_true: float, power: float = 0.8, n_max: int = 5000) -> int | None:
    """First n at which the probability of demonstrating reaches `power` (the probability is saw-toothed in n)."""
    for n in range(1, n_max + 1):
        if p_demonstrate(n, p_true) >= power:
            return n
    return None


def analyse(R: dict, m11: dict) -> dict:
    timing = {(t["k"], t["hold_s"]): t for t in m11["timing"]}
    thr = m11["quality_estimation"]["k=1|H=3.0|weighted_0.5"]["split_half_warning_rule"]["threshold_from_dev"]
    out, checks = {}, []
    for c, label in CONFIGS:
        k, H = int(c.split("|")[0][2:]), float(c.split("|")[1][2:])
        t = timing[(k, H)]
        tcls = {"central": calibration_class(t["total_s_central"]), "best": calibration_class(t["total_s_range"][0]),
                "worst": calibration_class(t["total_s_range"][1])}
        for u in UNITS:
            per, rows = {}, []
            for p, r in R[u].items():
                cfg = r["configs"][c]
                corr = int(round(cfg["test_trial_acc"] * N_TEST))
                st = recognition_status(corr, N_TEST)
                sh = (cfg.get("estimators") or {}).get("split_half")
                warn = None if (sh is None or c != PRIMARY) else bool(sh < thr)   # threshold frozen for the primary only
                mode = interaction_mode_after_calibration(st, t["total_s_central"], warn)
                per[str(p)] = {"correct": corr, "trials": N_TEST, "ci": st["ci"], "status": st["status"],
                               "trials_needed_given_failures": st["trials_needed_given_failures"], "split_half": sh,
                               "quality_warning": warn, "mode": mode["mode"], "mode_reasons": mode["reasons"]}
                rows.append((corr, N_TEST))
            K, N = sum(a for a, _ in rows), sum(b for _, b in rows)
            lo, hi = clopper_pearson(K, N)
            stc = [v["status"] for v in per.values()]
            ref = m11["accuracy"].get(f"mono12|{u}|{c}")
            if ref is not None:
                checks.append({"key": f"{u}|{c}", "m11_pooled_correct": ref["pooled_correct"], "here": K, "match": ref["pooled_correct"] == K})
            out[f"{u}|{c}"] = {"unit": u, "config": c, "label": label, "calibration_s_central": t["total_s_central"],
                               "calibration_s_range": t["total_s_range"], "calibration_class": tcls,
                               "participants": per, "n_demonstrated": stc.count("DEMONSTRATED"),
                               "n_point_estimate_only": stc.count("POINT_ESTIMATE_ONLY"), "n_below_target": stc.count("BELOW_TARGET"),
                               "n_point_ge_target": sum(v["correct"] / v["trials"] >= RECOGNITION_TARGET for v in per.values()),
                               "n_eligible": sum(v["mode"] != "shadow" for v in per.values()),
                               "pooled": {"correct": K, "trials": N, "value": K / N, "ci": [lo, hi],
                                          "status": recognition_status(K, N)["status"],
                                          "heterogeneity": _homogeneity(rows),
                                          "note": "pooled over participants: assumes a common accuracy, which the heterogeneity test checks; "
                                                  "the target applies per participant"}}
    design = {"target": RECOGNITION_TARGET, "confidence": 0.95, "sidedness": "two-sided Clopper-Pearson",
              "min_trials_zero_errors": recognition_status(0, 0)["trials_needed_given_failures"],
              "p_demonstrate": {str(pt): {str(n): p_demonstrate(n, pt) for n in DESIGN_N} for pt in TRUE_ACC},
              "n_for_80pct_power": {str(pt): n_for_power(pt) for pt in TRUE_ACC},
              "n_for_80pct_all_10": {str(pt): n_for_power(pt, 0.8 ** 0.1) for pt in TRUE_ACC}}
    prim = [r for r in out.values() if r["config"] == PRIMARY]
    pv = [v for r in prim for v in r["participants"].values()]
    summary = {"primary_participant_sessions": len(pv),
               "status_counts": {s: sum(v["status"] == s for v in pv) for s in ("DEMONSTRATED", "POINT_ESTIMATE_ONLY", "BELOW_TARGET")},
               "quality_warnings": sum(bool(v["quality_warning"]) for v in pv),
               "shadow": sum(v["mode"] == "shadow" for v in pv),
               "any_config_demonstrated": sum(r["n_demonstrated"] for r in out.values())}
    return {"results": out, "m11_reproduction": checks, "split_half_threshold": thr, "design": design, "summary": summary}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root"); ap.add_argument("--heldout-root"); ap.add_argument("--cache-dir")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    if a.report_only:
        report(json.loads(OUT.read_text())); return
    import m11_calibration_feasibility as C
    t0 = time.time()
    cd = Path(a.cache_dir) if a.cache_dir else None
    F1 = C.extract(Path(a.root), range(1, 11), cd / "m10_feats_p1_10.npz" if cd else None)
    F2 = C.extract(Path(a.heldout_root), range(11, 21), cd / "m10_feats_p11_20.npz" if cd else None)
    units = {"dev_P1-10_day8": (F1, range(1, 11), 2), "testA_P1-10_day29": (F1, range(1, 11), 3),
             "testB_P11-20_day8": (F2, range(11, 21), 2), "testB_P11-20_day29": (F2, range(11, 21), 3)}
    R = {u: {p: C.evaluate_unit(F, p, s, "mono12") for p in ps} for u, (F, ps, s) in units.items()}
    m11 = json.loads(M11.read_text())
    A = analyse(R, m11)
    o = {"schema": "gesture-os/m11b-redonning-calibration@1",
         "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "provenance": {"kind": "replay", "dataset": "GRABMyo v1.1.0 (PhysioNet, CC BY 4.0)", "evidence_level": "R2-signal replay",
                        "evidence": "software research on wet-electrode GRABMyo recordings; NOT E1 evidence; P2 NOT DEMONSTRATED"},
         "method": {"evaluation": "m11_calibration_feasibility.evaluate_unit (unchanged)", "test_trials_per_participant": N_TEST,
                    "primary": "mono12 k=1 H=3.0 weighted_0.5 (frozen in M11)",
                    "quality_estimator": "split-half accuracy; warning below the M11 development threshold",
                    "timing": "M11 calibration totals (central ASSUMED prompt overheads + container-measured processing)"},
         **A, "runtime_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(o, indent=1) + "\n")
    report(o)
    print(f"done {o['runtime_s']} s; M11 reproduction {sum(c['match'] for c in A['m11_reproduction'])}/{len(A['m11_reproduction'])}")


def report(o):
    pct = lambda v: f"{100 * v:.1f}"  # noqa: E731
    L = ["# M11b post-re-donning calibration: lower-bound analysis (GRABMyo replay; generated by `python/tools/m11b_redonning_calibration.py`)", "",
         "> **Software research, not E1 evidence. P2 remains NOT DEMONSTRATED.** Wet-electrode GRABMyo recordings, experimenter "
         "placement, seated static holds; truncated-hold proxy for short prompts (M11). Every session is a separate donning.", "",
         f"Rule (directive M11b §6): a participant DEMONSTRATES ≥ {RECOGNITION_TARGET:.0%} only when the two-sided 95 % Clopper-Pearson "
         "lower bound is ≥ 90 %. A point estimate ≥ 90 % with a lower bound below it is POINT_ESTIMATE_ONLY, which is not a pass. "
         "Mode: shadow unless recognition is DEMONSTRATED, the calibration time is QUICK or EXTENDED_CALIBRATION, and the frozen "
         f"split-half check (M11 development threshold {o['split_half_threshold']:.3f}) gives no warning.", "",
         f"M11 pooled counts reproduced: {sum(c['match'] for c in o['m11_reproduction'])}/{len(o['m11_reproduction'])}.", "",
         "## Per configuration and donning", "",
         "| unit | configuration | calibration s (class: central, best / worst) | participants: DEMONSTRATED / point ≥ 90 % only / below | eligible (not shadow) | min participant | pooled (95 % CI) | heterogeneity p |",
         "|---|---|---|---|---:|---:|---|---:|"]
    for key, r in o["results"].items():
        per = r["participants"].values()
        mn = min(v["correct"] / v["trials"] for v in per)
        het = r["pooled"]["heterogeneity"]
        cls = r["calibration_class"]
        L.append(f"| {UNITS[r['unit']]} | {r['label']} | {r['calibration_s_central']:.0f} ({cls['central']}; {cls['best']} / {cls['worst']}) | "
                 f"{r['n_demonstrated']} / {r['n_point_estimate_only']} / {r['n_below_target']} | {r['n_eligible']} | {pct(mn)} % | "
                 f"{pct(r['pooled']['value'])} % ({pct(r['pooled']['ci'][0])}–{pct(r['pooled']['ci'][1])}) | "
                 f"{'–' if het is None else f'{het['p']:.3g}'} |")
    prim = [r for r in o["results"].values() if r["config"] == "k=1|H=3.0|weighted_0.5"]
    L += ["", "## Primary configuration, per participant (k = 1, 3 s holds, weighted w = 0.5)", "",
          "| unit | participant | correct / 32 | 95 % CI | status | trials needed at this error count | split-half | mode |", "|---|---|---|---|---|---:|---:|---|"]
    for r in prim:
        for p, v in r["participants"].items():
            L.append(f"| {UNITS[r['unit']]} | P{p} | {v['correct']} | {pct(v['ci'][0])}–{pct(v['ci'][1])} % | {v['status']} | "
                     f"{v['trials_needed_given_failures']} | {'–' if v['split_half'] is None else f'{v['split_half']:.2f}'} | {v['mode']} |")
    d = o["design"]
    L += ["", "## What an E1 P2 design needs", "",
          f"- With 32 test trials a participant cannot demonstrate ≥ 90 % even with zero errors (32/32 gives a lower bound of "
          f"{pct(clopper_pearson(32, 32)[0])} %). The minimum is **{d['min_trials_zero_errors']} error-free trials**.",
          "- Probability that one participant demonstrates ≥ 90 % (exact binomial, two-sided 95 % Clopper-Pearson):", "",
          "| true accuracy | " + " | ".join(f"n = {n}" for n in DESIGN_N) + " | smallest n: 80 % per participant | smallest n: 80 % that all 10 demonstrate |",
          "|---|" + "---:|" * (len(DESIGN_N) + 2)]
    for pt, row in d["p_demonstrate"].items():
        L.append(f"| {float(pt):.0%} | " + " | ".join(f"{100 * row[str(n)]:.0f} %" for n in DESIGN_N)
                 + f" | {d['n_for_80pct_power'][pt]} | {d['n_for_80pct_all_10'][pt]} |")
    L += ["", "The probability is not monotone in n (discrete binomial counts); the 'smallest n' columns give the first n that reaches it."]
    S = o["summary"]
    sc = S["status_counts"]
    L += ["", f"- The per-participant requirement is demanding. At a true 95 % accuracy, {d['n_for_80pct_power']['0.95']} post-re-donning trials "
          f"give one participant an 80 % chance of demonstrating; for an 80 % chance that all 10 participants demonstrate, "
          f"{d['n_for_80pct_all_10']['0.95']} each are needed. The E1 statistical plan registers the minimum trial count "
          "(research/m11b/e1_statistical_plan.json, P2).", "",
          "## Reading", "",
          f"- Participant-sessions that DEMONSTRATE ≥ 90 %, over all configurations: {S['any_config_demonstrated']}. With 32 trials none can.",
          f"- Primary configuration, {S['primary_participant_sessions']} participant-sessions: {sc['POINT_ESTIMATE_ONLY']} POINT_ESTIMATE_ONLY, "
          f"{sc['BELOW_TARGET']} BELOW_TARGET; {S['quality_warnings']} split-half quality warnings; {S['shadow']} stay in shadow mode.",
          "- Point estimates ≥ 90 % are reported for information only; they never enable anything.",
          "- Unit-configurations where every participant's point estimate is ≥ 90 %: "
          + ("; ".join(f"{UNITS[r['unit']]}, {r['label']} ({r['calibration_s_central']:.0f} s, {r['calibration_class']['central']})"
                       for r in o["results"].values() if r["n_point_ge_target"] == len(r["participants"])) or "none") + ".",
          "- Within the approved time classes (QUICK or EXTENDED_CALIBRATION at central timing), the highest pooled accuracy per unit: "
          + "; ".join(f"{UNITS[u]}: {best['label']} {pct(best['pooled']['value'])} % (lower bound {pct(best['pooled']['ci'][0])} %)"
                      for u in UNITS for best in [max((r for r in o["results"].values() if r["unit"] == u
                                                       and r["calibration_class"]["central"] != "NOT_APPROVED"), key=lambda r: r["pooled"]["value"])]) + ".", ""]
    REPORT.write_text("\n".join(L))


if __name__ == "__main__":
    main()
