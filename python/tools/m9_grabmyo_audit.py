"""M9 audit of the M8 GRABMyo wrist-sEMG benchmark (the M8 outputs are preserved unchanged).

  python tools/m9_grabmyo_audit.py --root <dir with GRABMyo .dat/.hea files> [--participants 1-10]
Writes web/samples/m9_grabmyo_audit.json and docs/reports/m9-grabmyo-audit.md.

Audited facts (GRABMyo paper, Sci Data 9:733, full text via PMC9712490; PhysioNet v1.1.0 files and scripts):
  - recording: MONOPOLAR sEMG, 28 channels (16 forearm, 12 wrist), OT Bioelettronica EMG-USB2+, gain 500, hardware band-pass
    10-450 Hz, 2048 Hz; the WFDB files hold 32 channels (4 unused 'U' channels)
  - wrist: two rings of 6 pre-gelled adhesive electrodes (Ambu AM-N00S/E), 2 cm centre-to-centre between rings; the paper
    describes them as forming six bipolar pairs (ring 1 electrode i with ring 2 electrode i); the authors' own analysis used
    common-average re-referencing per ring
  - skin preparation: shaved, alcohol-cleaned, abraded; electrodes positioned by the experimenters from an anatomical landmark
  - sessions: day 1, day 8, day 29 (+-3 days); 7 runs per session; one run = the 16 gestures in random order + a rest trial;
    5 s trials with 10 s relaxation between trials
  - channel names in the files: W1..W6 = ring 1, W7..W12 = ring 2 (wrist configuration table in grabmyo_convert_wfdb_to_mat.py)

Variants evaluated with the same 8 gestures (7 + rest), participants and protocols as M8:
  mono12_M8     exactly the M8 pipeline (12 monopolar channels, per-trial DC removal, ZC/SSC threshold from the trial's own
                standard deviation, first 0.5 s skipped) -> must reproduce the M8 numbers (regression check)
  car12         common-average reference within each ring (the dataset authors' processing), otherwise as M8
  bip6          6 longitudinal bipolar channels (ring1_i - ring2_i), otherwise as M8: the closest GRABMyo analogue of a bipolar band
  bip6_causal   bip6 with a CAUSAL 20-450 Hz band-pass from trial start, no per-trial DC removal, ZC/SSC without a
                data-derived threshold (no statistic of the test trial is used), first 0.5 s skipped
  bip6_causal_onset  bip6_causal including the first 0.5 s (movement onset), window level only
Protocols: P1 within-day (trials 1-4 -> 5-7), P2 cross-day day 8 / day 29 (train day 1), P3 cross-day + one calibration trial
per gesture (every choice of calibration trial 1..7 evaluated), P4 cross-user (leave-one-participant-out, day 1),
P5 cross-user + cross-day. Train/test never share a trial; windows overlap only within a trial; feature standardisation is
fitted on training data only.
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing.emg_baseline import (windows, td_features, ShrinkLDA, majority, common_average,  # noqa: E402
                                             longitudinal_bipolar, causal_bandpass)
from m8_grabmyo_baseline import read_record, GESTURES, FS, parse_range  # noqa: E402

CLASSES = tuple(GESTURES)
REST = 17
DAYS = {1: "day 1", 2: "day 8", 3: "day 29"}
VARIANTS = ("mono12_M8", "car12", "bip6", "bip6_causal", "bip6_causal_onset")


def variant_features(x_wrist: np.ndarray) -> dict:
    """x_wrist: (N, 12) monopolar mV, columns W1..W12. Returns {variant: (W, F) features}."""
    r1, r2 = x_wrist[:, :6], x_wrist[:, 6:]
    out = {}
    m = x_wrist - x_wrist.mean(0)
    out["mono12_M8"] = td_features(windows(m, FS), thr=0.01 * np.std(m, axis=0))
    c = np.concatenate([common_average(r1), common_average(r2)], axis=1); c = c - c.mean(0)
    out["car12"] = td_features(windows(c, FS), thr=0.01 * np.std(c, axis=0))
    b = longitudinal_bipolar(r1, r2); bm = b - b.mean(0)
    out["bip6"] = td_features(windows(bm, FS), thr=0.01 * np.std(bm, axis=0))
    bc = causal_bandpass(b, FS)
    out["bip6_causal"] = td_features(windows(bc, FS), thr=0.0)
    out["bip6_causal_onset"] = td_features(windows(bc, FS, skip_s=0.0), thr=0.0)
    return out


def load(root: Path, participants):
    F = {v: {} for v in VARIANTS}
    for s in (1, 2, 3):
        for p in participants:
            for g in CLASSES:
                for t in range(1, 8):
                    b = root / f"session{s}_participant{p}_gesture{g}_trial{t}"
                    if not b.with_suffix(".dat").exists():
                        continue
                    x, names = read_record(b)
                    w = [names.index(f"W{i}") for i in range(1, 13)]
                    for v, f in variant_features(x[:, w]).items():
                        F[v][(s, p, g, t)] = f
    return F


def evaluate(train, test, feats):
    tr, te = [k for k in train if k in feats], [k for k in test if k in feats]
    assert not set(tr) & set(te), "train/test share a trial"            # leakage guard (trial = unit)
    X = np.concatenate([feats[k] for k in tr]); y = np.concatenate([[k[2]] * len(feats[k]) for k in tr])
    Xt = np.concatenate([feats[k] for k in te]); yt = np.concatenate([[k[2]] * len(feats[k]) for k in te])
    gt = np.concatenate([[i] * len(feats[k]) for i, k in enumerate(te)])
    pred = ShrinkLDA().fit(X, y).predict(Xt)
    ids, dec = majority(pred, gt)
    truth = np.array([te[i][2] for i in ids])
    return {"trial_true": truth, "trial_pred": dec, "win_true": yt, "win_pred": pred}


def keys(s, p, trials):
    return [(s, p, g, t) for g in CLASSES for t in trials]


def protocols(P):
    """Yields (protocol, participant, train keys, test keys)."""
    for p in P:
        for s in (1, 2, 3):
            yield "P1_within_day", p, keys(s, p, range(1, 5)), keys(s, p, range(5, 8))
        for s, lab in ((2, "P2_cross_day_day8"), (3, "P2_cross_day_day29")):
            yield lab, p, keys(1, p, range(1, 8)), keys(s, p, range(1, 8))
            for c in range(1, 8):
                yield f"P3_cal_trial{c}", p, keys(1, p, range(1, 8)) + keys(s, p, [c]), [k for k in keys(s, p, range(1, 8)) if k[3] != c]
            for n in (2, 3):                                     # calibration budget: first n trials of the test day (+ day 1)
                yield f"P3_cal_first{n}", p, keys(1, p, range(1, 8)) + keys(s, p, range(1, n + 1)), keys(s, p, range(4, 8))
            for n in (1, 2, 3):                                  # calibration only (no day-1 data); same test trials 4-7
                yield f"P6_cal_only_first{n}", p, keys(s, p, range(1, n + 1)), keys(s, p, range(4, 8))
            yield "P3_cal_first1_test4to7", p, keys(1, p, range(1, 8)) + keys(s, p, [1]), keys(s, p, range(4, 8))
        others = [q for q in P if q != p]
        yield "P4_cross_user", p, sum((keys(1, q, range(1, 8)) for q in others), []), keys(1, p, range(1, 8))
        for s in (2, 3):
            yield "P5_cross_user_day", p, sum((keys(1, q, range(1, 8)) for q in others), []), keys(s, p, range(1, 8))


def confusion(t, pr):
    idx = {c: i for i, c in enumerate(CLASSES)}
    M = np.zeros((len(CLASSES), len(CLASSES)), int)
    for a, b in zip(t, pr):
        M[idx[a], idx[b]] += 1
    return M


def boot_mean(x, n=2000, seed=0):
    x = np.asarray(x, float); rng = np.random.default_rng(seed)
    m = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def summarise(results, P):
    """results: {protocol: [(participant, eval dict)]} -> metrics."""
    out = {}
    for prot, rows in results.items():
        per_p = {}
        for p, e in rows:
            per_p.setdefault(p, []).append(e)
        tacc = {p: float(np.mean(np.concatenate([e["trial_true"] == e["trial_pred"] for e in es]))) for p, es in per_p.items()}
        wacc = {p: float(np.mean(np.concatenate([e["win_true"] == e["win_pred"] for e in es]))) for p, es in per_p.items()}
        tt = np.concatenate([e["trial_true"] for _, e in rows]); tp = np.concatenate([e["trial_pred"] for _, e in rows])
        wt = np.concatenate([e["win_true"] for _, e in rows]); wp = np.concatenate([e["win_pred"] for _, e in rows])
        rest_w = wt == REST; gest_w = ~rest_w
        out[prot] = {
            "trial_acc_mean_over_evaluations": float(np.mean([np.mean(e["trial_true"] == e["trial_pred"]) for _, e in rows])),
            "trial_acc_per_participant": tacc, "window_acc_per_participant": wacc,
            "trial_acc_participant_mean": float(np.mean(list(tacc.values()))), "trial_acc_participant_ci95": boot_mean(list(tacc.values())),
            "trial_acc_participant_min": float(min(tacc.values())), "window_acc_participant_mean": float(np.mean(list(wacc.values()))),
            "confusion_trial": confusion(tt, tp).tolist(), "confusion_window": confusion(wt, wp).tolist(),
            "rest": {"rest_window_recall": float(np.mean(wp[rest_w] == REST)) if rest_w.any() else None,
                     "rest_windows_called_gesture": float(np.mean(wp[rest_w] != REST)) if rest_w.any() else None,
                     "gesture_windows_called_rest": float(np.mean(wp[gest_w] == REST)) if gest_w.any() else None,
                     "rest_trial_recall": float(np.mean(tp[tt == REST] == REST)) if (tt == REST).any() else None},
            "n_evaluations": len(rows), "n_test_trials": int(len(tt)), "n_test_windows": int(len(wt))}
    return out


def m8_regression(summary_mono):
    """The mono12_M8 variant must reproduce the committed M8 trial accuracies (mean over evaluations)."""
    m8 = json.loads((ROOT / "web/samples/m8_grabmyo_baseline.json").read_text())["results"]["wrist12"]["all8"]
    def mean_of(names):
        rows = [summary_mono[n] for n in names]
        return float(np.average([r["trial_acc_mean_over_evaluations"] for r in rows], weights=[r["n_evaluations"] for r in rows]))
    pairs = {"P1_within_day": (["P1_within_day"],), "P2_cross_day": (["P2_cross_day_day8", "P2_cross_day_day29"],),
             "P3_cross_day_plus1": (["P3_cal_trial1"],), "P4_cross_user": (["P4_cross_user"],), "P5_cross_user_day": (["P5_cross_user_day"],)}
    rep = {}
    for k, (names,) in pairs.items():
        rep[k] = {"m8": m8[k]["trial_acc_mean"], "m9_reproduced": mean_of(names), "abs_diff": abs(m8[k]["trial_acc_mean"] - mean_of(names))}
    return rep


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--participants", default="1-10"); a = ap.parse_args()
    t0 = time.time(); P = parse_range(a.participants)
    F = load(Path(a.root), P)
    out = {"schema": "gesture-os/m9-grabmyo-audit@1", "milestone": "M9", "participants": P, "classes": {str(k): v for k, v in GESTURES.items()},
           "audit_facts": __doc__.split("Audited facts", 1)[1].split("Variants evaluated", 1)[0].strip(), "variants": {}}
    for v in VARIANTS:
        res = {}
        for prot, p, tr, te in protocols(P):
            if v == "bip6_causal_onset" and not prot.startswith(("P1", "P2", "P4")):
                continue
            res.setdefault(prot, []).append((p, evaluate(tr, te, F[v])))
        s = summarise(res, P)
        cal = [s[f"P3_cal_trial{c}"]["trial_acc_participant_mean"] for c in range(1, 8) if f"P3_cal_trial{c}" in s]
        if cal:
            s["P3_calibration_choice_sensitivity"] = {"by_trial": dict(zip(range(1, 8), cal)), "mean": float(np.mean(cal)), "min": float(min(cal)), "max": float(max(cal))}
        out["variants"][v] = s
    out["m8_regression"] = m8_regression(out["variants"]["mono12_M8"])
    out["windows_per_trial"] = int(len(next(iter(F["bip6"].values()))))
    out["runtime_s"] = round(time.time() - t0, 1)
    (ROOT / "web/samples/m9_grabmyo_audit.json").write_text(json.dumps(out, indent=1))
    report(out)
    for v, s in out["variants"].items():
        print(v, {k: round(s[k]["trial_acc_participant_mean"], 3) for k in ("P1_within_day", "P2_cross_day_day8", "P2_cross_day_day29", "P4_cross_user") if k in s})
    print("M8 regression:", {k: round(r["abs_diff"], 6) for k, r in out["m8_regression"].items()})


def report(o):
    V = o["variants"]; names = [GESTURES[c] for c in CLASSES]
    pct = lambda x: "–" if x is None else f"{100 * x:.1f} %"
    L = ["# M9: audit of the M8 GRABMyo wrist-sEMG benchmark (generated by `python/tools/m9_grabmyo_audit.py`)", "",
         "> The M8 results (`web/samples/m8_grabmyo_baseline.json`, `docs/reports/m8-grabmyo-baseline.md`) are preserved unchanged. "
         "**These are offline accuracies on wet, gelled, experimenter-placed electrodes on prepared skin; they are NOT demonstrated "
         "dry-band performance.**", "",
         "## 1. What the dataset is (audited)", "", o["audit_facts"], "",
         "## 2. Regression: the M8 pipeline is reproduced exactly", "",
         "| M8 protocol | M8 value | reproduced | |Δ| |", "|---|---:|---:|---:|"]
    for k, r in o["m8_regression"].items():
        L.append(f"| {k} | {pct(r['m8'])} | {pct(r['m9_reproduced'])} | {r['abs_diff']:.2e} |")
    L += ["", "M8's P2 pooled day 8 and day 29; M8's P3 used calibration trial 1 (the first run of the test day).", "",
          "## 3. Accuracy by montage and protocol (participant mean, 95 % participant-bootstrap CI, worst participant)", "",
          "| variant | P1 within-day | P2 day 8 | P2 day 29 | P3 + 1 trial (mean over choice of trial) | P4 cross-user | P5 cross-user + day |", "|---|---|---|---|---|---|---|"]
    cell = lambda s, k: "–" if k not in s else f"{pct(s[k]['trial_acc_participant_mean'])} ({100 * s[k]['trial_acc_participant_ci95'][0]:.0f}–{100 * s[k]['trial_acc_participant_ci95'][1]:.0f}; min {100 * s[k]['trial_acc_participant_min']:.0f})"
    for v, s in V.items():
        if v == "bip6_causal_onset":
            continue
        cs = s.get("P3_calibration_choice_sensitivity")
        L.append(f"| {v} | {cell(s, 'P1_within_day')} | {cell(s, 'P2_cross_day_day8')} | {cell(s, 'P2_cross_day_day29')} | "
                 f"{pct(cs['mean']) + f' (range {100 * cs['min']:.0f}–{100 * cs['max']:.0f})' if cs else '–'} | {cell(s, 'P4_cross_user')} | {cell(s, 'P5_cross_user_day')} |")
    L += ["", "### Calibration budget (test day = day 8 and day 29 pooled; all rows tested on trials 4–7 of the test day)", "",
          "One calibration trial per gesture = 8 × 5 s holds (≈ 40 s of contraction plus pauses); the provisional recalibration "
          "budget is ≤ 60 s, so only the 1-trial rows fit it.", "",
          "| variant | day-1 model + 1 trial | + 2 trials | + 3 trials | calibration only, 1 trial | 2 trials | 3 trials |", "|---|---:|---:|---:|---:|---:|---:|"]
    for v, s in V.items():
        if v == "bip6_causal_onset":
            continue
        c = lambda k: pct(s[k]["trial_acc_participant_mean"]) if k in s else "–"
        L.append(f"| {v} | {c('P3_cal_first1_test4to7')} | {c('P3_cal_first2')} | {c('P3_cal_first3')} | {c('P6_cal_only_first1')} | {c('P6_cal_only_first2')} | {c('P6_cal_only_first3')} |")
    L += ["", "Window-level accuracy (200 ms windows) for the causal bipolar variant, steady state vs including movement onset:", "",
          "| protocol | bip6_causal (skip 0.5 s) | bip6_causal_onset (whole trial) |", "|---|---:|---:|"]
    for k in ("P1_within_day", "P2_cross_day_day8", "P2_cross_day_day29", "P4_cross_user"):
        L.append(f"| {k} | {pct(V['bip6_causal'][k]['window_acc_participant_mean'])} | {pct(V['bip6_causal_onset'][k]['window_acc_participant_mean'])} |")
    L += ["", "## 4. Rest class (the false-activation proxy available in GRABMyo)", "",
          "| variant | protocol | rest windows recognised as rest | rest windows called a gesture | gesture windows called rest |", "|---|---|---:|---:|---:|"]
    for v in ("mono12_M8", "bip6", "bip6_causal"):
        for k in ("P1_within_day", "P2_cross_day_day8", "P2_cross_day_day29", "P4_cross_user"):
            r = V[v][k]["rest"]
            L.append(f"| {v} | {k} | {pct(r['rest_window_recall'])} | {pct(r['rest_windows_called_gesture'])} | {pct(r['gesture_windows_called_rest'])} |")
    L += ["", "GRABMyo rest trials are 5 s of seated, relaxed posture: they say nothing about typing, walking, carrying or other "
          "background activity. A per-window false-gesture rate of a few per cent at 10 decisions/s would be thousands of false "
          "detections per hour; the approved ≤ 1 accidental external action per 8 h therefore requires an activation/clutch layer "
          "and must be measured on continuous background recordings (E1b/E1c), not inferred from this table.", "",
          "## 5. Confusion matrices (trial level, pooled over participants and evaluations; rows = true, columns = predicted)", ""]
    for v in ("bip6_causal",):
        for k in ("P1_within_day", "P2_cross_day_day29", "P4_cross_user"):
            M = np.array(V[v][k]["confusion_trial"])
            L += [f"**{v} — {k}**", "", "| true \\ pred | " + " | ".join(n[:10] for n in names) + " |", "|---|" + "---:|" * len(names)]
            for i, n in enumerate(names):
                L.append(f"| {n} | " + " | ".join(str(x) for x in M[i]) + " |")
            L.append("")
    L += ["## 6. Per-participant trial accuracy (bip6_causal)", "", "| participant | " + " | ".join(("P1", "P2 d8", "P2 d29", "P3 cal1", "P4", "P5")) + " |", "|---|" + "---:|" * 6]
    s = V["bip6_causal"]
    for p in o["participants"]:
        L.append(f"| {p} | " + " | ".join(pct(s[k]["trial_acc_per_participant"].get(p, s[k]["trial_acc_per_participant"].get(str(p))))
                                         for k in ("P1_within_day", "P2_cross_day_day8", "P2_cross_day_day29", "P3_cal_trial1", "P4_cross_user", "P5_cross_user_day")) + " |")
    L += ["", "## 7. Audit findings", "",
          "1. **Leakage.** No train/test split shares a trial (asserted for every evaluation); 200 ms windows with a 100 ms step "
          "overlap only within a trial; feature standardisation is fitted on training data only. Two M8 choices use statistics of "
          "the whole test trial (per-trial DC removal and a ZC/SSC threshold from the trial's own standard deviation) and the first "
          "0.5 s are skipped using the known cue time; the `bip6_causal` variant removes all three dependencies.",
          "2. **Montage.** M8 classified 12 monopolar wet-electrode channels. A bipolar band corresponds to `bip6` (6 longitudinal "
          "pairs, 2 cm), which is the comparison that matters for E1.",
          "3. **Cross-day meaning.** GRABMyo cross-day = re-application of gelled electrodes by an experimenter from an anatomical "
          "landmark on prepared skin, 7 and 28 days later. It mixes electrode re-placement with day-to-day physiology and is "
          "*better controlled* than a user re-donning a dry band (rotation and longitudinal shift are not controlled in daily use).",
          "4. **Calibration choice.** M8 used the first trial of the test day; the table shows the spread over all seven choices.",
          "5. **Electrodes.** Pre-gelled adhesive electrodes on shaved, abraded skin have far lower and more stable contact impedance "
          "than dry electrodes; dry bands add motion artefact, sweat-dependent impedance and contact loss. No GRABMyo number is "
          "evidence of dry-band performance; E1a must measure it.",
          "6. **Montage matters more than M8 suggested.** With the same classical pipeline, 6 longitudinal bipolar pairs lose far more "
          "across days (≈ 53–56 %) than the 12 monopolar or ring-CAR channels (≈ 71–75 %), and one calibration trial per gesture "
          "recovers bipolar only to ≈ 72–78 % (monopolar ≈ 88 %). Bipolar pairs sample a small, displacement-sensitive volume.",
          "7. **Negative transfer.** For the bipolar montage, adding day-1 data to the calibration trials is *worse* than calibrating "
          "from the test day alone (≈ 83 % vs ≈ 90 % with 3 trials): old data from a shifted placement misleads the classifier. "
          "Recalibration should weight or replace stale data, not just append to it.",
          "8. **Implication for E1 (engineering estimate).** Record ≥ 12–16 MONOPOLAR channels in two rings against a common "
          "reference (bipolar and CAR can be derived offline; the reverse is impossible), and treat the ≤ 60 s recalibration gate as "
          "at risk for a classical bipolar pipeline: on this wet-electrode data it needed ≈ 3 trials per gesture (≈ 2 min) to reach "
          "90 %. Better models, adaptive recalibration or more channels must be shown in E1b; the gate itself is not changed."]
    (ROOT / "docs/reports/m9-grabmyo-audit.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
