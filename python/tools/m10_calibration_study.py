"""M10 re-donning / adaptive-calibration study on GRABMyo (12 wrist monopolar channels, GRABMyo-comparable layout).

  python tools/m10_calibration_study.py --root <GRABMyo P1-10 dir> --heldout-root <GRABMyo P11-20 dir> [--reselect]

Design (no tuning on test data):
  * Features: causal 20-450 Hz band-pass (real-time compatible), 200 ms windows / 100 ms step, onset 0.5 s skipped, TD features.
    Montages: mono12 (as recorded, primary) and bip6 (W1-W7 ... W6-W12, derived in software from the monopolar record).
  * Target-session test trials are ALWAYS trials 4-7 of the target day (32 trials/participant); calibration uses trials 1..k
    (k = 1, 2, 3) of the same day. Stale model = the user's day-1 model (7 trials/gesture).
  * Methods: stale (no calibration); cal_only (fresh model from k calibration trials only; k = 3 is the fresh reference);
    pooled (day-1 + k, equal weights); weighted (day-1 down-weighted by w); adapt_stale (stale model, class means/covariance
    adapted, lam/beta); popinit (session-independent initialisation from OTHER users' days 1 and 8) with and without adaptation;
    multiinit (own day 1 + other users) adapted.
  * DEVELOPMENT = participants 1-10, day 8. The selection (best configuration per montage and k, by participant-mean trial
    accuracy) is written to web/samples/m10_calibration_selection.json BEFORE any test evaluation and is never re-chosen
    unless --reselect is given (which is recorded).
  * TEST A = participants 1-10, day 29 (new day). TEST B = held-out participants 11-20, days 8 and 29: never used for any choice;
    session-independent initialisation for them uses participants 1-10 (days 1 and 8) only.
  * Calibration time assumption: GRABMyo holds are 5 s, so k examples x 8 gestures = 40 k s of gesture time (prompts excluded).
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing.emg_baseline import windows, td_features, causal_bandpass, majority  # noqa: E402
from gesture_os.sensing.calibration import CalLDA, adapt  # noqa: E402
from gesture_os.rt.layout import load_layout, LayoutMontage  # noqa: E402
from m8_grabmyo_baseline import read_record, GESTURES, FS  # noqa: E402

CLASSES = tuple(GESTURES)
MONTAGES = ("mono12", "bip6")
W_GRID = (0.02, 0.05, 0.1, 0.25, 0.5)
LAM_GRID = (0.5, 0.75, 1.0)
BETA_GRID = (0.0, 0.5)
TEST_TRIALS = (4, 5, 6, 7)
SEL_PATH = ROOT / "web/samples/m10_calibration_selection.json"
FAMILY_ORDER = ("stale", "cal_only", "pooled", "weighted", "adapt_stale", "popinit", "popinit_adapt", "multiinit_adapt")


def features_for_record(x_wrist: np.ndarray, bip: LayoutMontage) -> dict:
    out = {}
    for name, sig in (("mono12", x_wrist), ("bip6", bip.apply(x_wrist))):
        out[name] = td_features(windows(causal_bandpass(sig, FS), FS), thr=0.0).astype(np.float32)
    return out


def extract(root: Path, participants, cache: Path | None) -> dict:
    if cache and cache.exists():
        z = np.load(cache, allow_pickle=True)
        return z["F"].item()
    bip = LayoutMontage(load_layout("grabmyo-wrist12-v1"), "bipolar_longitudinal")
    F = {m: {} for m in MONTAGES}
    for s in (1, 2, 3):
        for p in participants:
            for g in CLASSES:
                for t in range(1, 8):
                    b = root / f"session{s}_participant{p}_gesture{g}_trial{t}"
                    if not b.with_suffix(".dat").exists():
                        continue
                    x, names = read_record(b)
                    w = [names.index(f"W{i}") for i in range(1, 13)]
                    for m, f in features_for_record(x[:, w], bip).items():
                        F[m][(s, p, g, t)] = f
    if cache:
        np.savez_compressed(cache, F=np.array(F, dtype=object))
    return F


def stack(feats: dict, keys) -> tuple[np.ndarray, np.ndarray]:
    ks = [k for k in keys if k in feats]
    return np.concatenate([feats[k] for k in ks]), np.concatenate([[k[2]] * len(feats[k]) for k in ks])


def K(s, p, trials):
    return [(s, p, g, t) for g in CLASSES for t in trials]


def configs():
    yield "stale", {}, 0
    yield "popinit", {}, 0
    for k in (1, 2, 3):
        yield "cal_only", {}, k
        yield "pooled", {}, k
        for w in W_GRID:
            yield "weighted", {"w": w}, k
        for lam in LAM_GRID:
            for beta in BETA_GRID:
                for fam in ("adapt_stale", "popinit_adapt", "multiinit_adapt"):
                    yield fam, {"lam": lam, "beta": beta}, k


def cid(fam, hp, k):
    return f"{fam}|k={k}|" + ",".join(f"{a}={b}" for a, b in sorted(hp.items()))


class Runner:
    """Evaluates every configuration for one participant/target session; caches the shared initial models."""

    def __init__(self, feats: dict, p: int, target: int, others: list[tuple[int, int]]):
        self.f, self.p, self.target = feats, p, target
        self.Xte, self.yte = stack(feats, K(target, p, TEST_TRIALS))
        self.groups = np.concatenate([[i] * len(feats[k]) for i, k in enumerate([k for k in K(target, p, TEST_TRIALS) if k in feats])])
        self.Xold, self.yold = stack(feats, K(1, p, range(1, 8)))
        self.stale = CalLDA().fit(self.Xold, self.yold)
        Xo, yo = stack(feats, sum((K(s, q, range(1, 8)) for q, s in others), []))
        self.pop = CalLDA().fit(Xo, yo)
        self.multi = CalLDA().fit(np.concatenate([Xo, self.Xold]), np.concatenate([yo, self.yold]))

    def cal(self, k):
        return stack(self.f, K(self.target, self.p, range(1, k + 1)))

    def model(self, fam, hp, k):
        if fam == "stale":
            return self.stale
        if fam == "popinit":
            return self.pop
        Xc, yc = self.cal(k)
        if fam == "cal_only":
            return CalLDA().fit(Xc, yc)
        if fam in ("pooled", "weighted"):
            w = 1.0 if fam == "pooled" else hp["w"]
            return CalLDA().fit(np.concatenate([self.Xold, Xc]), np.concatenate([self.yold, yc]),
                                np.concatenate([np.full(len(self.Xold), w), np.ones(len(Xc))]))
        base = {"adapt_stale": self.stale, "popinit_adapt": self.pop, "multiinit_adapt": self.multi}[fam]
        return adapt(base, Xc, yc, hp["lam"], hp["beta"])

    def score(self, fam, hp, k) -> dict:
        pred = self.model(fam, hp, k).predict(self.Xte)
        ids, dec = majority(pred, self.groups)
        truth = np.array([self.yte[self.groups == i][0] for i in ids])
        return {"trial_acc": float(np.mean(dec == truth)), "window_acc": float(np.mean(pred == self.yte))}


def run_set(feats, participants, target, others_fn) -> dict:
    res = {}
    for p in participants:
        r = Runner(feats, p, target, others_fn(p))
        for fam, hp, k in configs():
            res.setdefault(cid(fam, hp, k), {})[str(p)] = r.score(fam, hp, k)
    return res


def boot(x, n=4000, seed=0):
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(x, (n, len(x))).mean(1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def summarise(res: dict) -> dict:
    return {c: dict(zip(("mean", "lo", "hi"), boot([v["trial_acc"] for v in d.values()])), n=len(d),
                    window_mean=float(np.mean([v["window_acc"] for v in d.values()]))) for c, d in res.items()}


def select(dev_summary: dict, montage: str) -> dict:
    """Best configuration per k by dev participant-mean trial accuracy; ties -> earlier family in FAMILY_ORDER."""
    sel = {}
    for k in (0, 1, 2, 3):
        cands = [(c, v["mean"]) for c, v in dev_summary.items() if f"|k={k}|" in c]
        best = max(cands, key=lambda cv: (round(cv[1], 6), -FAMILY_ORDER.index(cv[0].split("|")[0])))
        sel[str(k)] = {"config": best[0], "dev_mean_trial_acc": best[1]}
    return sel


def neg_transfer(res: dict, k: int, other: str) -> dict:
    """Paired per-participant difference other - cal_only at budget k (negative = adding old/other data hurts)."""
    a, b = res[cid("cal_only", {}, k)], res[other]
    d = np.array([b[p]["trial_acc"] - a[p]["trial_acc"] for p in a])
    m, lo, hi = boot(d)
    return {"vs": other, "k": k, "mean_diff": m, "lo": lo, "hi": hi, "participants_worse": int((d < 0).sum()), "n": len(d)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--heldout-root")
    ap.add_argument("--cache-dir")
    ap.add_argument("--reselect", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    cd = Path(a.cache_dir) if a.cache_dir else None
    DEV_P, HO_P = list(range(1, 11)), list(range(11, 21))
    F = extract(Path(a.root), DEV_P, cd / "m10_feats_p1_10.npz" if cd else None)

    # ---- development: participants 1-10, day 8 (session 2); session-independent init from other users' days 1 and 8
    dev = {m: run_set(F[m], DEV_P, 2, lambda p: [(q, s) for q in DEV_P if q != p for s in (1, 2)]) for m in MONTAGES}
    dev_sum = {m: summarise(dev[m]) for m in MONTAGES}
    selection = {m: select(dev_sum[m], m) for m in MONTAGES}
    digest = hashlib.sha256(json.dumps(dev_sum, sort_keys=True).encode()).hexdigest()
    if SEL_PATH.exists() and not a.reselect:
        prev = json.loads(SEL_PATH.read_text())
        if prev["selection"] != selection:
            raise SystemExit("selection differs from the frozen selection; refusing (use --reselect, which is recorded)")
        sel_doc = prev
    else:
        sel_doc = {"frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rule": "max dev (participants 1-10, day 8) participant-mean "
                   "trial accuracy per montage and calibration budget k; ties -> simpler family", "dev_summary_sha256": digest,
                   "selection": selection, "reselected": bool(a.reselect and SEL_PATH.exists())}
        SEL_PATH.write_text(json.dumps(sel_doc, indent=1))

    # ---- TEST A: participants 1-10, day 29 (session 3)
    testA = {m: run_set(F[m], DEV_P, 3, lambda p: [(q, s) for q in DEV_P if q != p for s in (1, 2)]) for m in MONTAGES}
    out = {"provenance": {"dataset": "GRABMyo v1.1.0 (doi:10.13026/cadk-kw71; CC BY 4.0 / ODC-By 1.0). Participants 11-20 were fetched via the 1.0.0 file path; all 3,360 files are SHA256-identical to the v1.1.0 manifest", "evidence": "offline, wet pre-gelled electrodes, seated, "
                          "experimenter placement without skin marks; cross-day = re-donning + physiological day effects (confounded)"},
           "design": __doc__, "calibration_time_s_per_k": 40, "selection": sel_doc,
           "dev": {m: dev_sum[m] for m in MONTAGES}, "testA_day29": {m: summarise(testA[m]) for m in MONTAGES},
           "per_participant": {"dev": dev, "testA_day29": testA}}
    nt = {}
    for setname, res in (("dev", dev), ("testA_day29", testA)):
        for m in MONTAGES:
            for k in (1, 2, 3):
                for other in (cid("pooled", {}, k), selection[m][str(k)]["config"]):
                    if other != cid("cal_only", {}, k):
                        nt.setdefault(setname, {}).setdefault(m, []).append(neg_transfer(res[m], k, other))
    # ---- TEST B: held-out participants 11-20 (never used for selection)
    if a.heldout_root:
        H = extract(Path(a.heldout_root), HO_P, cd / "m10_feats_p11_20.npz" if cd else None)
        for target, lab in ((2, "testB_heldout_day8"), (3, "testB_heldout_day29")):
            resB = {}
            for m in MONTAGES:
                resB[m] = run_set({**F[m], **H[m]}, [p for p in HO_P if (1, p, CLASSES[0], 1) in H[m]], target,
                                  lambda p: [(q, s) for q in DEV_P for s in (1, 2)])
                for k in (1, 2, 3):
                    for other in (cid("pooled", {}, k), selection[m][str(k)]["config"]):
                        if other != cid("cal_only", {}, k):
                            nt.setdefault(lab, {}).setdefault(m, []).append(neg_transfer(resB[m], k, other))
            out[lab] = {m: summarise(resB[m]) for m in MONTAGES}
            out["per_participant"][lab] = resB
    out["negative_transfer"] = nt
    out["runtime_s"] = time.time() - t0
    (ROOT / "web/samples/m10_calibration_study.json").write_text(json.dumps(out, indent=1, default=float))
    report(out)


def fmt(v):
    return f"{100 * v['mean']:.1f} % [{100 * v['lo']:.1f}, {100 * v['hi']:.1f}]"


def report(o: dict):
    sel = o["selection"]["selection"]
    sets = [s for s in ("dev", "testA_day29", "testB_heldout_day8", "testB_heldout_day29") if s in o]
    L = ["# M10 re-donning and adaptive-calibration study (GRABMyo, 12 wrist monopolar channels)", "",
         "> Offline replay of wet-electrode, seated GRABMyo data (generated by `python/tools/m10_calibration_study.py`). Not dry-band "
         "evidence; cross-day mixes re-donning with day-to-day physiology. Trial accuracy = majority vote over 200 ms windows of a "
         "5 s hold; participant means with 95 % bootstrap CIs over participants.", "",
         f"**No tuning on test data.** Selection rule: {o['selection']['rule']}. Frozen at {o['selection']['frozen_at']} "
         f"(dev summary sha256 `{o['selection']['dev_summary_sha256'][:16]}…`) before test evaluation. Test A = same participants, day 29; "
         "Test B = held-out participants 11–20 (never used for any choice).", "",
         f"Calibration-time assumption: k examples per gesture × 8 gestures × 5 s = {o['calibration_time_s_per_k']}·k s of gesture time "
         "(prompts excluded): k = 1 fits the ≤ 60 s recalibration target, k = 2–3 do not.", ""]
    for m in MONTAGES:
        L += [f"## Montage {m}{' (primary, as recorded)' if m == 'mono12' else ' (derived in software)'}", "",
              "| configuration | " + " | ".join(sets) + " |", "|---|" + "---|" * len(sets)]
        base = ["stale|k=0|", "popinit|k=0|"] + [f"{f}|k={k}|" for k in (1, 2, 3) for f in ("cal_only", "pooled")]
        rows = base + sorted({sel[m][str(k)]["config"] for k in (1, 2, 3)} - set(base))
        for c in rows:
            mark = " **(selected)**" if c in {sel[m][str(k)]["config"] for k in (0, 1, 2, 3)} else ""
            L.append(f"| `{c}`{mark} | " + " | ".join(fmt(o[s][m][c]) if c in o[s][m] else "–" for s in sets) + " |")
        L += ["", "Negative transfer (paired difference vs calibration-only at the same k; negative = worse):", "",
              "| set | compared | k | mean diff | 95 % CI | participants worse |", "|---|---|---:|---:|---|---:|"]
        for s in sets:
            for r in o["negative_transfer"].get(s, {}).get(m, []):
                L.append(f"| {s} | `{r['vs']}` | {r['k']} | {100 * r['mean_diff']:+.1f} pp | [{100 * r['lo']:+.1f}, {100 * r['hi']:+.1f}] | {r['participants_worse']}/{r['n']} |")
        L.append("")
    L += ["## Selected configurations (dev)", "", "| montage | k | configuration | dev mean trial acc |", "|---|---:|---|---:|"]
    for m in MONTAGES:
        for k in ("0", "1", "2", "3"):
            L.append(f"| {m} | {k} | `{sel[m][k]['config']}` | {100 * sel[m][k]['dev_mean_trial_acc']:.1f} % |")
    tsets = [s for s in sets if s != "dev"]
    L += ["", "## Per-participant view of the provisional P2 target (≥ 90 % per participant after re-donning + brief calibration)", "",
          "Each participant contributes 32 test trials (trials 4–7 × 8 gestures), so a single participant's estimate has a wide "
          "interval (32/32 correct gives a 95 % Clopper–Pearson lower bound of 89.1 %); counts below are point estimates.", "",
          "| montage | k | selected configuration | " + " | ".join(f"{s}: participants ≥ 90 % (min)" for s in tsets) + " |",
          "|---|---:|---|" + "---|" * len(tsets)]
    for m in MONTAGES:
        for k in ("0", "1", "2", "3"):
            c = sel[m][k]["config"]
            cells = []
            for s in tsets:
                pp = o["per_participant"][s][m][c]
                cells.append(f"{sum(v['trial_acc'] >= 0.9 for v in pp.values())}/{len(pp)} ({100 * min(v['trial_acc'] for v in pp.values()):.0f} %)")
            L.append(f"| {m} | {k} | `{c}` | " + " | ".join(cells) + " |")
    (ROOT / "docs/reports/m10-calibration-study.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
