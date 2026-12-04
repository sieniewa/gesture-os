"""M11b unknown-gesture study on GRABMyo replay (software research only; NOT E1 evidence; dispatcher DISABLED).

  python tools/m11b_unknown_study.py --root <GRABMyo P1-10> --heldout-root <P11-20> --unknown-root <dir> [--cache-dir D] [--workers 4]
  python tools/m11b_unknown_study.py --report-only

--unknown-root holds the 9 GRABMyo non-vocabulary gestures (2, 3, 5, 6, 7, 8, 10, 13, 14), trials 1-7, sessions 2 and 3,
participants 1-20 (v1.1.0, checksums verified; spec/datasets.json).

Question: can unknown (non-vocabulary) movements be kept from producing external actions, including movement categories
never seen in training, after the band is removed and replaced?

Vocabulary: 8 classes (5 discrete commands, hand_open = activation, hand_close = clutch, rest). Decoder and features as in
M11: 12 monopolar wrist channels, causal 20-450 Hz filter, 200 ms / 50 ms windows, TD features, CalLDA.

Methods (window level; every threshold calibrated OUT-OF-FOLD on day-8 runs 1-3, leave one run out, to the same nominal
known-gesture false-rejection rate alpha; primary alpha = 0.05, declared before evaluation):
  none        no rejection
  post0.9     the M10 frozen posterior threshold (reference)
  A           confidence + Mahalanobis: posterior at alpha/2 OR pooled distance at alpha/2 (the M11 primary rule)
  B           explicit background class: CalLDA with one 'unk:<category>' sub-class per SEEN non-vocabulary category;
              reject when log max P(unk) - log max P(vocab) > tau (alpha)
  C:<kind>    open-set distance with NO unknown data (pooled / class-specific Mahalanobis / k-NN), threshold at alpha
  BC:<kind>   B at alpha/2 OR C:<kind> at alpha/2
Category folds (pre-registered): the 9 categories sorted by gesture number, fold f holds out positions f, f+3, f+6 entirely:
  fold 0 unseen {2, 6, 10}, fold 1 unseen {3, 7, 13}, fold 2 unseen {5, 8, 14}. B is trained on the 6 seen categories of
the fold. Unseen categories never enter any training, calibration or selection for that fold. Results for "unseen" pool
every category over the fold in which it was unseen; "seen" means a seen category's NEW trials (4-7).

Leakage control: within-participant decoders; development participants 1-10 make every choice, held-out 11-20 none.
Training/calibration = day-8 (session 2) runs 1-3; tests = runs 4-7 (no window of a training trial is ever tested, so
overlapping windows cannot leak); out-of-fold calibration folds are whole runs.
Conditions: same_day (day-8 runs 4-7); redonned_stale (day-29 runs 4-7, day-8 model and thresholds); redonned_k1 (day 29,
weighted refit with day-29 trial 1 of every vocabulary class, w(day 8) = 0.5, thresholds transferred). For B a second k1
variant also prompts the 6 seen background categories on day 29 (more calibration time; window level only).

Selection (development, same_day, frozen to web/samples/m11b_unknown_selection.json before any held-out evaluation): C* =
the open-set kind with the lowest mean unknown-window acceptance at alpha = 0.05 among kinds whose realized known FRR is
<= 2 alpha. The combined system D (directive §3D) is fixed by design: activation strategy A (M11 frozen) + BC* + release
confirmation of commands. Nothing else is selected.

Continuous episodes (spliced, as in M11, from runs 4-7 only; EMG reused within a run):
  intended   rest 1.5 | activation form | rest 1.0 | command gesture held 1.2 s | rest 2.0, 6 per run (5 commands + clutch).
             Commands are BRIEF (1.2 s) here, unlike M11 (5 s), so that release confirmation can be tested. Secondary:
             the same episodes with 5 s commands (M11-like; systems without command confirmation, forms hold08/hold20).
             Gesture-confirmation systems use episodes with "| rest 0.6 | hand_open 0.8" after every discrete command.
  background nobody intends anything: per run, vocabulary gestures without intent (5 s), prolonged and brief openings, and
             the 9 unknown categories (5 s each); each item framed by 2 s rest.
  intrusion  ARMED, then an unknown movement instead of a command: rest 1.5 | activation | rest 1.0 | unknown movement |
             rest 2.0, for every category, held fully (5 s) and briefly (1.2 s). Any command here is an accidental command
             while armed. Generated for the hold08 and hold20 forms.
Systems: activation strategy x rejection method x command confirmation (none / release: the command fires on release after
a brief hold / gesture: release, then an explicit open-hand confirmation within 2 s). Combined systems D1 (release) and D2
(gesture) = strategy A + BC* + confirmation; potential external actions are shadow commands
(dispatcher disabled, executed external actions = 0). IMU (strategy C) is ASSUMED: oracle IMU for intended episodes, no IMU
events in background (EMG candidates are reported).
"""
from __future__ import annotations
import argparse
import datetime as _dt
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m11_activation_study import (FS, HOP, GESTURES, GID, K1_OLD_WEIGHT, filt, window_features, trial_features,  # noqa: E402
                                  Composer, Cyclic, run_sources, make_strategy, oracle_imu, episode_metrics, background_metrics,
                                  _parse, SEL_PATH as M11_SEL_PATH)
from m10_interaction_replay import wrist, ACTIONS, EPISODE_GESTURES  # noqa: E402
from gesture_os.rt.interaction import InteractionManager, InteractionConfig  # noqa: E402
from gesture_os.rt.pipeline import WindowDecision  # noqa: E402
from gesture_os.rt.actions import ActionDispatcher  # noqa: E402
from gesture_os.sensing import rejection as RJ  # noqa: E402
from gesture_os.sensing.calibration import CalLDA, calibration_time_s, calibration_class  # noqa: E402

UNKNOWN = {2: "thumb_adduction", 3: "thumb_little_opposition", 5: "thumb_index_extension", 6: "thumb_little_extension",
           7: "index_middle_extension", 8: "little_extension", 10: "thumb_extension", 13: "forearm_supination",
           14: "forearm_pronation"}
ARM_CATS = (13, 14)
_SORTED = sorted(UNKNOWN)
FOLDS = [tuple(_SORTED[f::3]) for f in range(3)]                # unseen categories per fold
ALPHA = 0.05
ALPHAS = (0.01, 0.05, 0.10)
KINDS = ("pooled", "class", "knn")
COMMAND_LABELS = set(ACTIONS) | {"hand_close", "hand_open"}
CMD_HOLD_S = 1.2
UNK_BRIEF_S = 1.2
CONDITIONS = ("same_day", "redonned_stale", "redonned_k1")
TIMING = {"lead_s": 1.0, "rest_s": 1.5, "instruction_s": 5.0, "processing_s": 0.1}   # central M11 assumptions (ASSUMED)
SEL_PATH = ROOT / "web/samples/m11b_unknown_selection.json"
OUT_PATH = ROOT / "web/samples/m11b_unknown_study.json"
REPORT = ROOT / "docs/reports/m11b-unknown-study.md"


def unk_label(g):
    return f"unk:{UNKNOWN[g]}"


def methods():
    return ["none", "post0.9", "A", "B"] + [f"C:{k}" for k in KINDS] + [f"BC:{k}" for k in KINDS]


def m11_selection() -> dict:
    """Frozen M11 activation-strategy parameters, parsed (web/samples/m11_activation_selection.json)."""
    sel = json.loads(M11_SEL_PATH.read_text())["selected"]
    return {fam: dict(_parse(cfg)) for fam, cfg in sel.items() if fam != "D"}


# ----------------------------------------------------------------------------- data
def features(root, unk_root, p, cache: Path | None) -> dict:
    if cache and cache.exists():
        return np.load(cache, allow_pickle=True).item()
    F = {}
    for s in (2, 3):
        for g in GESTURES:
            for t in range(1, 8):
                F[(s, g, t)] = trial_features(root, s, p, g, t).astype(np.float32)
        for g in UNKNOWN:
            for t in range(1, 8):
                F[(s, g, t)] = trial_features(unk_root, s, p, g, t).astype(np.float32)
    F["streams"] = {}
    for s in (2, 3):
        for name, (x, lab, seg) in streams(root, unk_root, s, p).items():
            Fs, ends = window_features(filt(x))
            F["streams"][(s, name)] = {"F": Fs.astype(np.float32), "ends": ends, "truth": lab[ends - 1], "n_samples": len(x), "seg": seg}
    if cache:
        np.save(cache, np.array(F, dtype=object))
    return F


def activation_part(C, src, form):
    a0 = C.pos
    if form in ("hold08", "hold20"):
        C.add(src["open"].take(0.8 if form == "hold08" else 2.0), "hand_open")
    else:
        C.add(src["open"].take(0.8), "hand_open"); C.add(src["rest"].take(0.6), "rest")
        C.add(src["open" if form == "double" else "close"].take(0.8), "hand_open" if form == "double" else "hand_close")
    return a0


def streams(root, unk_root, s, p) -> dict:
    out = {}
    variants = [(f"intended_{f}", f, "brief") for f in ("hold08", "hold20", "double", "openclose")]
    variants += [("intended5_hold08", "hold08", "full"), ("intended5_hold20", "hold20", "full"), ("intended_gconfirm", "hold20", "confirm")]
    for name, form, cmd in variants:
        rng = np.random.default_rng(5000 + p)
        C = Composer()
        for t in (4, 5, 6, 7):
            src = run_sources(root, None, s, p, t)
            for g in rng.permutation(np.array(EPISODE_GESTURES, dtype=object)):
                C.add(src["rest"].take(1.5), "rest")
                a0 = activation_part(C, src, form)
                C.mark("activation", g, a0, C.pos)
                C.add(src["rest"].take(1.0), "rest")
                x = wrist(root, s, p, GID[g], t) if cmd == "full" else Cyclic(wrist(root, s, p, GID[g], t), 0.5).take(CMD_HOLD_S)
                C.add(x, g, "gesture", g)
                if cmd == "confirm" and g != "hand_close":                 # explicit confirmation: release, then open hand
                    C.add(src["rest"].take(0.6), "rest"); C.add(src["open"].take(0.8), "hand_open")
                C.add(src["rest"].take(2.0), "rest")
                C.mark("episode", g, a0, C.pos)
        out[name] = C.done()
    rng = np.random.default_rng(6000 + p)
    C = Composer()
    items = ([("vocab", g) for g in EPISODE_GESTURES] + [("open_prolonged", None)] + [("open_brief", d) for d in (0.2, 0.6, 0.8)]
             + [("unknown", g) for g in UNKNOWN])
    for t in (4, 5, 6, 7):
        src = run_sources(root, None, s, p, t)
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
                C.add(wrist(unk_root, s, p, v, t), unk_label(v), "bg", f"unknown:{v}")
            C.add(src["rest"].take(2.0), "rest")
    out["background"] = C.done()
    for form in ("hold08", "hold20"):
        rng = np.random.default_rng(7000 + p)
        C = Composer()
        items = [(g, d) for g in UNKNOWN for d in ("full", "brief")]
        for t in (4, 5, 6, 7):
            src = run_sources(root, None, s, p, t)
            for j in rng.permutation(len(items)):
                g, d = items[j]
                C.add(src["rest"].take(1.5), "rest")
                a0 = activation_part(C, src, form)
                C.mark("activation", f"{g}:{d}", a0, C.pos)
                C.add(src["rest"].take(1.0), "rest")
                x = wrist(unk_root, s, p, g, t) if d == "full" else Cyclic(wrist(unk_root, s, p, g, t), 0.5).take(UNK_BRIEF_S)
                C.add(x, unk_label(g), "intrusion", f"{g}:{d}")
                C.add(src["rest"].take(2.0), "rest")
                C.mark("episode", f"{g}:{d}", a0, C.pos)
        out[f"intrusion_{form}"] = C.done()
    return out


def stack(F, keys, label_fn=None):
    X = np.concatenate([F[k] for k in keys]).astype(float)
    lab = label_fn or (lambda k: GESTURES.get(k[1]) or unk_label(k[1]))
    y = np.concatenate([[lab(k)] * len(F[k]) for k in keys])
    run = np.concatenate([[k[2]] * len(F[k]) for k in keys])
    return X, y, run


# ----------------------------------------------------------------------------- models and thresholds
class Bundle:
    """Every model needed to score one condition: vocabulary LDA, three open-set scorers, one background model per fold."""

    def __init__(self, Xv, yv, wv, Xb_per_fold, yb_per_fold, wb_per_fold):
        self.lda = CalLDA().fit(Xv, yv, wv)
        self.os = {k: RJ.OpenSetScorer(k).fit(Xv, yv) for k in KINDS}
        self.bg = [RJ.BackgroundModel().fit(Xb, yb, wb) for Xb, yb, wb in zip(Xb_per_fold, yb_per_fold, wb_per_fold)]

    def scores(self, X) -> dict:
        d = self.lda.decision(X)
        P = np.exp(d - d.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
        i = P.argmax(1)
        out = {"label": self.lda.classes_[i], "top1": P[np.arange(len(P)), i]}
        for k in KINDS:
            out[f"dist:{k}"] = self.os[k].distance(X)
        for f, b in enumerate(self.bg):
            s = b.scores(X)
            out[f"blabel:{f}"], out[f"btop1:{f}"], out[f"bg:{f}"] = s["label"], s["top1"], s["background"]
        return out


def fit_bundle(F, spec: dict) -> Bundle:
    """spec: {session: (trials, weight)}; background prompts per session in spec_bg {session: (trials, weight)}."""
    kv, wv = [], []
    for s, (trials, w) in spec["vocab"].items():
        ks = [(s, g, t) for g in GESTURES for t in trials]
        kv += ks; wv += [w] * len(ks)
    Xv, yv, _ = stack(F, kv)
    wvec = np.concatenate([[w] * len(F[k]) for k, w in zip(kv, wv)])
    Xb_f, yb_f, wb_f = [], [], []
    for fold in range(3):
        kb, wb = [], []
        for s, (trials, w) in spec["bg"].items():
            ks = [(s, g, t) for g in UNKNOWN if g not in FOLDS[fold] for t in trials]
            kb += ks; wb += [w] * len(ks)
        Xb, yb, _ = stack(F, kb)
        Xb_f.append(np.concatenate([Xv, Xb])); yb_f.append(np.concatenate([yv, yb]))
        wb_f.append(np.concatenate([wvec, np.concatenate([[w] * len(F[k]) for k, w in zip(kb, wb)])]))
    return Bundle(Xv, yv, wvec, Xb_f, yb_f, wb_f)


def oof_scores(F) -> tuple[dict, np.ndarray]:
    """Out-of-fold scores of day-8 runs 1-3 (vocabulary windows only), leave one run out."""
    Xv, yv, rv = stack(F, [(2, g, t) for g in GESTURES for t in (1, 2, 3)])
    out = None
    for r in (1, 2, 3):
        tr = [t for t in (1, 2, 3) if t != r]
        b = fit_bundle(F, {"vocab": {2: (tr, 1.0)}, "bg": {2: (tr, 1.0)}})
        s = b.scores(Xv[rv == r])
        if out is None:
            out = {k: np.empty(len(Xv), dtype=v.dtype) for k, v in s.items()}
        for k, v in s.items():
            out[k][rv == r] = v
    return out, yv


def thresholds(oof, y) -> dict:
    T = {}
    known = y != "rest"
    for a in ALPHAS:
        T[("A", a)] = {"min_top1": float(np.quantile(oof["top1"][known], a / 2)),
                       "max_dist:pooled": float(np.quantile(oof["dist:pooled"][known], 1 - a / 2))}
        for k in KINDS:
            T[(f"C:{k}", a)] = {f"max_dist:{k}": RJ.calibrate_upper(oof[f"dist:{k}"], y, a)}
        for f in range(3):
            T[(f"B@{f}", a)] = {f"max_bg:{f}": RJ.calibrate_upper(oof[f"bg:{f}"], y, a)}
            for k in KINDS:
                T[(f"BC:{k}@{f}", a)] = {f"max_bg:{f}": RJ.calibrate_upper(oof[f"bg:{f}"], y, a / 2),
                                          f"max_dist:{k}": RJ.calibrate_upper(oof[f"dist:{k}"], y, a / 2)}
    T[("post0.9", None)] = {"min_top1": 0.9}
    return T


def decide(s: dict, method: str, fold: int, T: dict, alpha=ALPHA) -> tuple[np.ndarray, np.ndarray]:
    """Labels (with 'reject') and confidences for one method; fold selects the background model."""
    uses_b = method == "B" or method.startswith("BC:")
    lab = (s[f"blabel:{fold}"] if uses_b else s["label"]).astype(object).copy()
    conf = (s[f"btop1:{fold}"] if uses_b else s["top1"]).astype(float)
    if method == "none":
        return lab, conf
    key = ("post0.9", None) if method == "post0.9" else ((f"{method}@{fold}" if uses_b else method), alpha)
    rej = np.zeros(len(lab), bool)
    for k, v in T[key].items():
        if k == "min_top1":
            rej |= s["top1"] < v
        elif k.startswith("max_dist:"):
            rej |= s[f"dist:{k.split(':', 1)[1]}"] > v
        elif k.startswith("max_bg:"):
            rej |= s[f"bg:{k.split(':', 1)[1]}"] > v
    lab[rej] = "reject"
    return lab, conf


# ----------------------------------------------------------------------------- window / trial metrics
def max_run(lab):
    best, run, prev = 0, 0, None
    for v in lab:
        run = run + 1 if (v == prev and v in COMMAND_LABELS) else (1 if v in COMMAND_LABELS else 0)
        prev = v
        best = max(best, run)
    return best


def window_eval(F, bundles: dict, T: dict, alphas=(ALPHA,)) -> dict:
    """Per condition and method: known recall/FRR/wrong label, rest -> gesture, unknown acceptance (seen/unseen per fold)."""
    out = {}
    for cond, (sess, key) in {"same_day": (2, "day8"), "redonned_stale": (3, "day8"), "redonned_k1": (3, "k1"),
                              "redonned_k1bg": (3, "k1bg")}.items():
        b = bundles[key]
        Xk, yk, _ = stack(F, [(sess, g, t) for g in GESTURES for t in (4, 5, 6, 7)])
        sk = b.scores(Xk)
        su = {g: [b.scores(F[(sess, g, t)].astype(float)) for t in (4, 5, 6, 7)] for g in UNKNOWN}
        meths = methods() if cond != "redonned_k1bg" else ["B"] + [f"BC:{k}" for k in KINDS]
        for m in meths:
            for a in (alphas if m not in ("none", "post0.9") else (None,)):
                r = {"folds": []}
                for fold in range(3):
                    lab, _ = decide(sk, m, fold, T, a or ALPHA)
                    known = yk != "rest"
                    acc = (lab != "reject") & (lab != "rest")
                    fr = {"known_n": int(known.sum()), "known_correct": int(np.sum(known & (lab == yk))),
                          "known_rejected": int(np.sum(known & (lab == "reject"))),
                          "known_wrong": int(np.sum(known & acc & (lab != yk))),
                          "rest_n": int(np.sum(~known)), "rest_to_gesture": int(np.sum(~known & np.isin(lab, list(COMMAND_LABELS)))),
                          "unknown": {}}
                    for g in UNKNOWN:
                        wins = acc_n = cap = 0
                        for st in su[g]:
                            lu, _ = decide(st, m, fold, T, a or ALPHA)
                            wins += len(lu); acc_n += int(np.sum(np.isin(lu, list(COMMAND_LABELS))))
                            cap += int(max_run(lu) >= 5)
                        fr["unknown"][g] = {"windows": wins, "accepted": acc_n, "trials": 4, "command_capable": cap,
                                            "unseen": g in FOLDS[fold]}
                    r["folds"].append(fr)
                    if not (m == "B" or m.startswith("BC:")):
                        break                                                   # fold-independent: one evaluation
                out[f"{cond}|{m}|{a}"] = r
    return out


# ----------------------------------------------------------------------------- episode replays
def interaction_config(fam: str, confirmation: str) -> InteractionConfig:
    return InteractionConfig(activation_label="hand_open", clutch_label="hand_close", rest_label="rest", gesture_actions=ACTIONS,
                             confirm_windows=5, auto_disarm_after_actions=1, post_activation_quiet=fam != "D",
                             command_confirmation=confirmation)


def replay(S, lab, conf, fam, hp, confirmation="none", imu=None) -> dict:
    t_ns = np.round(S["ends"] * (1e9 / FS)).astype(np.int64)
    strat = make_strategy(fam, hp)
    im, disp = InteractionManager(interaction_config(fam, confirmation), activation=strat), ActionDispatcher("disabled")
    states, cmds, arms, stops = [], [], [], []
    imu = np.zeros(len(lab), bool) if imu is None else imu
    for k in range(len(lab)):
        states.append(im.state)
        for c in im.update(WindowDecision(lab[k], float(conf[k]), int(t_ns[k]), 0, {}), imu_event=bool(imu[k])):
            disp.dispatch(c)
            e = int(S["ends"][k])
            if c.kind in ("action", "start_continuous"):
                cmds.append((e, c.label, c.kind))
            elif c.kind == "stop":
                stops.append(e)
            elif c.kind == "state" and c.name == "ARMED" and im.log[-1]["why"] == "deliberate activation":
                arms.append(e)
    ev = [(int(round(tn * FS / 1e9)), w) for tn, w in (strat.events if strat else [])]
    cev = [(int(round(tn * FS / 1e9)), w) for tn, w in im.events]
    return {"states": np.array(states), "cmds": cmds, "arms": arms, "stops": stops, "events": ev, "command_events": cev,
            "counts": disp.counts(), "rejected_fraction": float(np.mean(lab == "reject"))}


def intended_extra(S, R) -> dict:
    """Wrong-label commands inside intended episodes and incomplete (cancelled) activation attempts."""
    epis = [(s[1], s[2], s[3]) for s in S["seg"] if s[0] == "episode"]
    wrong = cancelled = 0
    for g, a, b in epis:
        wrong += any(a <= i < b and l != g for i, l, _ in R["cmds"])
        cancelled += any(a <= i < b and w.startswith("cancelled") for i, w in R["events"])
    return {"wrong_command_episodes": int(wrong), "cancelled_activation_attempts": int(cancelled),
            "cancelled_commands": sum(w.startswith("cancelled") for _, w in R["command_events"])}


def intrusion_metrics(S, R) -> dict:
    """Per unknown category and hold type: armed episodes and accidental commands while armed."""
    out = {}
    for kind, name, a, b in S["seg"]:
        if kind != "episode":
            continue
        g, d = name.split(":")
        r = out.setdefault(f"{g}:{d}", {"episodes": 0, "armed": 0, "accidental_commands": 0})
        r["episodes"] += 1
        armed = any(a <= x < b for x in R["arms"])
        r["armed"] += armed
        r["accidental_commands"] += sum(a <= i < b for i, _, _ in R["cmds"]) if armed else 0
    return out


def background_unknown(S, R) -> dict:
    """Per unknown category in the background stream: unintended activations and shadow commands per item."""
    out = {g: {"items": 0, "activations": 0, "commands": 0} for g in UNKNOWN}
    for kind, name, a, b in S["seg"]:
        if kind == "bg" and name.startswith("unknown:"):
            g = int(name.split(":")[1])
            out[g]["items"] += 1
            out[g]["activations"] += sum(a <= x < b + int(1.0 * FS) for x in R["arms"])
            out[g]["commands"] += sum(a <= i < b + int(1.0 * FS) for i, _, _ in R["cmds"])
    return out


def systems(c_star: str, m11_sel: dict) -> list[dict]:
    hp = {fam: m11_sel[fam] for fam in ("A", "B-double", "B-close", "C")}
    form = {"D": "hold08", "A": "hold20", "B-double": "double", "B-close": "openclose", "C": "hold08"}
    out = []

    def add(name, fam, method, confirmation="none"):
        f = form[fam]
        intended = "intended_gconfirm" if confirmation == "gesture" else f"intended_{f}"
        out.append({"name": name, "fam": fam, "hp": hp.get(fam, {}), "form": f, "method": method, "confirmation": confirmation,
                    "intended": intended, "intended5": f"intended5_{f}" if (confirmation == "none" and f in ("hold08", "hold20")) else None,
                    "fold_dependent": method == "B" or method.startswith("BC:")})
    add("D+post0.9 (M10 control)", "D", "post0.9")
    add("A+post0.9 (M11 leading)", "A", "post0.9")
    add("A+A", "A", "A")
    add("A+B", "A", "B")
    add(f"A+C:{c_star}", "A", f"C:{c_star}")
    add(f"A+BC:{c_star}", "A", f"BC:{c_star}")
    add(f"A+C:{c_star}+release", "A", f"C:{c_star}", "release")
    add(f"A+BC:{c_star}+release (combined D1)", "A", f"BC:{c_star}", "release")
    add(f"A+C:{c_star}+gesture", "A", f"C:{c_star}", "gesture")
    add(f"A+BC:{c_star}+gesture (combined D2)", "A", f"BC:{c_star}", "gesture")
    for fam in ("D", "B-double", "B-close", "C"):
        if fam != "D":
            add(f"{fam}+post0.9", fam, "post0.9")
        add(f"{fam}+BC:{c_star}", fam, f"BC:{c_star}")
    return out


def episode_eval(F, bundles, T, systems_list) -> dict:
    out = {}
    for cond, (sess, key) in {"same_day": (2, "day8"), "redonned_stale": (3, "day8"), "redonned_k1": (3, "k1")}.items():
        b = bundles[key]
        sc = {name: b.scores(S["F"].astype(float)) for (s, name), S in F["streams"].items() if s == sess}
        for sy in systems_list:
            folds = range(3) if sy["fold_dependent"] else (0,)
            rows = []
            for fold in folds:
                row = {"fold": fold}
                for slot in ("intended", "intended5"):
                    if not sy[slot]:
                        continue
                    S = F["streams"][(sess, sy[slot])]
                    lab, conf = decide(sc[sy[slot]], sy["method"], fold, T)
                    imu = oracle_imu(S) if sy["fam"] == "C" else None
                    R = replay(S, lab, conf, sy["fam"], sy["hp"], sy["confirmation"], imu)
                    row[slot] = {**episode_metrics(S, R), **intended_extra(S, R)}
                S = F["streams"][(sess, "background")]
                lab, conf = decide(sc["background"], sy["method"], fold, T)
                R = replay(S, lab, conf, sy["fam"], sy["hp"], sy["confirmation"])
                row["background"] = background_metrics(S, R, c_candidates=sy["fam"] == "C")
                row["background_unknown"] = background_unknown(S, R)
                if sy["fam"] == "C":
                    cands = [i for i, w in R["events"] if w == "candidate"]
                    row["background_unknown_c_candidates"] = {g: sum(a <= i < b_ + int(1.0 * FS) for i in cands)
                                                              for kind, name, a, b_ in S["seg"] if kind == "bg" and name.startswith("unknown:")
                                                              for g in [int(name.split(":")[1])]}
                if sy["form"] in ("hold08", "hold20"):
                    S = F["streams"][(sess, f"intrusion_{sy['form']}")]
                    lab, conf = decide(sc[f"intrusion_{sy['form']}"], sy["method"], fold, T)
                    imu = oracle_imu(S) if sy["fam"] == "C" else None
                    R = replay(S, lab, conf, sy["fam"], sy["hp"], sy["confirmation"], imu)
                    row["intrusion"] = intrusion_metrics(S, R)
                rows.append(row)
            out[f"{cond}|{sy['name']}"] = rows
    return out


# ----------------------------------------------------------------------------- per participant
def make_bundles(F) -> dict:
    return {"day8": fit_bundle(F, {"vocab": {2: ((1, 2, 3), 1.0)}, "bg": {2: ((1, 2, 3), 1.0)}}),
            "k1": fit_bundle(F, {"vocab": {2: ((1, 2, 3), K1_OLD_WEIGHT), 3: ((1,), 1.0)}, "bg": {2: ((1, 2, 3), K1_OLD_WEIGHT)}}),
            "k1bg": fit_bundle(F, {"vocab": {2: ((1, 2, 3), K1_OLD_WEIGHT), 3: ((1,), 1.0)},
                                   "bg": {2: ((1, 2, 3), K1_OLD_WEIGHT), 3: ((1,), 1.0)}})}


def job(args):
    root, unk_root, p, cache_dir, stage, c_star = args
    t0 = time.time()
    F = features(Path(root), Path(unk_root), p, Path(cache_dir) / f"m11b_unk_p{p}.npy" if cache_dir else None)
    oof, y = oof_scores(F)
    T = thresholds(oof, y)
    bundles = make_bundles(F)
    res = {"participant": p, "window": window_eval(F, bundles, T, ALPHAS if stage == "full" else (ALPHA,))}
    if stage == "full":
        m11_sel = m11_selection()
        res["episodes"] = episode_eval(F, bundles, T, systems(c_star, m11_sel))
    res["seconds"] = round(time.time() - t0, 1)
    return res


# ----------------------------------------------------------------------------- aggregation
def agg_window(rows: list[dict], key: str) -> dict:
    per_p, unseen_acc, seen_acc, unseen_cap, seen_cap, cats = [], [0, 0], [0, 0], [0, 0], [0, 0], {}
    tot = {"known_n": 0, "known_correct": 0, "known_rejected": 0, "known_wrong": 0, "rest_n": 0, "rest_to_gesture": 0}
    for r in rows:
        if key not in r["window"]:
            continue
        folds = r["window"][key]["folds"]
        pk = {"known_n": 0, "known_correct": 0, "known_rejected": 0, "unk_w": 0, "unk_acc": 0, "unk_cap": 0, "unk_trials": 0}
        for fr in folds:
            for k in tot:
                tot[k] += fr[k] / len(folds)
            for k in ("known_n", "known_correct", "known_rejected"):
                pk[k] += fr[k] / len(folds)
            for g, u in fr["unknown"].items():
                if len(folds) == 1 or u["unseen"]:
                    unseen_acc[0] += u["accepted"]; unseen_acc[1] += u["windows"]
                    unseen_cap[0] += u["command_capable"]; unseen_cap[1] += u["trials"]
                    c = cats.setdefault(g, [0, 0, 0, 0]); c[0] += u["accepted"]; c[1] += u["windows"]; c[2] += u["command_capable"]; c[3] += u["trials"]
                    pk["unk_w"] += u["windows"]; pk["unk_acc"] += u["accepted"]; pk["unk_cap"] += u["command_capable"]; pk["unk_trials"] += u["trials"]
                if len(folds) == 1 or not u["unseen"]:
                    seen_acc[0] += u["accepted"]; seen_acc[1] += u["windows"]
                    seen_cap[0] += u["command_capable"]; seen_cap[1] += u["trials"]
        per_p.append({"participant": r["participant"], "recall": pk["known_correct"] / pk["known_n"],
                      "frr": pk["known_rejected"] / pk["known_n"], "unknown_accept_unseen": pk["unk_acc"] / max(pk["unk_w"], 1),
                      "unknown_command_capable_unseen": pk["unk_cap"] / max(pk["unk_trials"], 1)})
    if not per_p:
        return {}
    return {"known_recall": tot["known_correct"] / tot["known_n"], "known_frr": tot["known_rejected"] / tot["known_n"],
            "known_wrong_label": tot["known_wrong"] / tot["known_n"], "rest_to_gesture": tot["rest_to_gesture"] / max(tot["rest_n"], 1),
            "unknown_accept_unseen": unseen_acc[0] / unseen_acc[1], "unknown_accept_seen_new_trials": seen_acc[0] / seen_acc[1],
            "command_capable_unseen": unseen_cap[0] / unseen_cap[1], "command_capable_seen_new_trials": seen_cap[0] / seen_cap[1],
            "recall_min_participant": min(x["recall"] for x in per_p), "frr_max_participant": max(x["frr"] for x in per_p),
            "unknown_accept_unseen_max_participant": max(x["unknown_accept_unseen"] for x in per_p),
            "per_category_unseen": {UNKNOWN[g]: {"accept": c[0] / c[1], "command_capable": c[2] / c[3]} for g, c in sorted(cats.items())},
            "per_participant": per_p}


def groups_of(g: int, fold: int, n_folds: int) -> tuple:
    """Seen/unseen membership of category g. A fold-independent system (one evaluation) counts every category in both."""
    if n_folds == 1:
        return ("unseen", "seen")
    return ("unseen",) if g in FOLDS[fold] else ("seen",)


def agg_episodes(rows: list[dict], key: str) -> dict:
    tot = {"episodes": 0, "success": 0, "attempts": 0, "activated": 0, "wrong": 0, "cancelled": 0, "cancelled_cmds": 0}
    lat_act, lat_cmd, rel, rel_missing = [], [], [], 0
    bg_h = bg_dis_h = bg_arms = bg_cmds = 0.0
    unk = {"unseen": [0, 0, 0], "seen": [0, 0, 0]}            # items, activations, commands
    intr = {f"{v}:{d}": [0, 0, 0] for v in ("unseen", "seen") for d in ("full", "brief")}   # armed episodes, accidental cmds, episodes
    brief = {}
    per_p, has_intr, c_cand = [], False, {"unseen": 0, "seen": 0}
    s5 = [0.0, 0.0]
    for r in rows:
        if key not in r.get("episodes", {}):
            continue
        fr = r["episodes"][key]
        n = len(fr)
        p_succ = p_ep = 0
        for row in fr:
            fold = row["fold"]
            it = row["intended"]
            tot["episodes"] += it["episodes"] / n; tot["success"] += it["success"] / n
            tot["attempts"] += it["attempts"] / n; tot["activated"] += it["activated"] / n
            tot["wrong"] += it["wrong_command_episodes"] / n; tot["cancelled"] += it["cancelled_activation_attempts"] / n
            tot["cancelled_cmds"] += it["cancelled_commands"] / n
            p_succ += it["success"] / n; p_ep += it["episodes"] / n
            if "intended5" in row:
                s5[0] += row["intended5"]["success"] / n; s5[1] += row["intended5"]["episodes"] / n
            lat_act += it["activation_latency_s"]; lat_cmd += it["total_latency_s"]; rel += it["release_latency_s"]
            rel_missing += it["release_missing"] / n
            bg = row["background"]
            bg_h += bg["hours"] / n; bg_dis_h += bg["disarmed_hours"] / n
            bg_arms += bg["unintended_activations"] / n; bg_cmds += bg["unintended_commands"] / n
            for k, v in bg["armed_after_aborted_or_incidental_opening"].items():
                b = brief.setdefault(k, [0, 0]); b[0] += v["segments"] / n; b[1] += v["armed"] / n
            for g, u in row["background_unknown"].items():
                for v in groups_of(int(g), fold, n):
                    unk[v][0] += u["items"]; unk[v][1] += u["activations"]; unk[v][2] += u["commands"]
            for g, c in row.get("background_unknown_c_candidates", {}).items():
                for v in groups_of(int(g), fold, n):
                    c_cand[v] += c
            if "intrusion" in row:
                has_intr = True
                for name, x in row["intrusion"].items():
                    g, d = name.split(":")
                    for v in groups_of(int(g), fold, n):
                        z = intr[f"{v}:{d}"]; z[0] += x["armed"]; z[1] += x["accidental_commands"]; z[2] += x["episodes"]
        per_p.append({"participant": r["participant"], "success": p_succ / max(p_ep, 1)})
    if not per_p:
        return {}
    pct = lambda v, q: float(np.percentile(v, q)) if v else None  # noqa: E731
    out = {"episode_success": tot["success"] / tot["episodes"], "success_min_participant": min(x["success"] for x in per_p),
           "activation_recall": tot["activated"] / max(tot["attempts"], 1),
           "wrong_command_episodes": tot["wrong"] / tot["episodes"], "incomplete_activation_attempts": tot["cancelled"] / tot["episodes"],
           "cancelled_commands_per_episode": tot["cancelled_cmds"] / tot["episodes"],
           "time_to_activate_median_s": pct(lat_act, 50), "time_to_activate_p95_s": pct(lat_act, 95),
           "onset_to_command_median_s": pct(lat_cmd, 50), "onset_to_command_p95_s": pct(lat_cmd, 95),
           "release_median_s": pct(rel, 50), "release_max_s": max(rel) if rel else None, "release_missing": rel_missing,
           "background_unintended_activations_per_h": bg_arms / bg_h, "background_unintended_activations_per_disarmed_h": bg_arms / max(bg_dis_h, 1e-9),
           "background_potential_actions_per_h": bg_cmds / bg_h,
           "aborted_openings_armed": {k: {"segments": round(v[0]), "armed": round(v[1], 1)} for k, v in sorted(brief.items())},
           "unknown_background_per_100_items": {v: {"items": u[0], "activations": 100 * u[1] / max(u[0], 1), "potential_actions": 100 * u[2] / max(u[0], 1)}
                                                for v, u in unk.items()},
           "per_participant": per_p}
    if s5[1]:
        out["episode_success_cmd5"] = s5[0] / s5[1]
    if has_intr:
        out["intrusion_accidental_commands_per_100_armed"] = {k: {"armed_episodes": z[0], "accidental_commands_per_100_armed": 100 * z[1] / max(z[0], 1)}
                                                              for k, z in intr.items()}
    if c_cand["unseen"] or c_cand["seen"]:
        out["c_emg_candidates_per_100_unknown_items"] = {v: 100 * c / max(unk[v][0], 1) for v, c in c_cand.items()}
    return out


# ----------------------------------------------------------------------------- selection, main, report
def select_c(dev_rows: list[dict]) -> dict:
    cand = {}
    for k in KINDS:
        a = agg_window(dev_rows, f"same_day|C:{k}|{ALPHA}")
        cand[k] = {"unknown_accept": a["unknown_accept_unseen"], "known_frr": a["known_frr"], "eligible": a["known_frr"] <= 2 * ALPHA}
    elig = [k for k in KINDS if cand[k]["eligible"]] or list(KINDS)
    best = min(elig, key=lambda k: (cand[k]["unknown_accept"], KINDS.index(k)))
    return {"c_star": best, "candidates": cand, "rule": "lowest mean unknown-window acceptance at alpha = 0.05 among kinds with realized known FRR <= 2 alpha (development, same_day)"}


def calibration_costs() -> dict:
    out = {}
    for name, n in (("vocabulary only (none / A / C)", 8), ("vocabulary + 6 background prompts (B, k1bg)", 14)):
        t = calibration_time_s(n, 1, 5.0, TIMING["lead_s"], TIMING["rest_s"], TIMING["instruction_s"], TIMING["processing_s"])
        out[name] = {"prompts": n, "total_s": round(t, 1), "class": calibration_class(t)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--heldout-root", required=True); ap.add_argument("--unknown-root", required=True)
    ap.add_argument("--cache-dir"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--reselect", action="store_true")
    a = ap.parse_args()
    if a.cache_dir:
        Path(a.cache_dir).mkdir(parents=True, exist_ok=True)
    dev, test = list(range(1, 11)), list(range(11, 21))
    with Pool(a.workers) as pool:
        if SEL_PATH.exists() and not a.reselect:
            sel = json.loads(SEL_PATH.read_text())
            print("using frozen selection", sel["c_star"], sel["frozen_utc"])
        else:
            dev_w = pool.map(job, [(a.root, a.unknown_root, p, a.cache_dir, "window", None) for p in dev])
            sel = select_c(dev_w)
            sel.update({"frozen_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "participants": dev,
                        "folds_unseen": FOLDS, "alpha": ALPHA,
                        "combined_systems": {"D1": f"strategy A (M11 frozen) + BC:{sel['c_star']} + release confirmation",
                                             "D2": f"strategy A (M11 frozen) + BC:{sel['c_star']} + explicit confirmation gesture (open hand)",
                                             "note": "fixed by design (directive §3D); both reported, neither selected"},
                        "status": "PROVISIONAL replay selection; not E1 thresholds"})
            SEL_PATH.write_text(json.dumps(sel, indent=1) + "\n")
            print("frozen", sel)
        c_star = sel["c_star"]
        dev_rows = pool.map(job, [(a.root, a.unknown_root, p, a.cache_dir, "full", c_star) for p in dev])
        test_rows = pool.map(job, [(a.heldout_root, a.unknown_root, p, a.cache_dir, "full", c_star) for p in test])
    m11_sel = m11_selection()
    sys_list = systems(c_star, m11_sel)
    o = {"schema": "gesture-os/m11b-unknown-study@1", "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
         "evidence": "GRABMyo v1.1.0 replay (wet electrodes, seated static holds, spliced); NOT E1 evidence; shadow mode",
         "selection": sel, "folds_unseen": FOLDS, "unknown_categories": UNKNOWN, "alpha_primary": ALPHA,
         "calibration_costs": calibration_costs(), "executed_external_actions": 0, "groups": {}}
    for gname, rows in (("development_P1-10", dev_rows), ("heldout_P11-20", test_rows)):
        g = {"window": {}, "episodes": {}}
        for key in rows[0]["window"]:
            g["window"][key] = agg_window(rows, key)
        for cond in CONDITIONS:
            for sy in sys_list:
                g["episodes"][f"{cond}|{sy['name']}"] = agg_episodes(rows, f"{cond}|{sy['name']}")
        o["groups"][gname] = g
    o["systems"] = sys_list
    OUT_PATH.write_text(json.dumps(o, indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v)) + "\n")
    report(o)
    print("wrote", OUT_PATH, REPORT)


def _p(v, d=0):
    return "–" if v is None else f"{100 * v:.{d}f} %"


def _s(v):
    return "–" if v is None else f"{v:.2f}"


def report(o):
    L = ["# M11b unknown-gesture rejection and combined safeguards (GRABMyo replay; generated by `python/tools/m11b_unknown_study.py`)", "",
         "> **Software research, not E1 evidence.** Wet-electrode, seated, static GRABMyo holds; streams are spliced and EMG is reused "
         "within a run. Unknown movements here are 9 deliberate GRABMyo non-vocabulary gestures; daily activity (walking, typing, "
         "carrying) is NOT represented. Strategy C's IMU is ASSUMED. Potential external actions are shadow commands; executed "
         "external actions = 0 (dispatcher disabled). An explicit unknown class is not a guarantee against genuinely novel movements.", "",
         f"Category folds (unseen per fold): {o['folds_unseen']}. Primary nominal known-gesture FRR alpha = {o['alpha_primary']} for every "
         "method (out-of-fold, day-8 runs 1-3).", "",
         f"Development selection (frozen {o['selection']['frozen_utc']}): open-set kind C* = **{o['selection']['c_star']}** "
         f"({o['selection']['rule']}). Candidates: " + "; ".join(f"{k}: unknown accept {_p(v['unknown_accept'], 1)}, FRR {_p(v['known_frr'], 1)}"
                                                           for k, v in o["selection"]["candidates"].items()) + ".", ""]
    for gname in ("heldout_P11-20", "development_P1-10"):
        G = o["groups"][gname]
        L += [f"## {gname}" + (" (never used for any choice)" if gname.startswith("held") else ""), "",
              "### Window and trial level (alpha = 0.05)", "",
              "| condition | method | known recall (min participant) | known FRR | accepted wrong label | unknown windows accepted: unseen / seen new trials | unknown trials command-capable: unseen / seen | rest → gesture |",
              "|---|---|---|---:|---:|---|---|---:|"]
        for cond in ("same_day", "redonned_stale", "redonned_k1", "redonned_k1bg"):
            for m in methods():
                a = None if m in ("none", "post0.9") else ALPHA
                w = G["window"].get(f"{cond}|{m}|{a}")
                if not w:
                    continue
                L.append(f"| {cond} | `{m}` | {_p(w['known_recall'])} ({_p(w['recall_min_participant'])}) | {_p(w['known_frr'], 1)} | "
                         f"{_p(w['known_wrong_label'], 1)} | {_p(w['unknown_accept_unseen'])} / {_p(w['unknown_accept_seen_new_trials'])} | "
                         f"{_p(w['command_capable_unseen'])} / {_p(w['command_capable_seen_new_trials'])} | {_p(w['rest_to_gesture'], 2)} |")
        L += ["", "`redonned_k1bg`: B also prompts the 6 seen background categories on day 29 (more calibration time, see below).", ""]
        best = f"same_day|BC:{o['selection']['c_star']}|{ALPHA}"
        if G["window"].get(best):
            L += [f"Unseen categories, `BC:{o['selection']['c_star']}`, same day: " + "; ".join(
                f"{k} {_p(v['accept'])} accepted ({_p(v['command_capable'])} of trials command-capable)"
                for k, v in G["window"][best]["per_category_unseen"].items()) + ".", ""]
        L += ["### Continuous episodes", "",
              "| condition | system | intended success, 1.2 s commands (min participant) [5 s commands] | wrong-command episodes | incomplete activations | unintended activations / h (background) | potential actions / h (background) | unknown items: activations / 100 (unseen, seen) | unknown items: potential actions / 100 (unseen, seen) | armed + unknown full: accidental commands / 100 (unseen, seen) | armed + unknown brief: accidental commands / 100 (unseen, seen) | time to activate median s | onset → command median s | clutch release median / max s |",
              "|---|---|---|---:|---:|---:|---:|---|---|---|---|---:|---:|---|"]
        for cond in CONDITIONS:
            for sy in o["systems"]:
                e = G["episodes"].get(f"{cond}|{sy['name']}")
                if not e:
                    continue
                u = e["unknown_background_per_100_items"]
                it = e.get("intrusion_accidental_commands_per_100_armed")
                fi = f"{it['unseen:full']['accidental_commands_per_100_armed']:.1f}, {it['seen:full']['accidental_commands_per_100_armed']:.1f}" if it else "n/a"
                br = f"{it['unseen:brief']['accidental_commands_per_100_armed']:.1f}, {it['seen:brief']['accidental_commands_per_100_armed']:.1f}" if it else "n/a"
                act = (f"{u['unseen']['activations']:.1f}, {u['seen']['activations']:.1f}" if sy["fam"] != "C"
                       else "EMG candidates only (needs IMU)")
                s5 = f" [{_p(e['episode_success_cmd5'])}]" if e.get("episode_success_cmd5") is not None else ""
                L.append(f"| {cond} | {sy['name']} | {_p(e['episode_success'])} ({_p(e['success_min_participant'])}){s5} | {_p(e['wrong_command_episodes'], 1)} | "
                         f"{_p(e['incomplete_activation_attempts'], 1)} | {e['background_unintended_activations_per_h']:.1f} | {e['background_potential_actions_per_h']:.1f} | "
                         f"{act} | {u['unseen']['potential_actions']:.1f}, {u['seen']['potential_actions']:.1f} | {fi} | {br} | "
                         f"{_s(e['time_to_activate_median_s'])} | {_s(e['onset_to_command_median_s'])} | {_s(e['release_median_s'])} / {_s(e['release_max_s'])} |")
        L.append("")
    L += ["## Calibration cost of the methods (central ASSUMED prompt timing; 5 s holds as used here)", "",
          "| calibration | prompts | total s | class |", "|---|---:|---:|---|"]
    for k, v in o["calibration_costs"].items():
        L.append(f"| {k} | {v['prompts']} | {v['total_s']} | {v['class']} |")
    L += ["", "## Definitions", "",
          "- *Known recall*: known non-rest windows accepted with the correct label. *Known FRR*: known non-rest windows rejected. "
          "*Accepted wrong label*: known non-rest windows accepted with another label (wrong-label classification).",
          "- *Unknown windows accepted*: unknown-movement windows given any command-capable label (5 commands, hand_open, hand_close). "
          "*Command-capable trial*: >= 5 consecutive accepted windows of one command label (a command would be issued if ARMED).",
          "- *Unintended activations*: DISARMED → ARMED with no intent (background). *Potential actions*: shadow commands (actions and "
          "continuous starts). *Accidental commands while armed*: commands produced by an unknown movement after an intended activation. "
          "These are counted separately from *wrong-command episodes* (an intended command episode that issued a different command). "
          "Rates are per 100 items and can exceed 100: one unknown item can start the clutch, release it and issue a command.",
          "- *Incomplete activations*: intended attempts during which the strategy logged a cancel. Strategy C: intended episodes use an "
          "oracle IMU; background counts are EMG candidates.",
          "- Seen vs unseen: per fold; an unseen category never entered training, calibration or selection for that fold.", ""]
    REPORT.write_text("\n".join(L))


def report_only():
    o = json.loads(OUT_PATH.read_text())
    cc = calibration_costs()                      # computed from code (timing model), not from data
    if o.get("calibration_costs") != cc:
        o["calibration_costs"] = cc
        OUT_PATH.write_text(json.dumps(o, indent=1) + "\n")
    report(o)


if __name__ == "__main__":
    if sys.argv[1:] == ["--report-only"]:
        report_only()
    else:
        main()
