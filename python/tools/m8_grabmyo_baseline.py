"""M8 hardware-free experiment: how a classical WRIST sEMG gesture pipeline degrades across days (re-donning) and users.

  python tools/m8_grabmyo_baseline.py --root <dir with GRABMyo .dat/.hea files> [--participants 1-10]
Data: GRABMyo (Pradhan, He & Jiang, Sci Data 9:733, 2022; PhysioNet doi:10.13026/cadk-kw71, v1.1.0). Licence: PhysioNet page
"Creative Commons Attribution 4.0 International", bundled readme "Open Data Commons Attribution License v1.0" (both allow
commercial use with attribution). Only an attributed subset is read from a scratch directory; nothing is committed.
Writes web/samples/m8_grabmyo_baseline.json and docs/reports/m8-grabmyo-baseline.md.

Gesture subset (V1-relevant, 8 classes incl. rest; GRABMyo numbering): 1 lateral prehension, 4 thumb-index opposition,
9 index extension, 11 wrist extension, 12 wrist flexion, 15 hand open, 16 hand close, 17 rest. Static holds (5 s trials),
not transitions. Channels: the 12 wrist channels (two rings of 6 bipolar pairs); a 6-channel subset (one ring) is also tested.
Protocols (accuracy = trial-level majority vote over 200 ms windows; window accuracy also reported):
  P1 within-day       train trials 1-4, test 5-7, same participant and day
  P2 cross-day        train day 1 (all trials), test days 2 and 3 (electrodes re-applied between days)
  P3 cross-day + 1    as P2 plus ONE trial per gesture of the test day in training; test the remaining 6
  P4 cross-user       leave-one-participant-out, day 1 only
  P5 cross-user+day   train other participants day 1, test held-out participant days 2-3
"""
from __future__ import annotations
import argparse, json, re, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.sensing.emg_baseline import windows, td_features, ShrinkLDA, majority  # noqa: E402

GESTURES = {1: "lateral_prehension", 4: "thumb_index_opposition", 9: "index_extension", 11: "wrist_extension",
            12: "wrist_flexion", 15: "hand_open", 16: "hand_close", 17: "rest"}
FINGER_ONLY = (1, 4, 9, 15, 16, 17)             # no wrist movement: closer to a wrist-worn finger-gesture vocabulary
FS = 2048.0


def read_record(base: Path) -> tuple[np.ndarray, list[str]]:
    """WFDB format-16 reader (no wfdb dependency): returns (N, C) physical units (mV) and channel names."""
    hea = base.with_suffix(".hea").read_text().splitlines()
    n_ch = int(hea[0].split()[1])
    gains, offs, names = [], [], []
    for line in hea[1:1 + n_ch]:
        p = line.split()
        if p[1] != "16":
            raise ValueError("only WFDB format 16 supported")
        m = re.match(r"([0-9.eE+-]+)(?:\(([-0-9]+)\))?", p[2])
        gains.append(float(m.group(1))); offs.append(float(m.group(2) or 0)); names.append(p[-1])
    raw = np.fromfile(base.with_suffix(".dat"), dtype="<i2").reshape(-1, n_ch).astype(float)
    return (raw - np.array(offs)) / np.array(gains), names


def load(root: Path, participants, sessions=(1, 2, 3), channels="wrist12"):
    feats = {}
    for s in sessions:
        for p in participants:
            for g in GESTURES:
                for t in range(1, 8):
                    b = root / f"session{s}_participant{p}_gesture{g}_trial{t}"
                    if not b.with_suffix(".dat").exists():
                        continue
                    x, names = read_record(b)
                    w_idx = [i for i, n in enumerate(names) if n.startswith("W")]
                    idx = w_idx if channels == "wrist12" else w_idx[:6]
                    xx = x[:, idx] - x[:, idx].mean(0)
                    W = windows(xx, FS)
                    feats[(s, p, g, t)] = td_features(W, thr=0.01 * np.std(xx, axis=0))
    return feats


def evaluate(train_keys, test_keys, feats, classes):
    tr = [k for k in train_keys if k in feats and k[2] in classes]; te = [k for k in test_keys if k in feats and k[2] in classes]
    if not tr or not te:
        return None
    X = np.concatenate([feats[k] for k in tr]); y = np.concatenate([[k[2]] * len(feats[k]) for k in tr])
    Xt = np.concatenate([feats[k] for k in te]); yt = np.concatenate([[k[2]] * len(feats[k]) for k in te])
    gt = np.concatenate([[i] * len(feats[k]) for i, k in enumerate(te)])
    pred = ShrinkLDA().fit(X, y).predict(Xt)
    ids, dec = majority(pred, gt)
    truth = np.array([te[i][2] for i in ids])
    return {"window_acc": float(np.mean(pred == yt)), "trial_acc": float(np.mean(dec == truth)), "n_test_trials": int(len(ids))}


def run(feats, participants, classes):
    out = {}
    def keys(s, p, trials): return [(s, p, g, t) for g in classes for t in trials]
    r = {"P1_within_day": [], "P2_cross_day": [], "P3_cross_day_plus1": [], "P4_cross_user": [], "P5_cross_user_day": []}
    for p in participants:
        for s in (1, 2, 3):
            e = evaluate(keys(s, p, range(1, 5)), keys(s, p, range(5, 8)), feats, classes)
            if e: r["P1_within_day"].append(e)
        for s in (2, 3):
            e = evaluate(keys(1, p, range(1, 8)), keys(s, p, range(1, 8)), feats, classes)
            if e: r["P2_cross_day"].append(e)
            e = evaluate(keys(1, p, range(1, 8)) + keys(s, p, [1]), keys(s, p, range(2, 8)), feats, classes)
            if e: r["P3_cross_day_plus1"].append(e)
        others = [q for q in participants if q != p]
        e = evaluate(sum((keys(1, q, range(1, 8)) for q in others), []), keys(1, p, range(1, 8)), feats, classes)
        if e: r["P4_cross_user"].append(e)
        for s in (2, 3):
            e = evaluate(sum((keys(1, q, range(1, 8)) for q in others), []), keys(s, p, range(1, 8)), feats, classes)
            if e: r["P5_cross_user_day"].append(e)
    for k, v in r.items():
        a = np.array([x["trial_acc"] for x in v]); w = np.array([x["window_acc"] for x in v])
        out[k] = {"n_evaluations": len(v), "trial_acc_mean": float(a.mean()), "trial_acc_min": float(a.min()), "trial_acc_max": float(a.max()),
                  "trial_acc_sd": float(a.std(ddof=1)) if len(a) > 1 else None, "window_acc_mean": float(w.mean())}
    return out


def parse_range(s):
    a, b = s.split("-") if "-" in s else (s, s)
    return list(range(int(a), int(b) + 1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--participants", default="1-10"); a = ap.parse_args()
    t0 = time.time(); P = parse_range(a.participants)
    res = {}
    for ch in ("wrist12", "wrist6"):
        feats = load(Path(a.root), P, channels=ch)
        res[ch] = {"all8": run(feats, P, tuple(GESTURES)), "finger6": run(feats, P, FINGER_ONLY)}
    out = {"schema": "gesture-os/m8-grabmyo-baseline@1", "milestone": "M8", "evidence_level": "R2-signal / classification only (no pose)",
           "dataset": {"name": "GRABMyo v1.1.0", "doi": "10.13026/cadk-kw71", "paper": "doi:10.1038/s41597-022-01836-y",
                       "licence": "CC BY 4.0 (PhysioNet page) / ODC-By 1.0 (bundled readme)", "participants_used": P, "sessions": [1, 2, 3]},
           "gestures": GESTURES, "finger_only_subset": list(FINGER_ONLY), "method": __doc__.split("Protocols", 1)[1].split('"""')[0].strip(),
           "pipeline": "TD features (MAV, WL, ZC, SSC, logRMS), 200 ms windows / 100 ms step, first 0.5 s dropped, shrinkage LDA (0.1)",
           "results": res, "chance": {"all8": 1 / 8, "finger6": 1 / 6}, "runtime_s": round(time.time() - t0, 1)}
    (ROOT / "web/samples/m8_grabmyo_baseline.json").write_text(json.dumps(out, indent=1))
    report(out)
    print(json.dumps({ch: {s: {k: round(v["trial_acc_mean"], 3) for k, v in r.items()} for s, r in rr.items()} for ch, rr in res.items()}, indent=1))


def report(o):
    L = ["# M8: wrist sEMG gesture baseline across days and users (GRABMyo; generated by `python/tools/m8_grabmyo_baseline.py`)", "",
         f"> Dataset {o['dataset']['name']} ({o['dataset']['licence']}), participants {o['dataset']['participants_used'][0]}–{o['dataset']['participants_used'][-1]}, "
         "three days. Classical pipeline only; static holds; no pose ground truth. A floor for the V1 controller question, not a state-of-the-art result.", "",
         f"Pipeline: {o['pipeline']}. Accuracy = trial-level majority vote (5 s trials); chance {100 * o['chance']['all8']:.1f} % (8 classes), "
         f"{100 * o['chance']['finger6']:.1f} % (6 finger-only classes).", "",
         "| channels | gesture set | P1 within-day | P2 cross-day (re-donned) | P3 cross-day + 1 trial/gesture | P4 cross-user | P5 cross-user + cross-day |",
         "|---|---|---:|---:|---:|---:|---:|"]
    for ch, rr in o["results"].items():
        for s, r in rr.items():
            c = lambda k: f"{100 * r[k]['trial_acc_mean']:.1f} % ({100 * r[k]['trial_acc_min']:.0f}–{100 * r[k]['trial_acc_max']:.0f})"
            L.append(f"| {ch} | {s} | {c('P1_within_day')} | {c('P2_cross_day')} | {c('P3_cross_day_plus1')} | {c('P4_cross_user')} | {c('P5_cross_user_day')} |")
    L += ["", "Ranges are min–max over evaluations (participant × day). Protocols:", "", o["method"], "",
          "**Reading.** P1→P2 measures the cost of re-donning on another day; P3 shows how much one short recalibration recovers; P4/P5 show what "
          "a model trained only on other people does with a classical pipeline and 9 training users. Large-scale generic models (Kaifosh et al. 2025, "
          "thousands of users, deep networks) are reported to close much of the cross-user gap; this experiment does not test that claim."]
    (ROOT / "docs/reports/m8-grabmyo-baseline.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
