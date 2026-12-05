"""M11b release-latency decomposition and fast release detection (GRABMyo replay; architect directive §5).

  python tools/m11b_release_latency.py --root <GRABMyo P1-10> --heldout-root <P11-20> [--workers 4] [--reselect]
  python tools/m11b_release_latency.py --report-only

Question: M11 measured clutch release (end of the hand_close segment -> STOP) at median 0.08-0.18 s, max 0.24 s. Where does
the time go, and can a detector that only stops do better?

Stream per participant and condition (test runs 4-7): rest 2 s, hand_open 0.8 s (built-in activation D), rest 1 s,
hand_close for 1.0 / 1.5 / 2.0 s (order shuffled; consecutive slices of that run's hand_close trial from 0.5 s, so no
trial is reused within a run), rest 2 s; 3 cycles per run, 12 per participant and condition. Classifier and rejection as
M10/M11 (CalLDA on day-8 runs 1-3, posterior >= 0.9; k = 1: weighted day-8 + day-29 trial 1). The interaction manager is
the real one; STOP is emitted in the same update call (release windows = 1).

Systems: classifier-only (the M11 path) vs classifier OR fast envelope detector (rt/release.py, InteractionManager.
external_release). Detector thresholds are per session from the hand_close and rest prompts the calibration already has
(same day: day-8 runs 1-3; k = 1: day-29 trial 1; stale: day-8 values on day 29). Detector parameters are chosen on
development participants 1-10 (same day) and frozen before held-out participants 11-20 are evaluated.

Six events (rt/release.py): 1 physical release = end of the spliced hand_close segment (INSTANTANEOUS in a splice; a real
release decays over tens of ms and may carry movement artefacts, so detector results here are optimistic); 2 first
indication = 25 ms causal envelope below the session threshold; 3 detection (classifier window end, or detector time);
4 STOP decision; 5 dispatcher hand-off (disabled mode, host-measured); 6 receiver-confirmed stop: NOT MEASURABLE (shadow).
Processing time per window is measured on this container (not a Pi) and reported separately, not added to replay times.
"""
from __future__ import annotations
import argparse
import dataclasses
import datetime as _dt
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m11_activation_study import (FS, WIN, HOP, GESTURES, K1_OLD_WEIGHT, MIN_POSTERIOR, filt, window_features, training_set,  # noqa: E402
                                  posteriors, Composer, Cyclic, interaction_config)
from m10_interaction_replay import wrist  # noqa: E402
from gesture_os.rt.interaction import InteractionManager  # noqa: E402
from gesture_os.rt.pipeline import WindowDecision  # noqa: E402
from gesture_os.rt.actions import ActionDispatcher  # noqa: E402
from gesture_os.rt.release import EnvelopeReleaseDetector, RELEASE_EVENTS  # noqa: E402
from gesture_os.sensing.calibration import CalLDA  # noqa: E402
from gesture_os.sensing.emg_baseline import td_features  # noqa: E402

HOLDS = (1.0, 1.5, 2.0)
CONDITIONS = ("same_day", "redonned_stale", "redonned_k1")
GRID = [{"env_s": e, "n_below": n, "q_clutch": q, "q_rest": 1 - q, "hop_s": 0.01}
        for e in (0.025, 0.05, 0.1) for n in (1, 2, 3, 5) for q in (0.05, 0.01)]
REF_INDICATION = {"env_s": 0.025, "n_below": 1, "q_clutch": 0.05, "q_rest": 0.95, "hop_s": 0.005}
FALSE_STOP_MARGIN_PER_MIN = 0.2          # PROPOSED: allowed extra premature stops per engaged minute (selection constraint)
SEL_PATH = ROOT / "web/samples/m11b_release_selection.json"
OUT_PATH = ROOT / "web/samples/m11b_release_latency.json"
REPORT = ROOT / "docs/reports/m11b-release-latency.md"


def cfg_name(c):
    return f"env={c['env_s']},n={c['n_below']},q={c['q_clutch']}"


def release_stream(root, s, p):
    rng = np.random.default_rng(4000 + p)
    C = Composer()
    for t in (4, 5, 6, 7):
        rest, opn, close = Cyclic(wrist(root, s, p, 17, t), 0.5), Cyclic(wrist(root, s, p, 15, t), 0.2), Cyclic(wrist(root, s, p, 16, t), 0.5)
        for h in rng.permutation(np.array(HOLDS)):
            C.add(rest.take(2.0), "rest"); C.add(opn.take(0.8), "hand_open"); C.add(rest.take(1.0), "rest")
            C.add(close.take(float(h)), "hand_close", "clutch", float(h))
            C.add(rest.take(2.0), "rest")
    return C.done()


def calib_signals(root, sess_trials, p):
    """Band-passed hand_close and rest prompts used for detector calibration: [(session, trial)]."""
    cl = [filt(wrist(root, s, p, 16, t))[int(0.5 * FS):] for s, t in sess_trials]
    re = [filt(wrist(root, s, p, 17, t))[int(0.5 * FS):] for s, t in sess_trials]
    return cl, re


def replay(ends, lab, top1, det_ends=None, det_flag=None, release_windows: int = 1) -> dict:
    """Real InteractionManager (built-in activation D); detector evaluations call external_release at their own sample time."""
    cfg = dataclasses.replace(interaction_config("D"), clutch_release_windows=release_windows)
    im, disp = InteractionManager(cfg), ActionDispatcher("disabled")
    ev = [(int(e), 1, k) for k, e in enumerate(ends)]
    if det_ends is not None:
        ev += [(int(e), 0, j) for j, e in enumerate(det_ends) if det_flag[j]]
    ev.sort()
    starts, stops = [], []
    for e, kind, k in ev:
        t = int(round(e * 1e9 / FS))
        cmds = im.update(WindowDecision(lab[k], float(top1[k]), t, 0, {})) if kind == 1 else im.external_release(t)
        for c in cmds:
            disp.dispatch(c)
            if c.kind == "start_continuous":
                starts.append(e)
            elif c.kind == "stop":
                stops.append((e, "classifier" if kind == 1 else "detector"))
    return {"starts": starts, "stops": stops, "safe_stop_dispatch_s": disp.latency["safe_stop_s"]}


def cycle_metrics(seg, ends, R, first_ind=None) -> list[dict]:
    out = []
    for kind, h, a, b in seg:
        if kind != "clutch":
            continue
        st = [x for x in R["starts"] if a <= x < b]
        rec = {"hold_s": h, "engaged": False}
        if st:
            s0 = st[0]
            pre = [x for x, _ in R["stops"] if s0 < x < b]
            last_start = max(x for x in R["starts"] if x < b)
            last_stop = max([x for x, _ in R["stops"] if x < b], default=-1)
            rec.update(engaged_s=(b - s0) / FS, premature_stops=len(pre), engaged=last_start > last_stop)
            if rec["engaged"]:
                after = [(x, src) for x, src in R["stops"] if b <= x <= b + FS]
                if after:
                    x, src = after[0]
                    rec.update(latency_s=(x - b) / FS, source=src)
                    if src == "classifier":
                        e0 = ends[np.searchsorted(ends, b)]
                        rec.update(hop_phase_s=(e0 - b) / FS, extra_windows=int(round((x - e0) / HOP)),
                                   clutch_fraction_in_detecting_window=max(0.0, (b - (x - WIN)) / WIN))
                else:
                    rec["missing"] = True
        if first_ind is not None:
            fe, ff = first_ind
            j = np.flatnonzero((fe >= b) & ff)
            rec["first_indication_s"] = float((fe[j[0]] - b) / FS) if len(j) and fe[j[0]] - b <= FS else None
        out.append(rec)
    return out


POSTHOC = ("posthoc:classifier_rw2", "posthoc:classifier_rw3", "posthoc:OR_rw3_if_separable")


def job(args):
    root, p, grid, posthoc_cfg = args
    t0 = time.time()
    root = Path(root)
    Xo, yo = training_set(root, 2, p, (1, 2, 3))
    Xc, yc = training_set(root, 3, p, (1,))
    models = {"same_day": CalLDA().fit(Xo, yo)}
    models["redonned_stale"] = models["same_day"]
    models["redonned_k1"] = CalLDA().fit(np.concatenate([Xo, Xc]), np.concatenate([yo, yc]),
                                         np.concatenate([np.full(len(Xo), K1_OLD_WEIGHT), np.ones(len(Xc))]))
    cal = {"same_day": calib_signals(root, [(2, t) for t in (1, 2, 3)], p), "redonned_k1": calib_signals(root, [(3, 1)], p)}
    cal["redonned_stale"] = cal["same_day"]
    res = {"participant": p, "conditions": {}}
    streams = {2: release_stream(root, 2, p), 3: release_stream(root, 3, p)}
    for cond in CONDITIONS:
        x, labs, seg = streams[2 if cond == "same_day" else 3]
        y = filt(x)
        F, ends = window_features(y)
        P = posteriors(models[cond], F)
        i = P.argmax(1)
        top1 = P[np.arange(len(P)), i]
        lab = models[cond].classes_[i].astype(object)
        lab[top1 < MIN_POSTERIOR] = "reject"
        ref = EnvelopeReleaseDetector(FS, **{k: REF_INDICATION[k] for k in ("env_s", "hop_s", "n_below", "q_clutch", "q_rest")})
        refcal = ref.calibrate(*cal[cond])
        fi = ref.detections(y)
        base = replay(ends, lab, top1)
        C = {"classifier_only": {"cycles": cycle_metrics(seg, ends, base, fi), "dispatch_s": base["safe_stop_dispatch_s"]},
             "reference_indication_calibration": refcal}
        for g in grid:
            det = EnvelopeReleaseDetector(FS, **{k: g[k] for k in ("env_s", "hop_s", "n_below", "q_clutch", "q_rest")})
            dc = det.calibrate(*cal[cond])
            de, dfl = det.detections(y)
            R = replay(ends, lab, top1, de, dfl)
            C[cfg_name(g)] = {"cycles": cycle_metrics(seg, ends, R), "calibration": dc}
        if posthoc_cfg:                      # POST HOC (designed after the held-out results of the frozen systems were seen)
            for rw in (2, 3):
                C[f"posthoc:classifier_rw{rw}"] = {"cycles": cycle_metrics(seg, ends, replay(ends, lab, top1, release_windows=rw))}
            det = EnvelopeReleaseDetector(FS, **{k: posthoc_cfg[k] for k in ("env_s", "hop_s", "n_below", "q_clutch", "q_rest")})
            dc = det.calibrate(*cal[cond])
            de, dfl = det.detections(y)
            R = replay(ends, lab, top1, de, dfl, release_windows=3 if dc["separable"] else 1)
            C["posthoc:OR_rw3_if_separable"] = {"cycles": cycle_metrics(seg, ends, R), "calibration": dc}
        res["conditions"][cond] = C
    res["seconds"] = round(time.time() - t0, 1)
    return res


def agg(rows, cond, system, _sub=False) -> dict:
    cyc = [c for r in rows for c in r["conditions"][cond][system]["cycles"]]
    eng = [c for c in cyc if c.get("engaged")]
    lat = np.array([c["latency_s"] for c in eng if "latency_s" in c])
    exp_min = sum(c.get("engaged_s", 0.0) for c in cyc) / 60
    prem = sum(c.get("premature_stops", 0) for c in cyc)
    o = {"cycles": len(cyc), "engaged_at_release": len(eng), "missing_within_1s": sum(1 for c in eng if c.get("missing")),
         "latency_median_s": float(np.median(lat)) if len(lat) else None, "latency_p95_s": float(np.percentile(lat, 95)) if len(lat) else None,
         "latency_max_s": float(lat.max()) if len(lat) else None, "premature_stops": prem, "engaged_minutes": exp_min,
         "premature_stops_per_engaged_min": prem / exp_min if exp_min else None,
         "share_over_100ms": float(np.mean(lat > 0.1)) if len(lat) else None,
         "stopped_by_detector": sum(1 for c in eng if c.get("source") == "detector")}
    if "calibration" in rows[0]["conditions"][cond][system]:
        cals = [r["conditions"][cond][system]["calibration"] for r in rows]
        o["sessions_not_separable"] = sum(1 for c in cals if not c["separable"])
        sep = [r for r in rows if r["conditions"][cond][system]["calibration"]["separable"]]
        if not _sub and sep:                 # same system, only sessions whose detector calibration was separable
            o["separable_sessions_only"] = {k: v for k, v in agg(sep, cond, system, True).items() if k != "separable_sessions_only"}
            o["separable_sessions_only"]["participants"] = [r["participant"] for r in sep]
            o["separable_sessions_only"]["classifier_only_same_sessions"] = {
                k: v for k, v in agg(sep, cond, "classifier_only", True).items()
                if k in ("latency_median_s", "latency_p95_s", "latency_max_s", "share_over_100ms", "premature_stops_per_engaged_min")}
    elif system == "classifier_only":
        cl = [c for c in eng if c.get("source") == "classifier"]
        if cl:
            o["hop_phase_s_median"] = float(np.median([c["hop_phase_s"] for c in cl]))
            o["extra_windows_hist"] = {str(k): sum(1 for c in cl if c["extra_windows"] == k) for k in sorted({c["extra_windows"] for c in cl})}
            o["clutch_fraction_at_flip_median"] = float(np.median([c["clutch_fraction_in_detecting_window"] for c in cl]))
            o["slowest"] = sorted(({"participant": r["participant"], "hold_s": c["hold_s"], "latency_s": c["latency_s"],
                                    "hop_phase_s": c["hop_phase_s"], "extra_windows": c["extra_windows"]}
                                   for r in rows for c in r["conditions"][cond][system]["cycles"] if c.get("source") == "classifier"),
                                  key=lambda d: -d["latency_s"])[:5]
        fi = [c["first_indication_s"] for c in cyc if c.get("first_indication_s") is not None]
        o["first_indication_median_s"] = float(np.median(fi)) if fi else None
        o["first_indication_p95_s"] = float(np.percentile(fi, 95)) if fi else None
        o["first_indication_available"] = len(fi)
        d = [v for r in rows for v in r["conditions"][cond][system]["dispatch_s"]]
        o["dispatch_s_median"] = float(np.median(d)) if d else None
        o["dispatch_s_max"] = float(np.max(d)) if d else None
    return o


def select(dev_rows) -> dict:
    base = agg(dev_rows, "same_day", "classifier_only")
    cand = {}
    for g in GRID:
        a = agg(dev_rows, "same_day", cfg_name(g))
        a["eligible"] = (a["premature_stops_per_engaged_min"] is not None and base["premature_stops_per_engaged_min"] is not None
                         and a["premature_stops_per_engaged_min"] <= base["premature_stops_per_engaged_min"] + FALSE_STOP_MARGIN_PER_MIN
                         and a["missing_within_1s"] <= base["missing_within_1s"])
        cand[cfg_name(g)] = a
    elig = [k for k, v in cand.items() if v["eligible"] and v["latency_p95_s"] is not None]
    best = min(elig, key=lambda k: (cand[k]["latency_p95_s"], cand[k]["premature_stops_per_engaged_min"])) if elig else None
    return {"selected": best, "config": next((g for g in GRID if cfg_name(g) == best), None),
            "rule": f"lowest development same-day p95 release latency (classifier OR detector) among configurations with premature stops "
                    f"<= classifier-only + {FALSE_STOP_MARGIN_PER_MIN}/engaged min and no more missing stops",
            "baseline_dev": base, "candidates": {k: {kk: v[kk] for kk in ("latency_p95_s", "latency_max_s", "premature_stops_per_engaged_min",
                                                                            "missing_within_1s", "eligible")} for k, v in cand.items()}}


def processing_time() -> dict:
    """Per-window feature + LDA time, one window at a time (container CPU; NOT a Raspberry Pi)."""
    rng = np.random.default_rng(0)
    X = rng.normal(0, 20, (3000, 12))
    m = CalLDA().fit(rng.normal(0, 1, (800, 60)), np.repeat(list(GESTURES.values()), 100))
    ts = []
    for k in range(300):
        w = X[k * 5:k * 5 + WIN]
        t0 = time.perf_counter_ns()
        m.decision(td_features(w[None]))
        ts.append((time.perf_counter_ns() - t0) / 1e9)
    return {"median_s": float(np.median(ts)), "p99_s": float(np.percentile(ts, 99)), "platform": "cloud container CPU (not a Pi)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--heldout-root", required=True)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--reselect", action="store_true")
    a = ap.parse_args()
    dev, test = list(range(1, 11)), list(range(11, 21))
    with Pool(a.workers) as pool:
        frozen = json.loads(SEL_PATH.read_text()) if (SEL_PATH.exists() and not a.reselect) else None
        dev_rows = pool.map(job, [(a.root, p, GRID, frozen and frozen["config"]) for p in dev])
        if frozen:
            sel = frozen
        else:
            sel = select(dev_rows)
            sel.update(frozen_utc=_dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), participants=dev,
                       status="PROVISIONAL replay selection; spliced (instantaneous) releases; not an E1 threshold")
            SEL_PATH.write_text(json.dumps(sel, indent=1) + "\n")
            if sel["config"]:
                dev_rows = pool.map(job, [(a.root, p, GRID, sel["config"]) for p in dev])
        print("selection", sel["selected"], sel["frozen_utc"])
        test_rows = pool.map(job, [(a.heldout_root, p, [sel["config"]] if sel["config"] else [], sel["config"]) for p in test])
    systems = ["classifier_only"] + ([sel["selected"]] if sel["selected"] else []) + (list(POSTHOC) if sel["config"] else [])
    o = {"schema": "gesture-os/m11b-release-latency@1", "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "evidence": "GRABMyo v1.1.0 replay, spliced (instantaneous) releases; NOT E1 evidence; shadow mode (dispatcher disabled)",
         "events": RELEASE_EVENTS, "selection": sel, "processing_per_window": processing_time(), "executed_external_actions": 0,
         "groups": {}}
    for gname, rows in (("development_P1-10", dev_rows), ("heldout_P11-20", test_rows)):
        o["groups"][gname] = {c: {s: agg(rows, c, s) for s in systems} for c in CONDITIONS}
        o["groups"][gname]["calibration_margin_db"] = {c: [r["conditions"][c]["reference_indication_calibration"]["margin_db"] for r in rows]
                                                       for c in CONDITIONS}
    OUT_PATH.write_text(json.dumps(o, indent=1, default=float) + "\n")
    report(o)
    print("wrote", OUT_PATH, REPORT)


def _ms(v):
    return "–" if v is None else f"{v * 1000:.0f}"


def report(o):
    sel = o["selection"]
    L = ["# M11b clutch-release latency: decomposition and fast release detection (GRABMyo replay; generated by `python/tools/m11b_release_latency.py`)", "",
         "> **Software research, not E1 evidence.** Releases are splices: the hand_close EMG stops instantaneously at event 1. A real "
         "release decays over tens of milliseconds and may add movement artefacts, so detector latencies here are optimistic and false-stop "
         "behaviour is untested. Shadow mode: the receiver-confirmed stop (event 6) is not measurable; executed external actions = 0.", "",
         f"Detector configuration frozen on development participants 1-10 ({sel.get('frozen_utc')}): **{sel['selected']}** "
         f"(envelope window s, consecutive 10 ms evaluations below threshold, clutch/rest quantile). Rule: {sel['rule']}.", "",
         f"Processing per 200 ms window (features + LDA, one window at a time): median {o['processing_per_window']['median_s'] * 1e3:.2f} ms, "
         f"p99 {o['processing_per_window']['p99_s'] * 1e3:.2f} ms on {o['processing_per_window']['platform']}; not added to the replay times below.", ""]
    for gname in ("heldout_P11-20", "development_P1-10"):
        G = o["groups"][gname]
        L += [f"## {gname}" + (" (never used for any choice)" if gname.startswith("held") else ""), "",
              "| condition | system | cycles engaged at release | release → STOP median / p95 / max ms | > 100 ms | missing ≤ 1 s | premature stops / engaged min | stopped by detector | sessions not separable |",
              "|---|---|---:|---|---:|---:|---:|---:|---:|"]
        sep_rows = []
        for c in CONDITIONS:
            for s, v in G[c].items():
                if s == "calibration_margin_db":
                    continue
                name = {"classifier_only": "classifier only (M11 path)", "posthoc:classifier_rw2": "POST HOC classifier only, release = 2 windows",
                        "posthoc:classifier_rw3": "POST HOC classifier only, release = 3 windows",
                        "posthoc:OR_rw3_if_separable": "POST HOC detector + classifier release 3 windows (1 if not separable)"}.get(
                    s, "classifier OR detector " + s)
                over = "–" if v["share_over_100ms"] is None else f"{100 * v['share_over_100ms']:.0f} %"
                prem = "–" if v["premature_stops_per_engaged_min"] is None else f"{v['premature_stops_per_engaged_min']:.2f}"
                L.append(f"| {c} | {name} | {v['engaged_at_release']}/{v['cycles']} | {_ms(v['latency_median_s'])} / {_ms(v['latency_p95_s'])} / "
                         f"{_ms(v['latency_max_s'])} | {over} | {v['missing_within_1s']} | {prem} | {v['stopped_by_detector']} | "
                         f"{v.get('sessions_not_separable', '–')} |")
                so = v.get("separable_sessions_only")
                if so:
                    cb = so["classifier_only_same_sessions"]
                    so_over = "–" if so["share_over_100ms"] is None else f"{100 * so['share_over_100ms']:.0f} %"
                    sep_rows.append(f"| {c} | {name} | {len(so['participants'])} | {_ms(so['latency_median_s'])} / {_ms(so['latency_p95_s'])} / "
                                    f"{_ms(so['latency_max_s'])} | {_ms(cb['latency_median_s'])} / {_ms(cb['latency_p95_s'])} / {_ms(cb['latency_max_s'])} | "
                                    f"{so_over} |")
        if sep_rows:
            L += ["", "Sessions whose detector calibration was separable only (same participants, classifier-only path for comparison):", "",
                  "| condition | system | participants | release → STOP median / p95 / max ms | classifier only, same sessions | > 100 ms |",
                  "|---|---|---:|---|---|---:|"] + sep_rows
        b = G["same_day"]["classifier_only"]
        L += ["", f"Decomposition of the classifier path (same day): hop phase median {_ms(b.get('hop_phase_s_median'))} ms (uniform 0-50 ms expected); "
              f"extra 50 ms windows still labelled clutch after the first post-release window: {b.get('extra_windows_hist')}; "
              f"median share of pre-release (clutch) data in the window that flipped: {100 * (b.get('clutch_fraction_at_flip_median') or 0):.0f} %. "
              f"First indication (25 ms envelope, event 2): median {_ms(b['first_indication_median_s'])} ms, p95 {_ms(b['first_indication_p95_s'])} ms "
              f"({b['first_indication_available']} cycles). Dispatcher hand-off (event 4 → 5, disabled mode): median {b['dispatch_s_median'] * 1e6:.0f} µs, "
              f"max {b['dispatch_s_max'] * 1e6:.0f} µs.", "",
              "Slowest classifier releases (same day): " + "; ".join(f"P{d['participant']} {d['hold_s']} s hold: {d['latency_s'] * 1e3:.0f} ms "
                                                                     f"(hop {d['hop_phase_s'] * 1e3:.0f} ms + {d['extra_windows']} windows)" for d in b.get("slowest", [])) + ".",
              "", "Detector threshold margin (clutch 5th percentile over rest 95th percentile, 25 ms envelope), dB per participant: "
              + "; ".join(f"{c}: " + ", ".join(f"{m:.0f}" if m is not None else "–" for m in G["calibration_margin_db"][c]) for c in CONDITIONS) + ".", ""]
    L += ["POST HOC rows were designed after the held-out results of the frozen systems had been seen (motivated by the premature "
          "stops of the classifier path); they use the frozen detector configuration and are exploratory, not a frozen selection.", "",
          "## Events and what this replay can say", "",
          "| event | replay definition | measured here | real-system instrument |", "|---|---|---|---|",
          "| 1 physical release | end of the spliced hand_close segment | exact but instantaneous (optimistic) | independent reference on its own clock (force/contact sensor on a separate battery logger with sync pulses, or ≥ 120 fps video), subject to the safety review |",
          "| 2 first indication | 25 ms causal envelope below the session threshold | yes | same analysis on recorded raw EMG |",
          "| 3 software detection | classifier: end of the first non-clutch window; detector: its evaluation time | yes (window-end time; processing reported separately) | pipeline decision log |",
          "| 4 release decision | STOP emitted by InteractionManager | yes (same call as 3) | Command.t_decided_host_ns |",
          "| 5 receiver stop command | dispatcher hand-off in disabled mode | host-measured | dispatcher log + transport timestamps |",
          "| 6 receiver-confirmed stop | – | **NOT MEASURABLE** in shadow mode | receiver acknowledgement with its own timestamp; needs a receiver and a reviewed E1b external-action gate |", "",
          "The approved A6 target (≤ 100 ms) runs from detected release (3/4) to the receiver-confirmed stop (6). Software 4 → 5 is far below it; "
          "5 → 6 is unmeasured, so **A6 is NOT DEMONSTRATED**. Physical release → detection (1 → 3) is outside that target and is reported above.", ""]
    REPORT.write_text("\n".join(L))


def report_only():
    report(json.loads(OUT_PATH.read_text()))


if __name__ == "__main__":
    if sys.argv[1:] == ["--report-only"]:
        report_only()
    else:
        main()
