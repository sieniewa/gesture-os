"""M11 calibrated unknown-gesture and rest rejection on GRABMyo (software research; NOT E1 evidence).

  python tools/m11_rejection_study.py --root <GRABMyo P1-10> --heldout-root <P11-20> --nonvocab-root <dir> [--cache-dir D]

--nonvocab-root holds gestures 2, 5, 7, 13, 14, trials 4-7, sessions 2 and 3.

Features and decoder are those of the M11 activation study: 12 monopolar channels, causal filter, 200 ms / 50 ms, TD features,
CalLDA, the first 0.5 s of every trial dropped (steady-state windows).

Calibration: day 8 (session 2) runs 1-3. Thresholds come from out-of-fold scores (sensing/rejection.py, leave one run out),
calibrated to a NOMINAL known-gesture FRR alpha in {0.01, 0.05, 0.10}. alpha = 0.05 with rule "both" is the primary
configuration, declared before any evaluation. Reference rules:
  * the M10 in-sample open-set threshold: the (1 - alpha)-quantile of the training windows' own distances;
  * the M10 frozen fixed posterior 0.9.
Rest-energy gate: tau_e = q-quantile of the calibration rest windows' energy, q in {0.90, 0.95, 0.99}.

Evaluation:
  same_day         day 8 runs 4-7 (8 known classes) + non-vocabulary trials 4-7 of day 8
  redonned_stale   day 29 runs 4-7 + non-vocabulary trials of day 29; day-8 model, thresholds and rest gate
  redonned_k1      the same day-29 data. Model = weighted fit (day 8 w = 0.5 + day-29 trial 1, w = 1). Posterior and distance
                   thresholds are transferred from day 8 (one day-29 trial cannot be cross-validated). The rest gate is
                   either stale (day 8) or recalibrated from the day-29 trial-1 rest prompt.
Participants 1-10 (development) and 11-20 (held-out) are reported separately. Nothing is selected from these results.

Metrics:
  * realized FRR: known non-rest windows rejected (compare with nominal alpha), pooled and per participant;
  * accepted-window error: accepted known windows given a wrong label;
  * non-vocabulary false accept: non-vocabulary windows accepted as any non-rest label (hand 2, 5, 7 vs arm 13, 14);
  * command-capable non-vocabulary trials: >= 5 consecutive accepted windows of one command label, i.e. a command would be
    issued if the system were ARMED;
  * rest: rest windows labelled as a non-rest gesture, with and without the gate, and known gesture windows lost to the gate.
"""
from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m8_grabmyo_baseline import GESTURES  # noqa: E402
from m11_activation_study import trial_features, K1_OLD_WEIGHT, NV_HAND, NV_ARM, NV_NAMES  # noqa: E402
from m10_interaction_replay import ACTIONS  # noqa: E402
from gesture_os.sensing import rejection as RJ  # noqa: E402

ALPHAS = (0.01, 0.05, 0.10)
QS = (0.90, 0.95, 0.99)
PRIMARY = {"alpha": 0.05, "rule": "both"}
N_CH = 12
COMMAND_LABELS = set(ACTIONS) | {"hand_close", "hand_open"}
OUT = ROOT / "web/samples/m11_rejection_study.json"
REPORT = ROOT / "docs/reports/m11-rejection-study.md"


def features(root, nv_root, p, cache: Path | None) -> dict:
    if cache and cache.exists():
        return np.load(cache, allow_pickle=True).item()
    F = {}
    for s in (2, 3):
        for g in GESTURES:
            for t in range(1, 8):
                F[(s, g, t)] = trial_features(root, s, p, g, t).astype(np.float32)
        for g in NV_HAND + NV_ARM:
            for t in (4, 5, 6, 7):
                F[(s, g, t)] = trial_features(nv_root, s, p, g, t).astype(np.float32)
    if cache:
        np.save(cache, np.array(F, dtype=object))
    return F


def stack(F, keys):
    X = np.concatenate([F[k] for k in keys]).astype(float)
    y = np.concatenate([[GESTURES.get(k[1], f"nv_{NV_NAMES.get(k[1])}")] * len(F[k]) for k in keys])
    trial = np.concatenate([[i] * len(F[k]) for i, k in enumerate(keys)])
    return X, y, trial


def max_consecutive_command(lab: np.ndarray) -> tuple[int, object]:
    best, who, run, prev = 0, None, 0, None
    for v in lab:
        run = run + 1 if (v == prev and v in COMMAND_LABELS) else (1 if v in COMMAND_LABELS else 0)
        prev = v
        if run > best:
            best, who = run, v
    return best, who


def evaluate_participant(F) -> dict:
    cal_keys = [(2, g, t) for g in GESTURES for t in (1, 2, 3)]
    Xc, yc, gc = stack(F, cal_keys)
    runs = np.array([k[2] for k in cal_keys for _ in range(len(F[k]))])
    oof = RJ.out_of_fold_scores(Xc, yc, runs)
    model, osm = RJ.fit(Xc, yc)
    in_sample_d = osm.distance(Xc[yc != "rest"])
    rules = {}
    for a in ALPHAS:
        cal = RJ.calibrate(oof, yc, a)
        for r in ("posterior", "distance", "both"):
            rules[f"{r}|alpha={a}"] = cal[r]
        rules[f"m10_in_sample_distance|alpha={a}"] = {"max_distance": float(np.quantile(in_sample_d, 1 - a))}
    rules["m10_fixed_posterior_0.9"] = {"min_posterior": 0.9}
    rules["none"] = {}
    rest_e = RJ.rest_energy(Xc[yc == "rest"], N_CH)
    gates_day8 = {q: float(np.quantile(rest_e, q)) for q in QS}
    # day-29 k = 1 model and a recalibrated rest gate from the day-29 trial-1 rest prompt
    X1, y1, _ = stack(F, [(3, g, 1) for g in GESTURES])
    model_k1 = RJ.CalLDA().fit(np.concatenate([Xc, X1]), np.concatenate([yc, y1]),
                               np.concatenate([np.full(len(Xc), K1_OLD_WEIGHT), np.ones(len(X1))]))
    osm_k1 = RJ.OpenSetModel().fit(np.concatenate([Xc, X1]), np.concatenate([yc, y1]))
    gates_day29 = {q: float(np.quantile(RJ.rest_energy(X1[y1 == "rest"], N_CH), q)) for q in QS}
    out = {"oof_vs_in_sample": {"oof_distance_median_known": float(np.median(oof["distance"][yc != "rest"])),
                                "in_sample_distance_median_known": float(np.median(in_sample_d))}, "conditions": {}}
    for cond, sess, (m, o) in (("same_day", 2, (model, osm)), ("redonned_stale", 3, (model, osm)), ("redonned_k1", 3, (model_k1, osm_k1))):
        Xk, yk, _ = stack(F, [(sess, g, t) for g in GESTURES for t in (4, 5, 6, 7)])
        nv_keys = [(sess, g, t) for g in NV_HAND + NV_ARM for t in (4, 5, 6, 7)]
        Xn, yn, tn = stack(F, nv_keys)
        sk, sn = RJ.scores(m, o, Xk), RJ.scores(m, o, Xn)
        ek, en = RJ.rest_energy(Xk, N_CH), RJ.rest_energy(Xn, N_CH)
        C = {"rules": {}, "rest_gate": {}}
        known = yk != "rest"
        arm = np.isin(np.arange(len(nv_keys)), [i for i, k in enumerate(nv_keys) if k[1] in NV_ARM])
        for name, rule in rules.items():
            lk, ln = RJ.apply(sk, rule), RJ.apply(sn, rule)
            acc_k = known & (lk != "reject")
            nv_acc = (ln != "reject") & (ln != "rest")
            trials_cmd = []
            for i in range(len(nv_keys)):
                run, who = max_consecutive_command(ln[tn == i])
                trials_cmd.append(run >= 5)
            trials_cmd = np.array(trials_cmd)
            C["rules"][name] = {"known_windows": int(known.sum()), "rejected_known": int((known & (lk == "reject")).sum()),
                                "accepted_known": int(acc_k.sum()), "accepted_known_wrong": int((acc_k & (lk != yk)).sum()),
                                "nonvocab_windows": int(len(ln)), "nonvocab_accepted": int(nv_acc.sum()),
                                "nonvocab_hand_windows": int(np.sum(~arm[tn])), "nonvocab_hand_accepted": int((nv_acc & ~arm[tn]).sum()),
                                "nonvocab_arm_windows": int(np.sum(arm[tn])), "nonvocab_arm_accepted": int((nv_acc & arm[tn]).sum()),
                                "nonvocab_trials": len(nv_keys), "nonvocab_trials_command_capable": int(trials_cmd.sum()),
                                "nonvocab_arm_trials_command_capable": int(trials_cmd[arm].sum()),
                                "rest_windows": int((yk == "rest").sum()),
                                "rest_labelled_gesture": int(((yk == "rest") & (lk != "rest") & (lk != "reject")).sum())}
        lk = RJ.apply(sk, rules[f"{PRIMARY['rule']}|alpha={PRIMARY['alpha']}"])
        for gname, gates in (("day8", gates_day8), ("day29_trial1", gates_day29)):
            if cond == "same_day" and gname == "day29_trial1":
                continue
            for q, tau in gates.items():
                gk = ek < tau
                lg = np.where(gk, "rest", lk)
                C["rest_gate"][f"{gname}|q={q}"] = {
                    "threshold": tau, "rest_windows": int((yk == "rest").sum()), "rest_caught": int((gk & (yk == "rest")).sum()),
                    "rest_labelled_gesture_without_gate": int(((yk == "rest") & (lk != "rest") & (lk != "reject")).sum()),
                    "rest_labelled_gesture_with_gate": int(((yk == "rest") & (lg != "rest") & (lg != "reject")).sum()),
                    "known_windows": int(known.sum()), "known_lost_to_gate": int((known & gk & (lk != "reject")).sum()),
                    "nonvocab_gated": int((en < tau).sum()), "nonvocab_windows": int(len(en))}
        out["conditions"][cond] = C
    return out


def agg(parts: dict) -> dict:
    """Pool counts over participants; also per-participant realized FRR range."""
    res = {}
    conds = next(iter(parts.values()))["conditions"]
    for cond in conds:
        R = {"rules": {}, "rest_gate": {}}
        for name in conds[cond]["rules"]:
            rows = [p["conditions"][cond]["rules"][name] for p in parts.values()]
            S = {k: sum(r[k] for r in rows) for k in rows[0]}
            frr = [r["rejected_known"] / r["known_windows"] for r in rows]
            R["rules"][name] = {**S, "realized_frr": S["rejected_known"] / S["known_windows"], "realized_frr_min_participant": min(frr),
                                "realized_frr_max_participant": max(frr),
                                "accepted_known_error": S["accepted_known_wrong"] / max(S["accepted_known"], 1),
                                "nonvocab_false_accept": S["nonvocab_accepted"] / S["nonvocab_windows"],
                                "nonvocab_hand_false_accept": S["nonvocab_hand_accepted"] / S["nonvocab_hand_windows"],
                                "nonvocab_arm_false_accept": S["nonvocab_arm_accepted"] / S["nonvocab_arm_windows"],
                                "nonvocab_trials_command_capable_fraction": S["nonvocab_trials_command_capable"] / S["nonvocab_trials"],
                                "rest_labelled_gesture_fraction": S["rest_labelled_gesture"] / S["rest_windows"]}
        for name in conds[cond]["rest_gate"]:
            rows = [p["conditions"][cond]["rest_gate"][name] for p in parts.values()]
            S = {k: sum(r[k] for r in rows) for k in rows[0] if k != "threshold"}
            R["rest_gate"][name] = {**S, "rest_caught_fraction": S["rest_caught"] / S["rest_windows"],
                                    "rest_labelled_gesture_without_gate_fraction": S["rest_labelled_gesture_without_gate"] / S["rest_windows"],
                                    "rest_labelled_gesture_with_gate_fraction": S["rest_labelled_gesture_with_gate"] / S["rest_windows"],
                                    "known_lost_to_gate_fraction": S["known_lost_to_gate"] / S["known_windows"],
                                    "nonvocab_gated_fraction": S["nonvocab_gated"] / S["nonvocab_windows"]}
        res[cond] = R
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--heldout-root", required=True); ap.add_argument("--nonvocab-root", required=True)
    ap.add_argument("--cache-dir")
    a = ap.parse_args()
    t0 = time.time()
    cd = Path(a.cache_dir) if a.cache_dir else None
    if cd:
        cd.mkdir(parents=True, exist_ok=True)
    groups = {}
    for gname, root, ps in (("dev_P1-10", a.root, range(1, 11)), ("heldout_P11-20", a.heldout_root, range(11, 21))):
        parts = {p: evaluate_participant(features(Path(root), Path(a.nonvocab_root), p, cd / f"m11_rej_p{p}.npy" if cd else None)) for p in ps}
        groups[gname] = {"pooled": agg(parts), "per_participant_frr_primary": {
            f"P{p}": {c: v["conditions"][c]["rules"][f"{PRIMARY['rule']}|alpha={PRIMARY['alpha']}"]["rejected_known"]
                      / v["conditions"][c]["rules"][f"{PRIMARY['rule']}|alpha={PRIMARY['alpha']}"]["known_windows"] for c in v["conditions"]}
            for p, v in parts.items()},
            "oof_vs_in_sample": {f"P{p}": v["oof_vs_in_sample"] for p, v in parts.items()}}
        print(gname, f"{time.time() - t0:.0f}s", flush=True)
    out = {"schema": "gesture-os/m11-rejection-study@1", "provenance": {"kind": "replay of public data", "dataset": "GRABMyo v1.1.0 (CC BY 4.0)",
           "evidence_level": "R0/replay", "evidence": "window-level rejection on steady-state static holds; NOT E1 evidence; nominal rates are "
           "calibrated on one session's calibration runs and say nothing guaranteed about use"},
           "primary": PRIMARY, "alphas": ALPHAS, "rest_gate_q": QS, "method": __doc__, "groups": groups, "runtime_s": round(time.time() - t0, 1)}
    OUT.write_text(json.dumps(out, indent=1, default=float))
    report(out)


def report(o):
    L = ["# M11 calibrated unknown-gesture and rest rejection (GRABMyo; generated by `python/tools/m11_rejection_study.py`)", "",
         "> Window-level replay on steady-state static holds (wet electrodes, seated); **not E1 evidence**. Each threshold is "
         "calibrated to a nominal known-gesture false-rejection rate (FRR) from leave-one-run-out scores on the day-8 calibration "
         "runs. The tables show how the realized rates move on later runs, on another day, and for other participants. "
         f"Primary configuration (declared before evaluation): rule `{o['primary']['rule']}`, α = {o['primary']['alpha']}.", ""]
    for g, G in o["groups"].items():
        L += [f"## {g}", "", "| rule | condition | nominal FRR | realized FRR (participant range) | accepted known windows wrong | non-vocab windows accepted (hand / arm) | non-vocab trials that could issue a command | rest windows labelled a gesture |",
              "|---|---|---:|---|---:|---|---:|---:|"]
        for cond, C in G["pooled"].items():
            for name, r in C["rules"].items():
                if not (name.startswith("both|") or name.startswith("m10_") or name == "none" or name == "distance|alpha=0.05" or name == "posterior|alpha=0.05"):
                    continue
                nom = name.split("alpha=")[1] if "alpha=" in name else "–"
                L.append(f"| `{name}` | {cond} | {nom} | {100 * r['realized_frr']:.1f} % ({100 * r['realized_frr_min_participant']:.0f}–"
                         f"{100 * r['realized_frr_max_participant']:.0f} %) | {100 * r['accepted_known_error']:.1f} % | "
                         f"{100 * r['nonvocab_false_accept']:.0f} % ({100 * r['nonvocab_hand_false_accept']:.0f} / {100 * r['nonvocab_arm_false_accept']:.0f} %) | "
                         f"{100 * r['nonvocab_trials_command_capable_fraction']:.0f} % | {100 * r['rest_labelled_gesture_fraction']:.2f} % |")
        L += ["", f"Rest-energy gate on top of the primary rule ({g}):", "",
              "| gate calibration | condition | nominal rest caught | realized rest caught | rest → gesture without / with gate | known windows lost to the gate | non-vocab windows gated |",
              "|---|---|---:|---:|---|---:|---:|"]
        for cond, C in G["pooled"].items():
            for name, r in C["rest_gate"].items():
                L.append(f"| `{name}` | {cond} | {name.split('q=')[1]} | {100 * r['rest_caught_fraction']:.0f} % | "
                         f"{100 * r['rest_labelled_gesture_without_gate_fraction']:.2f} % / {100 * r['rest_labelled_gesture_with_gate_fraction']:.2f} % | "
                         f"{100 * r['known_lost_to_gate_fraction']:.1f} % | {100 * r['nonvocab_gated_fraction']:.0f} % |")
        L.append("")
    L += ["Definitions: windows are 200 ms with a 50 ms hop, and the first 0.5 s of each trial is dropped. The realized FRR counts known "
          "non-rest windows that were rejected. *Could issue a command* means ≥ 5 consecutive accepted windows of one command label "
          "(the M10 confirmation length). Rejection of rest windows is harmless, so rest is excluded from the FRR."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
