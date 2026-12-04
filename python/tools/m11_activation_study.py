"""M11 activation-strategy comparison A-D on GRABMyo replay (software research only; NOT E1 evidence; dispatcher DISABLED).

  python tools/m11_activation_study.py --root <GRABMyo P1-10> --heldout-root <P11-20> --nonvocab-root <dir> [--cache-dir D] [--reselect]
  python tools/m11_activation_study.py ... --dev-only      (development participants only; freezes and writes nothing)

--nonvocab-root holds gestures 2, 5, 7, 13, 14, trials 4-7, sessions 2 and 3.

Strategies (gesture_os/rt/activation.py). Downstream of arming they are identical: the M10 frozen safeguards (top-1 posterior
>= 0.9 else reject, 5 confirmation windows, one-shot) and the M10 clutch/stop logic.
  A  hand_open held >= hold_s, sustained confirm_s with >= 80 % matching windows, then released to rest within 1.5 s
     (hold tolerance tol windows; 3 transition windows tolerated during the release; release = 3 consecutive quiet windows)
  B  two-stage: hand_open held >= h, rest >= 0.15 s, then a second gesture held >= h within window_s
     B-double: the second gesture is hand_open again. B-close: the second gesture is hand_close.
  C  hand_open held >= hold_s + IMU confirmation within +/- 0.5 s. GRABMyo has no IMU. Selection uses the EMG part with an
     oracle IMU; detection probability and false-event rates are ASSUMED (sensitivity grid, labelled)
  D  control: the M10 frozen configuration (built-in hold 0.4 s, conf 0.8)

Decoder: 12 monopolar wrist channels; causal 20-450 Hz 4th-order Butterworth from zero state; 200 ms windows / 50 ms hop;
TD features; CalLDA (shrinkage 0.1, uniform priors); 8 classes incl. rest. Trained on day 8 (session 2) runs 1-3.

Conditions:
  same_day         streams from day 8 runs 4-7
  redonned_stale   streams from day 29 (session 3) runs 4-7, day-8 decoder unchanged
  redonned_k1      the same day-29 streams, decoder = weighted fit (day-8 data w = 0.5 + day-29 trial 1 of each class, w = 1).
                   This is the M10 frozen mono12 k = 1 rule; quick calibration P2 remains NOT DEMONSTRATED.

Streams per participant and condition:
  * Episode streams, one per activation form. Each run has 6 command episodes:
      rest 1.5 s | activation form | rest 1.0 s | gesture 5 s | rest 2.0 s
    The episode gestures are the 5 discrete commands and the clutch (hand_close). Forms:
      hold08 (D, C)     hand_open 0.8 s
      hold20 (A)        hand_open 2.0 s
      double (B-double) hand_open 0.8 s | rest 0.6 s | hand_open 0.8 s
      openclose (B-close) hand_open 0.8 s | rest 0.6 s | hand_close 0.8 s
    The episode order is identical across forms (same seed).
  * One background stream. Nobody intends to activate; every activation and command in it is unintended. Each run has 15
    items, each framed as rest 2 s | item | rest 2 s:
      - the 6 vocabulary gestures performed without intent (5 s);
      - prolonged hand_open (5 s, the full trial);
      - brief hand_open of 0.2 s, 0.6 s and 0.8 s (aborted or incidental openings: the cancel test);
      - non-vocabulary hand movements 2, 5, 7;
      - arm-movement proxy: forearm supination 13 and pronation 14.
  * Activation and brief-opening slices come cyclically from the steady part (from 0.2 s) of that run's single hand_open
    trial. Rest is cut cyclically from that run's single rest trial. EMG is therefore REUSED within a run. Slices have no
    natural onset or offset, and every boundary is spliced.

Selection (declared before any evaluation; frozen to web/samples/m11_activation_selection.json before the held-out test):
for each family (A, B-double, B-close, C), on DEVELOPMENT participants 1-10 in the same_day condition, keep configurations
whose episode success is >= 0.9 x D's development success. For C the success used is the oracle-IMU success x 0.95, the
ASSUMED detection probability. Among them, choose the fewest background unintended activations per replayed hour. For C this
is EMG candidates per hour, i.e. the activations if every candidate met a false IMU event. Ties go to higher success, then
the shorter designed contraction, then grid order.
Rule revision 2 was made after the first development pass, before any held-out data were touched. That pass used hold
tolerance 1 and cancelled on any other gesture during release or gap, and no A or B configuration met the success
constraint: most failures were the 3 transition windows that straddle a release. Revision 2 changes three things: A and B
tolerate 3 transition windows (window/hop - 1), hold tolerance {1, 2} joins the grid, and a family with no configuration
meeting the constraint takes its highest-success configuration, flagged success_constraint_met = false.
The selected parameters are PROVISIONAL starting points for E1b shadow mode, NOT final thresholds.
TEST = held-out participants 11-20, used for no choice, all three conditions.
"""
from __future__ import annotations
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m8_grabmyo_baseline import GESTURES, FS  # noqa: E402
from m10_interaction_replay import wrist, ACTIONS, EPISODE_GESTURES  # noqa: E402
from gesture_os.rt.interaction import InteractionManager, InteractionConfig  # noqa: E402
from gesture_os.rt.pipeline import WindowDecision  # noqa: E402
from gesture_os.rt.actions import ActionDispatcher  # noqa: E402
from gesture_os.rt.activation import (SustainedConfirmActivation, TwoStageActivation, ImuConfirmedActivation,  # noqa: E402
                                      builtin_hold_description)
from gesture_os.sensing.emg_baseline import td_features  # noqa: E402
from gesture_os.sensing.calibration import CalLDA  # noqa: E402

WIN, HOP = int(0.2 * FS), int(0.05 * FS)
SOS = butter(4, [20.0, 450.0], btype="bandpass", fs=FS, output="sos")
GID = {v: k for k, v in GESTURES.items()}
NV_HAND, NV_ARM = (2, 5, 7), (13, 14)
NV_NAMES = {2: "thumb_adduction", 5: "thumb_index_extension", 7: "index_middle_extension", 13: "forearm_supination", 14: "forearm_pronation"}
FORMS = ("hold08", "hold20", "double", "openclose")
CONDITIONS = ("same_day", "redonned_stale", "redonned_k1")
MIN_POSTERIOR = 0.9                       # M10 frozen rejection
K1_OLD_WEIGHT = 0.5                       # M10 frozen mono12 k = 1 weighted rule
C_WINDOW_S = 0.5                          # ASSUMED IMU confirmation window for selection
C_PD_SELECTION = 0.95                     # ASSUMED IMU detection probability for selection
IMU_ASSUMPTIONS = {"p_detect": (0.90, 0.95, 0.99), "false_events_per_h_background": (6.0, 60.0, 360.0),
                   "false_events_per_h_arm_movement": (360.0, 3600.0), "window_s": (0.25, 0.5, 1.0)}
SEL_PATH = ROOT / "web/samples/m11_activation_selection.json"
OUT_PATH = ROOT / "web/samples/m11_activation_study.json"
REPORT = ROOT / "docs/reports/m11-activation-study.md"


# ----------------------------------------------------------------------------- signal -> decisions
def filt(x: np.ndarray) -> np.ndarray:
    return sosfilt(SOS, np.asarray(x, float), axis=0)          # zero initial state = the causal StreamingFilter from t = 0


def window_features(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Features of every window ending at WIN, WIN+HOP, ... (exclusive end indices), as the rt Windower emits them."""
    ends = np.arange(WIN, len(y) + 1, HOP)
    out = []
    for i in range(0, len(ends), 1500):
        e = ends[i:i + 1500]
        out.append(td_features(y[e[:, None] - WIN + np.arange(WIN)[None]]))
    return (np.concatenate(out) if out else np.zeros((0, 60))), ends


def trial_features(root: Path, s: int, p: int, g: int, t: int) -> np.ndarray:
    return window_features(filt(wrist(root, s, p, g, t))[int(0.5 * FS):])[0]


def training_set(root: Path, s: int, p: int, trials) -> tuple[np.ndarray, np.ndarray]:
    X, y = [], []
    for g, name in GESTURES.items():
        for t in trials:
            f = trial_features(root, s, p, g, t)
            X.append(f); y += [name] * len(f)
    return np.concatenate(X), np.array(y)


def posteriors(model: CalLDA, F: np.ndarray) -> np.ndarray:
    d = model.decision(F)
    P = np.exp(d - d.max(1, keepdims=True))
    return (P / P.sum(1, keepdims=True)).astype(np.float32)


# ----------------------------------------------------------------------------- composition
class Composer:
    def __init__(self):
        self.xs, self.labs, self.seg, self.pos = [], [], [], 0

    def add(self, x, lab, kind=None, name=None):
        a = self.pos
        self.xs.append(x); self.labs.append(np.full(len(x), lab, object)); self.pos += len(x)
        if kind:
            self.seg.append((kind, name, a, self.pos))
        return a, self.pos

    def mark(self, kind, name, a, b):
        self.seg.append((kind, name, a, b))

    def done(self):
        return np.concatenate(self.xs), np.concatenate(self.labs), self.seg


class Cyclic:
    """Cyclic slicer over a trial (from `start_s`); reuse within a run is reported."""

    def __init__(self, x, start_s):
        self.x, self.p = x[int(start_s * FS):], 0

    def take(self, sec):
        n, out = int(round(sec * FS)), []
        while n > 0:
            k = min(n, len(self.x) - self.p)
            out.append(self.x[self.p:self.p + k]); self.p = (self.p + k) % len(self.x); n -= k
        return np.concatenate(out)


def run_sources(root, nv_root, s, p, t):
    return {"rest": Cyclic(wrist(root, s, p, 17, t), 0.5), "open": Cyclic(wrist(root, s, p, 15, t), 0.2),
            "close": Cyclic(wrist(root, s, p, 16, t), 0.2)}


def episode_stream(root, nv_root, s, p, form):
    rng = np.random.default_rng(2000 + p)
    C = Composer()
    for t in (4, 5, 6, 7):
        src = run_sources(root, nv_root, s, p, t)
        for g in rng.permutation(np.array(EPISODE_GESTURES, dtype=object)):
            C.add(src["rest"].take(1.5), "rest")
            a0 = C.pos
            if form in ("hold08", "hold20"):
                C.add(src["open"].take(0.8 if form == "hold08" else 2.0), "hand_open")
            else:
                C.add(src["open"].take(0.8), "hand_open"); C.add(src["rest"].take(0.6), "rest")
                C.add(src["open" if form == "double" else "close"].take(0.8), "hand_open" if form == "double" else "hand_close")
            C.mark("activation", g, a0, C.pos)
            C.add(src["rest"].take(1.0), "rest")
            C.add(wrist(root, s, p, GID[g], t), g, "gesture", g)
            C.add(src["rest"].take(2.0), "rest")
            C.mark("episode", g, a0, C.pos)
    return C.done()


def background_stream(root, nv_root, s, p):
    rng = np.random.default_rng(3000 + p)
    C = Composer()
    items = ([("vocab", g) for g in EPISODE_GESTURES] + [("open_prolonged", None)] + [("open_brief", d) for d in (0.2, 0.6, 0.8)]
             + [("nonvocab_hand", g) for g in NV_HAND] + [("arm_movement", g) for g in NV_ARM])
    for t in (4, 5, 6, 7):
        src = run_sources(root, nv_root, s, p, t)
        for j in rng.permutation(len(items)):
            kind, v = items[j]
            C.add(src["rest"].take(2.0), "rest")
            if kind == "vocab":
                C.add(wrist(root, s, p, GID[v], t), v, "bg", f"vocab:{v}")
            elif kind == "open_prolonged":
                C.add(wrist(root, s, p, 15, t), "hand_open", "bg", "open_prolonged")
            elif kind == "open_brief":
                C.add(src["open"].take(v), "hand_open", "bg", f"open_brief_{v}")
            else:
                C.add(wrist(nv_root, s, p, v, t), f"nv_{NV_NAMES[v]}", "bg", f"{kind}:{NV_NAMES[v]}")
            C.add(src["rest"].take(2.0), "rest")
    return C.done()


def participant_data(root, nv_root, p, cache: Path | None) -> dict:
    if cache and cache.exists():
        return np.load(cache, allow_pickle=True).item()
    Xo, yo = training_set(root, 2, p, (1, 2, 3))
    models = {"same_day": CalLDA().fit(Xo, yo), "redonned_stale": None}
    models["redonned_stale"] = models["same_day"]
    Xc, yc = training_set(root, 3, p, (1,))
    models["redonned_k1"] = CalLDA().fit(np.concatenate([Xo, Xc]), np.concatenate([yo, yc]),
                                         np.concatenate([np.full(len(Xo), K1_OLD_WEIGHT), np.ones(len(Xc))]))
    out = {"classes": models["same_day"].classes_, "streams": {}}
    for sess, conds in ((2, ("same_day",)), (3, ("redonned_stale", "redonned_k1"))):
        streams = {"background": background_stream(root, nv_root, sess, p)}
        for f in FORMS:
            streams[f] = episode_stream(root, nv_root, sess, p, f)
        for name, (x, lab, seg) in streams.items():
            F, ends = window_features(filt(x))
            for c in conds:
                out["streams"][(c, name)] = {"P": posteriors(models[c], F), "ends": ends, "truth": lab[ends - 1],
                                             "n_samples": len(x), "seg": seg}
    if cache:
        np.save(cache, np.array(out, dtype=object))
    return out


# ----------------------------------------------------------------------------- strategies
def interaction_config(strategy_family: str) -> InteractionConfig:
    return InteractionConfig(activation_label="hand_open", clutch_label="hand_close", rest_label="rest", gesture_actions=ACTIONS,
                             confirm_windows=5, auto_disarm_after_actions=1, post_activation_quiet=strategy_family != "D")


def grid():
    yield "D", {}, "hold08"
    for tol in (1, 2):
        for h in (0.6, 0.8, 1.0, 1.2):
            for c in (0.2, 0.4):
                yield "A", {"hold_s": h, "confirm_s": c, "tol": tol}, "hold20"
        for second, form in (("hand_open", "double"), ("hand_close", "openclose")):
            for h in (0.3, 0.4, 0.5):
                for w in (1.5, 2.5):
                    yield ("B-double" if second == "hand_open" else "B-close"), {"second": second, "hold_s": h, "window_s": w, "tol": tol}, form
        for h in (0.3, 0.4, 0.6):
            yield "C", {"hold_s": h, "tol": tol}, "hold08"


def make_strategy(fam, hp, window_s=C_WINDOW_S):
    if fam == "D":
        return None
    tol = int(hp.get("tol", 1))
    if fam == "A":
        return SustainedConfirmActivation("hand_open", hold_s=hp["hold_s"], confirm_s=hp["confirm_s"], confirm_frac=0.8, release_within_s=1.5,
                                          tolerance_windows=tol)
    if fam.startswith("B"):
        return TwoStageActivation("hand_open", hp["second"], hold1_s=hp["hold_s"], hold2_s=hp["hold_s"], gap_min_s=0.15, window_s=hp["window_s"],
                                  tolerance_windows=tol)
    return ImuConfirmedActivation("hand_open", hold_s=hp["hold_s"], window_s=window_s, tolerance_windows=tol)


def cname(fam, hp):
    return fam + "|" + ",".join(f"{k}={v}" for k, v in sorted(hp.items()))


def describe(fam, hp):
    st = make_strategy(fam, hp)
    return builtin_hold_description(0.4, 0.8) if st is None else st.describe()


def replay(S: dict, classes, fam, hp, imu: np.ndarray | None = None) -> dict:
    P = S["P"]
    i = P.argmax(1)
    top1 = P[np.arange(len(P)), i]
    lab = classes[i].astype(object)
    lab[top1 < MIN_POSTERIOR] = "reject"
    t_ns = np.round(S["ends"] * (1e9 / FS)).astype(np.int64)
    strat = make_strategy(fam, hp)
    im, disp = InteractionManager(interaction_config(fam), activation=strat), ActionDispatcher("disabled")
    states, cmds, arms, stops = [], [], [], []
    imu = np.zeros(len(P), bool) if imu is None else imu
    for k in range(len(P)):
        states.append(im.state)
        for c in im.update(WindowDecision(lab[k], float(top1[k]), int(t_ns[k]), 0, {}), imu_event=bool(imu[k])):
            disp.dispatch(c)
            e = int(S["ends"][k])
            if c.kind in ("action", "start_continuous"):
                cmds.append((e, c.label, c.kind))
            elif c.kind == "stop":
                stops.append(e)
            elif c.kind == "state" and c.name == "ARMED" and im.log[-1]["why"] == "deliberate activation":
                arms.append(e)
    ev = [(int(round(tn * FS / 1e9)), w) for tn, w in (strat.events if strat else [])]
    return {"states": np.array(states), "cmds": cmds, "arms": arms, "stops": stops, "events": ev, "counts": disp.counts(),
            "rejected_fraction": float(np.mean(lab == "reject"))}


def oracle_imu(S: dict, form_onset_offset_s: float = 0.4) -> np.ndarray:
    """ASSUMED intended IMU confirmation: one event at the first window ending >= activation onset + 0.4 s."""
    imu = np.zeros(len(S["ends"]), bool)
    for kind, _, a, b in S["seg"]:
        if kind == "activation":
            k = int(np.searchsorted(S["ends"], a + form_onset_offset_s * FS))
            if k < len(imu):
                imu[k] = True
    return imu


def episode_metrics(S: dict, R: dict) -> dict:
    seg, ends, states = S["seg"], S["ends"], R["states"]
    acts = {(s[1], s[2]): s[3] for s in seg if s[0] == "activation"}
    gests = [(s[1], s[2], s[3]) for s in seg if s[0] == "gesture"]
    epis = [(s[1], s[2], s[3]) for s in seg if s[0] == "episode"]
    used, out = set(), {"episodes": 0, "success": 0, "attempts": 0, "activated": 0, "activation_latency_s": [], "command_latency_s": [],
                        "total_latency_s": [], "clutch_episodes": 0, "clutch_engaged": 0, "clutch_interruptions": 0,
                        "release_latency_s": [], "release_missing": 0, "engaged_at_release": 0}
    for g, e0, e1 in epis:
        out["episodes"] += 1
        a1 = acts[(g, e0)]
        g0, g1 = next((a, b) for gg, a, b in gests if gg == g and e0 <= a < e1)
        k0 = min(int(np.searchsorted(ends, e0)), len(ends) - 1)
        arm = next((a for a in R["arms"] if e0 <= a < g0), None)
        if states[k0] == "DISARMED":
            out["attempts"] += 1
            if arm is not None:
                out["activated"] += 1; out["activation_latency_s"].append((arm - e0) / FS)
        hit = [j for j, (i, l, _) in enumerate(R["cmds"]) if g0 <= i < e1 and l == g and j not in used]
        if hit:
            used.add(hit[0]); out["success"] += 1
            ci = R["cmds"][hit[0]][0]
            out["command_latency_s"].append((ci - g0) / FS)
            if arm is not None:
                out["total_latency_s"].append((ci - e0) / FS)
        if g == "hand_close":
            out["clutch_episodes"] += 1
            if hit:
                out["clutch_engaged"] += 1
                start = R["cmds"][hit[0]][0]
                st = [x for x in R["stops"] if start < x]
                out["clutch_interruptions"] += sum(x < g1 for x in st)
                # engaged at release: last start_continuous before g1 is after the last stop before g1
                starts = [i for i, l, k in R["cmds"] if k == "start_continuous" and start <= i < g1]
                last_stop_before = max([x for x in st if x < g1], default=-1)
                if starts and max(starts) > last_stop_before:
                    out["engaged_at_release"] += 1
                    after = [x for x in st if x >= g1]
                    if after and after[0] - g1 <= int(1.0 * FS):
                        out["release_latency_s"].append((after[0] - g1) / FS)
                    else:
                        out["release_missing"] += 1
    out["unintended_commands"] = len(R["cmds"]) - len(used)
    out["hours"] = S["n_samples"] / FS / 3600
    return out


def background_metrics(S: dict, R: dict, c_candidates: bool = False) -> dict:
    seg = [(s[1], s[2], s[3]) for s in S["seg"] if s[0] == "bg"]
    hop_h = HOP / FS / 3600

    def cat(i):
        for name, a, b in seg:
            if a <= i < b + int(1.0 * FS):
                return name
        return "rest"
    by = {}
    for a in R["arms"]:
        by[cat(a)] = by.get(cat(a), 0) + 1
    cmds = {}
    for i, _, _ in R["cmds"]:
        cmds[cat(i)] = cmds.get(cat(i), 0) + 1
    brief = {}
    for name, a, b in seg:
        if name.startswith("open_brief") or name == "open_prolonged":
            k0 = min(int(np.searchsorted(S["ends"], a)), len(S["ends"]) - 1)
            if R["states"][k0] != "DISARMED":
                continue
            r = brief.setdefault(name, [0, 0])
            r[0] += 1; r[1] += any(a <= x < b + int(1.0 * FS) for x in R["arms"])
    out = {"hours": S["n_samples"] / FS / 3600, "disarmed_hours": float(np.sum(R["states"] == "DISARMED")) * hop_h,
           "unintended_activations": len(R["arms"]), "unintended_activations_by_category": by,
           "unintended_commands": len(R["cmds"]), "unintended_commands_by_category": cmds,
           "armed_after_aborted_or_incidental_opening": {k: {"segments": v[0], "armed": v[1]} for k, v in brief.items()},
           "rejected_fraction": R["rejected_fraction"]}
    if c_candidates:
        cands = [cat(i) for i, w in R["events"] if w == "candidate"]
        out["c_candidates"] = len(cands)
        out["c_candidates_by_category"] = {k: cands.count(k) for k in sorted(set(cands))}
    return out


def evaluate(D: dict, fam, hp, form, cond) -> dict:
    cls = D["classes"]
    Se, Sb = D["streams"][(cond, form)], D["streams"][(cond, "background")]
    imu = oracle_imu(Se) if fam == "C" else None
    ep = episode_metrics(Se, replay(Se, cls, fam, hp, imu))
    # background: C with no IMU events at all (counts EMG candidates) and with an IMU event in every window (worst case)
    Rb = replay(Sb, cls, fam, hp)
    bg = background_metrics(Sb, Rb, c_candidates=fam == "C")
    if fam == "C":
        Rw = replay(Sb, cls, fam, hp, np.ones(len(Sb["ends"]), bool))
        w = background_metrics(Sb, Rw)
        bg["c_worst_case_every_candidate_confirmed"] = {"unintended_activations": w["unintended_activations"],
                                                        "unintended_commands": w["unintended_commands"]}
    return {"episodes": ep, "background": bg, "executed_external_actions": 0}


# ----------------------------------------------------------------------------- aggregation
def _pct(v, q):
    return float(np.percentile(v, q)) if v else None


def aggregate(rows: list[dict], fam: str) -> dict:
    E = [r["episodes"] for r in rows]; B = [r["background"] for r in rows]
    s = lambda key, L: sum(x[key] for x in L)  # noqa: E731
    lat = lambda key: [v for x in E for v in x[key]]  # noqa: E731
    bh, dh = s("hours", B), s("disarmed_hours", B)
    by = {}
    for b in B:
        for k, v in b["unintended_activations_by_category"].items():
            by[k] = by.get(k, 0) + v
    brief = {}
    for b in B:
        for k, v in b["armed_after_aborted_or_incidental_opening"].items():
            r = brief.setdefault(k, [0, 0]); r[0] += v["segments"]; r[1] += v["armed"]
    per_success = [x["success"] / x["episodes"] for x in E]
    out = {"participants": len(rows), "episodes": s("episodes", E), "success_fraction": s("success", E) / s("episodes", E),
           "success_fraction_min_participant": min(per_success), "success_fraction_max_participant": max(per_success),
           "activation_attempts": s("attempts", E), "activation_fraction": s("activated", E) / max(s("attempts", E), 1),
           "activation_latency_s_median": _pct(lat("activation_latency_s"), 50), "activation_latency_s_p95": _pct(lat("activation_latency_s"), 95),
           "command_latency_s_median": _pct(lat("command_latency_s"), 50), "total_latency_s_median": _pct(lat("total_latency_s"), 50),
           "total_latency_s_p95": _pct(lat("total_latency_s"), 95),
           "episode_stream_unintended_commands_per_h": s("unintended_commands", E) / s("hours", E),
           "clutch_episodes": s("clutch_episodes", E), "clutch_engaged": s("clutch_engaged", E), "clutch_interruptions": s("clutch_interruptions", E),
           "clutch_engaged_at_release": s("engaged_at_release", E), "release_missing_within_1s": s("release_missing", E),
           "release_latency_s_median": _pct(lat("release_latency_s"), 50), "release_latency_s_p95": _pct(lat("release_latency_s"), 95),
           "release_latency_s_max": max(lat("release_latency_s")) if lat("release_latency_s") else None,
           "background_hours": bh, "background_disarmed_hours": dh,
           "unintended_activations": s("unintended_activations", B), "unintended_activations_per_h": s("unintended_activations", B) / bh,
           "unintended_activations_per_disarmed_h": s("unintended_activations", B) / dh if dh else None,
           "unintended_activations_by_category": dict(sorted(by.items())),
           "unintended_commands_background": s("unintended_commands", B), "unintended_commands_background_per_h": s("unintended_commands", B) / bh,
           "participants_with_zero_background_activations": sum(b["unintended_activations"] == 0 for b in B),
           "armed_after_aborted_or_incidental_opening": {k: {"segments": v[0], "armed": v[1], "fraction": v[1] / v[0] if v[0] else None}
                                                         for k, v in sorted(brief.items())},
           "executed_external_actions": sum(r["executed_external_actions"] for r in rows)}
    if fam == "C":
        out["c_candidates"] = s("c_candidates", B)
        out["c_candidates_per_h"] = out["c_candidates"] / bh
        cc = {}
        for b in B:
            for k, v in b["c_candidates_by_category"].items():
                cc[k] = cc.get(k, 0) + v
        out["c_candidates_by_category"] = dict(sorted(cc.items()))
        wc = [b["c_worst_case_every_candidate_confirmed"] for b in B]
        out["c_worst_case_activations_per_h"] = sum(w["unintended_activations"] for w in wc) / bh
        out["c_worst_case_commands_per_h"] = sum(w["unintended_commands"] for w in wc) / bh
        out["c_commands_per_activation_worst_case"] = (sum(w["unintended_commands"] for w in wc) / max(sum(w["unintended_activations"] for w in wc), 1))
    return out


def imu_sensitivity(agg: dict) -> list[dict]:
    """First-order expected activations for C under ASSUMED IMU behaviour. Each EMG candidate arms when at least one false
    IMU event (Poisson, rate lambda) falls in its +/- W window. The sum over candidates is an upper bound, because a candidate
    that arms prevents later candidates while ARMED. Success = oracle-IMU success x p_detect (no retries modelled)."""
    out, bh = [], agg["background_hours"]
    cats = agg["c_candidates_by_category"]
    n_arm = sum(v for k, v in cats.items() if k.startswith("arm_movement"))
    n_other = agg["c_candidates"] - n_arm
    for W in IMU_ASSUMPTIONS["window_s"]:
        for lb in IMU_ASSUMPTIONS["false_events_per_h_background"]:
            for lm in IMU_ASSUMPTIONS["false_events_per_h_arm_movement"]:
                exp_act = n_other * (1 - math.exp(-lb * 2 * W / 3600)) + n_arm * (1 - math.exp(-lm * 2 * W / 3600))
                out.append({"window_s": W, "false_imu_per_h_background": lb, "false_imu_per_h_arm_movement": lm,
                            "expected_unintended_activations_per_h_upper": exp_act / bh,
                            "expected_unintended_commands_per_h_upper": exp_act / bh * agg["c_commands_per_activation_worst_case"],
                            "success_fraction_by_p_detect": {str(pd): agg["success_fraction"] * pd for pd in IMU_ASSUMPTIONS["p_detect"]}})
    return out


# ----------------------------------------------------------------------------- selection
def effort_s(fam, hp):
    return describe(fam, hp)["designed_min_sustained_contraction_s"]


def select(dev: dict) -> dict:
    d_succ = dev[cname("D", {})]["success_fraction"]
    order = {cname(f, h): i for i, (f, h, _) in enumerate(grid())}
    sel, met = {"D": cname("D", {})}, {}
    for fam in ("A", "B-double", "B-close", "C"):
        cands = [(f, h) for f, h, _ in grid() if f == fam]
        def succ(k):
            return dev[k]["success_fraction"] * (C_PD_SELECTION if fam == "C" else 1.0)
        def harm(k):
            return dev[k]["c_candidates_per_h"] if fam == "C" else dev[k]["unintended_activations_per_h"]
        ok = [cname(f, h) for f, h in cands if succ(cname(f, h)) >= 0.9 * d_succ]
        if not ok:                                   # rule revision 2 fallback: highest success, flagged
            sel[fam] = max((cname(f, h) for f, h in cands), key=lambda k: (succ(k), -harm(k), -order[k]))
            met[fam] = False
            continue
        met[fam] = True
        sel[fam] = min(ok, key=lambda k: (harm(k), -succ(k), effort_s(*next((f, h) for f, h, _ in grid() if cname(f, h) == k)), order[k]))
    return sel, met


# ----------------------------------------------------------------------------- main
def run_group(Ds: dict, configs, conds) -> dict:
    res = {}
    for fam, hp, form in configs:
        for cond in conds:
            rows = [evaluate(D, fam, hp, form, cond) for D in Ds.values()]
            res[(cname(fam, hp), cond)] = {"agg": aggregate(rows, fam), "per_participant": {
                f"P{p}": {"success": r["episodes"]["success"], "episodes": r["episodes"]["episodes"],
                          "background_unintended_activations": r["background"]["unintended_activations"],
                          "background_unintended_commands": r["background"]["unintended_commands"]} for p, r in zip(Ds, rows)}}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--heldout-root", required=True); ap.add_argument("--nonvocab-root", required=True)
    ap.add_argument("--cache-dir"); ap.add_argument("--reselect", action="store_true")
    ap.add_argument("--dev-only", action="store_true", help="development participants only; prints, freezes nothing, writes nothing")
    a = ap.parse_args()
    t0 = time.time()
    cd = Path(a.cache_dir) if a.cache_dir else None
    if cd:
        cd.mkdir(parents=True, exist_ok=True)
    nv = Path(a.nonvocab_root)
    DEV, HO = range(1, 11), range(11, 21)
    Ddev = {p: participant_data(Path(a.root), nv, p, cd / f"m11_act_p{p}.npy" if cd else None) for p in DEV}
    print(f"dev data {time.time() - t0:.0f}s", flush=True)
    G = list(grid())
    dev = run_group(Ddev, G, CONDITIONS)
    dev_same = {k[0]: v["agg"] for k, v in dev.items() if k[1] == "same_day"}
    sel, met = select(dev_same)
    if a.dev_only:
        for k, g in sorted(dev_same.items()):
            print(f"{k:55s} succ {g['success_fraction']:.3f} (min {g['success_fraction_min_participant']:.2f}) act/h {g['unintended_activations_per_h']:6.1f} "
                  f"cmd/h {g['unintended_commands_background_per_h']:6.1f} cand/h {g.get('c_candidates_per_h', float('nan')):6.1f} "
                  f"brief {json.dumps({k2: v['armed'] for k2, v in g['armed_after_aborted_or_incidental_opening'].items()})}")
        print("would select:", sel, "constraint met:", met)
        return
    if SEL_PATH.exists() and not a.reselect:
        prev = json.loads(SEL_PATH.read_text())
        if prev["selected"] != sel:
            raise SystemExit("selection differs from the frozen selection; refusing (use --reselect, which is recorded)")
        sel_doc = prev
    else:
        sel_doc = {"frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "rule": __doc__.split("Selection (")[1].split("TEST =")[0].strip(), "selected": sel, "success_constraint_met": met,
                   "status": "PROVISIONAL: replay-selected starting points for E1b shadow mode; not final thresholds",
                   "dev_same_day": {f: dev_same[k] for f, k in sel.items() if k}, "reselected": bool(a.reselect and SEL_PATH.exists())}
        SEL_PATH.write_text(json.dumps(sel_doc, indent=1, default=float))
    print(f"selection frozen {sel}", flush=True)
    Dho = {p: participant_data(Path(a.heldout_root), nv, p, cd / f"m11_act_p{p}.npy" if cd else None) for p in HO}
    sel_cfgs = [(f, h, form) for f, h, form in G if cname(f, h) in sel.values()]
    test = run_group(Dho, sel_cfgs, CONDITIONS)
    fam_of = {v: k for k, v in sel.items() if v}
    out = {"schema": "gesture-os/m11-activation-study@1",
           "provenance": {"kind": "replay of public data", "dataset": "GRABMyo v1.1.0 (CC BY 4.0)", "evidence_level": "R0/replay",
                          "evidence": "software comparison of activation logic on spliced wet-electrode static holds; NOT E1 evidence; NOT an "
                                      "estimate of real-world accidental activations or actions; no daily activity; EMG reused within runs; "
                                      "C uses ASSUMED IMU behaviour"},
           "dispatcher_mode": "disabled", "method": __doc__, "selection": sel_doc,
           "strategies": {f: describe(*next((ff, h) for ff, h, _ in G if cname(ff, h) == k)) for f, k in sel.items() if k},
           "dev": {f"{k[0]} @ {k[1]}": v["agg"] for k, v in dev.items()},
           "test_heldout": {f"{fam_of[k[0]]} @ {k[1]}": {"config": k[0], **v} for k, v in test.items()},
           "imu_sensitivity_heldout": {cond: imu_sensitivity(test[(sel["C"], cond)]["agg"]) for cond in CONDITIONS} if sel.get("C") else None,
           "runtime_s": round(time.time() - t0, 1)}
    OUT_PATH.write_text(json.dumps(out, indent=1, default=float))
    report(out)


def _f(v, fmt="{:.2f}"):
    return "–" if v is None else fmt.format(v)


def report(o):
    T = o["test_heldout"]
    L = ["# M11 activation-strategy comparison (GRABMyo replay; generated by `python/tools/m11_activation_study.py`)", "",
         "> **Software research, not E1 evidence.** Streams are spliced from 5 s static holds with wet electrodes, seated. EMG is reused "
         "within each run, and there is no daily background activity. Strategy C uses ASSUMED IMU behaviour (GRABMyo has no IMU). "
         "The rates below are per replayed hour of composed data. They are **not** estimates of accidental activations or actions "
         "in use (A2). Every parameter is PROVISIONAL: thresholds are fixed only from E1b continuous recordings "
         "(`docs/m11/e1b-activation-protocol.md`). Dispatcher `disabled`: executed external actions = "
         f"{sum(v['agg']['executed_external_actions'] for v in T.values())}.", "",
         f"Selection (frozen {o['selection']['frozen_at']}, development participants 1–10, same-day; status {o['selection']['status']}):", ""]
    for f, k in o["selection"]["selected"].items():
        L.append(f"- **{f}**: `{k}`")
    L += ["", "## Held-out participants 11–20 (never used for any choice)", "",
          "| strategy @ condition | episodes succeeded (min participant) | activation from DISARMED | onset → command median (p95) s | background unintended activations / h (/ DISARMED h) | background unintended commands / h | participants with 0 background activations | clutch release median / max s, missing |",
          "|---|---:|---:|---|---:|---:|---:|---|"]
    for name, v in T.items():
        g = v["agg"]
        if name.startswith("C @"):
            ua = (f"EMG candidates {g['c_candidates_per_h']:.1f}; worst case {g['c_worst_case_activations_per_h']:.1f}; with IMU: "
                  "see the sensitivity table")
            uc = f"worst case {g['c_worst_case_commands_per_h']:.1f}"
        else:
            ua = f"{g['unintended_activations_per_h']:.1f} ({_f(g['unintended_activations_per_disarmed_h'], '{:.1f}')})"
            uc = f"{g['unintended_commands_background_per_h']:.1f}"
        zero = "n/a (needs IMU)" if name.startswith("C @") else f"{g['participants_with_zero_background_activations']}/{g['participants']}"
        L.append(f"| {name} | {100 * g['success_fraction']:.0f} % ({100 * g['success_fraction_min_participant']:.0f} %) | "
                 f"{100 * g['activation_fraction']:.0f} % of {g['activation_attempts']} | {_f(g['total_latency_s_median'])} ({_f(g['total_latency_s_p95'])}) | "
                 f"{ua} | {uc} | {zero} | "
                 f"{_f(g['release_latency_s_median'])} / {_f(g['release_latency_s_max'])}, {g['release_missing_within_1s']} |")
    L += ["", "C rows: success assumes every intended IMU confirmation is detected (oracle). Multiply by the assumed detection probability.",
          "", "### Where background activations came from (held-out, same-day)", "",
          "| strategy | " + " | ".join(["rest", "vocab", "prolonged open", "brief open", "non-vocab hand", "arm movement"]) + " |",
          "|---|" + "---:|" * 6]
    for name, v in T.items():
        if not name.endswith("same_day"):
            continue
        by = v["agg"]["c_candidates_by_category"] if name.startswith("C @") else v["agg"]["unintended_activations_by_category"]
        grp = lambda pre: sum(n for k, n in by.items() if k.startswith(pre))  # noqa: E731
        L.append(f"| {name.split(' @')[0]}{' (EMG candidates)' if name.startswith('C @') else ''} | {grp('rest')} | {grp('vocab')} | "
                 f"{grp('open_prolonged')} | {grp('open_brief')} | {grp('nonvocab_hand')} | {grp('arm_movement')} |")
    L += ["", "### Cancel test: armed after an aborted or incidental opening (held-out, same-day)", "",
          "| strategy | 0.2 s | 0.6 s | 0.8 s | prolonged 5 s |", "|---|---:|---:|---:|---:|"]
    for name, v in T.items():
        if name.endswith("same_day") and not name.startswith("C @"):
            b = v["agg"]["armed_after_aborted_or_incidental_opening"]
            cell = lambda k: f"{b[k]['armed']}/{b[k]['segments']}" if k in b else "–"  # noqa: E731
            L.append(f"| {name.split(' @')[0]} | {cell('open_brief_0.2')} | {cell('open_brief_0.6')} | {cell('open_brief_0.8')} | {cell('open_prolonged')} |")
    L += ["", "C never arms without an IMU confirmation. Its cancel behaviour is the IMU false-event rate.", "",
          "## Effort and complexity", "", "| strategy | movements per activation | designed minimum contraction s | states | tunable parameters | activation onset → ARMED median (p95) s, held-out same-day |",
          "|---|---:|---:|---:|---:|---|"]
    for f, d in o["strategies"].items():
        g = T[f"{f} @ same_day"]["agg"]
        L.append(f"| {f} | {d['movements_per_activation']} | {d['designed_min_sustained_contraction_s']:.1f} | {d['n_states']} | {d['n_tunable_parameters']} | "
                 f"{_f(g['activation_latency_s_median'])} ({_f(g['activation_latency_s_p95'])}) |")
    L += ["", "Replay activations are held for a fixed time (A: 2.0 s; B: 0.8 s + 0.6 s rest + 0.8 s; C and D: 0.8 s), and the strategy "
          "arms at its own completion point within that hold. A arms only after the release, so its measured onset → ARMED time and its "
          "total latency include the whole fixed 2.0 s hold. A user who releases on the 'confirmed' feedback would arm about "
          "1.0 s + release time after onset. B is measured to the end of its second hold."]
    if o["imu_sensitivity_heldout"]:
        L += ["", "## C under ASSUMED IMU behaviour (held-out, same-day; first-order upper bound)", "",
              "| window ± s | false IMU events / h (background) | false IMU events / h (arm movement) | expected unintended activations / h ≤ | expected unintended commands / h ≤ | success at p_detect 0.90 / 0.95 / 0.99 |",
              "|---:|---:|---:|---:|---:|---|"]
        for r in o["imu_sensitivity_heldout"]["same_day"]:
            sp = r["success_fraction_by_p_detect"]
            L.append(f"| {r['window_s']} | {r['false_imu_per_h_background']:.0f} | {r['false_imu_per_h_arm_movement']:.0f} | "
                     f"{r['expected_unintended_activations_per_h_upper']:.2f} | {r['expected_unintended_commands_per_h_upper']:.2f} | "
                     + " / ".join(f"{100 * sp[k]:.0f} %" for k in ("0.9", "0.95", "0.99")) + " |")
    L += ["", "## Development participants 1–10, every configuration (same-day)", "",
          "| configuration | success | unintended activations / h | C: EMG candidates / h | designed contraction s |", "|---|---:|---:|---:|---:|"]
    for k, g in o["dev"].items():
        if k.endswith("@ same_day"):
            cfg = k.split(" @")[0]
            eff = describe(cfg.split("|")[0], dict(_parse(cfg)))["designed_min_sustained_contraction_s"]
            L.append(f"| `{cfg}` | {100 * g['success_fraction']:.0f} % | {g['unintended_activations_per_h']:.1f} | "
                     f"{_f(g.get('c_candidates_per_h'), '{:.1f}')} | {eff:.1f} |")
    L += ["", "## Definitions", "",
          "- An episode **succeeds** when the intended command (or clutch start) occurs during its gesture or the rest that follows.",
          "- An **activation attempt** counts only when the system was DISARMED at the activation onset.",
          "- Every activation and command in the **background** stream is unintended.",
          "- **DISARMED h** is the background time the system spent DISARMED.",
          "- **Clutch release** is measured in decision time: from the end of the hand_close segment to the STOP command. "
          "Receiver-side A6 is not measurable in replay. *Missing* means the system was engaged at release and no STOP came within 1 s.",
          "- **Designed contraction** is the minimum sustained activation-gesture time the strategy requires.",
          "- The replay holds every activation for a fixed time. A real user releases on feedback, so A's release window (1.5 s) "
          "had to cover the fixed 2.0 s hold."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


def _parse(cfg: str):
    body = cfg.split("|", 1)[1]
    for kv in filter(None, body.split(",")):
        k, v = kv.split("=")
        try:
            yield k, float(v)
        except ValueError:
            yield k, v


def report_only():
    report(json.loads(OUT_PATH.read_text()))


if __name__ == "__main__":
    if sys.argv[1:] == ["--report-only"]:
        report_only()
    else:
        main()
