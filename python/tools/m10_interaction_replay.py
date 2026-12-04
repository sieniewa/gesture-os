"""M10 interaction-safeguard replay on GRABMyo (software verification only; NOT E1 evidence; dispatcher stays DISABLED).

  python tools/m10_interaction_replay.py --root <GRABMyo P1-10 dir> --heldout-root <P11-20 dir> --nonvocab-root <dir> \
      [--cache-dir <dir>] [--reselect]

Per participant (day 8 = session 2): decoder (12 monopolar wrist channels, causal 20-450 Hz filter, 200 ms windows / 50 ms
hop, TD features + shrinkage LDA, 8 classes incl. rest) and open-set model trained on runs 1-3. A stream is composed from runs
4-7 and replayed in 10 ms blocks through Pipeline:
  * command episodes (6 per run): rest 1.5 s | hand_open activation slice 0.8 s | rest 1.0 s | gesture 5 s | rest 2.0 s for
    each discrete gesture (lateral_prehension -> next_slide, thumb_index_opposition -> media_play_pause, index_extension ->
    scroll_down, wrist_extension -> volume_up, wrist_flexion -> volume_down) and the clutch (hand_close -> continuous);
    the six activation slices are disjoint parts of that run's hand_open trial;
  * non-vocabulary movements (5 per run, never in training): rest 2 s | gesture 5 s | rest 2 s for thumb adduction (2),
    thumb + index extension (5), index + middle extension (7), forearm supination (13), forearm pronation (14);
  * rest segments are cut cyclically from that run's single 5 s rest trial (rest EMG is therefore reused within a run).
Window decisions (posterior, open-set distance) are computed ONCE per participant; each safeguard configuration is then
applied to the stored decisions (gate_decision) and an InteractionManager; commands go to ActionDispatcher('disabled') and
are counted as SHADOW actions only.

Selection (declared before any evaluation; frozen to web/samples/m10_interaction_selection.json before the held-out test):
among configurations whose DEVELOPMENT (participants 1-10) intended-episode success is >= 0.8 x the naive configuration's
development success, choose the fewest development unintended commands per replayed hour; ties -> fewer unintended
activations per hour, then higher success, then grid order. TEST = held-out participants 11-20 (never used for any choice).
"""
from __future__ import annotations
import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m8_grabmyo_baseline import read_record, GESTURES, FS  # noqa: E402
from gesture_os.rt.pipeline import Pipeline, Montage, EmgDecoder, StreamingFilter, Windower, WindowDecision  # noqa: E402
from gesture_os.rt.interaction import InteractionManager, InteractionConfig  # noqa: E402
from gesture_os.rt.actions import ActionDispatcher  # noqa: E402
from gesture_os.rt.sources import ReplaySource  # noqa: E402
from gesture_os.rt.safeguards import OpenSetModel  # noqa: E402
from gesture_os.sensing.emg_baseline import td_features  # noqa: E402

RINGS = [list(range(0, 6)), list(range(6, 12))]
NONVOCAB = {2: "nv_thumb_adduction", 5: "nv_thumb_index_extension", 7: "nv_index_middle_extension", 13: "nv_forearm_supination",
            14: "nv_forearm_pronation"}
ACTIONS = {"lateral_prehension": "next_slide", "thumb_index_opposition": "media_play_pause", "index_extension": "scroll_down",
           "wrist_extension": "volume_up", "wrist_flexion": "volume_down"}
EPISODE_GESTURES = list(ACTIONS) + ["hand_close"]
SEL_PATH = ROOT / "web/samples/m10_interaction_selection.json"
GRID = {"min_posterior": (0.0, 0.8, 0.9, 0.95, 0.98), "min_margin": (0.0, 0.6), "open_set_quantile": (None, 0.99, 0.95, 0.9),
        "activation_requires_quiet_s": (0.0, 0.5), "one_shot": (False, True), "confirm_windows": (3, 5)}
NAIVE = {"min_posterior": 0.0, "min_margin": 0.0, "open_set_quantile": None, "activation_requires_quiet_s": 0.0, "one_shot": False, "confirm_windows": 3}


def wrist(root: Path, s, p, g, t):
    x, names = read_record(root / f"session{s}_participant{p}_gesture{g}_trial{t}")
    return x[:, [names.index(f"W{i}") for i in range(1, 13)]]


def train(root: Path, p: int):
    by = {}
    for g, name in GESTURES.items():
        for t in (1, 2, 3):
            f, m = StreamingFilter(FS, 12), Montage("mono", RINGS)
            y = m.apply(f.process(wrist(root, 2, p, g, t)))[int(0.5 * FS):]
            w = Windower(int(0.2 * FS), int(0.05 * FS), 12)
            by.setdefault(name, []).extend(win for win, _ in w.push(y, np.arange(len(y))))
    dec = EmgDecoder.train(by)
    X = np.concatenate([td_features(np.stack(v)) for v in by.values()]); yy = np.concatenate([[k] * len(v) for k, v in by.items()])
    return dec, OpenSetModel().fit(X, yy)


def compose(root: Path, nv_root: Path, p: int):
    rng = np.random.default_rng(1000 + p)
    xs, labs, seg = [], [], []          # seg: (kind, name, start, end) in samples
    pos = 0

    def add(x, lab, kind=None, name=None):
        nonlocal pos
        xs.append(x); labs.append(np.full(len(x), lab, object))
        if kind:
            seg.append((kind, name, pos, pos + len(x)))
        pos += len(x)
    for t in (4, 5, 6, 7):
        rest = wrist(root, 2, p, 17, t)[int(0.5 * FS):]
        rp = [0]

        def rest_slice(sec):
            n, out = int(sec * FS), []
            while n > 0:
                take = min(n, len(rest) - rp[0]); out.append(rest[rp[0]:rp[0] + take]); rp[0] = (rp[0] + take) % len(rest); n -= take
            return np.concatenate(out)
        opened = wrist(root, 2, p, 15, t)
        slices = [opened[int((0.2 + 0.8 * i) * FS):int((1.0 + 0.8 * i) * FS)] for i in range(6)]
        items = [("episode", g) for g in EPISODE_GESTURES] + [("nonvocab", g) for g in NONVOCAB]
        gid = {v: k for k, v in GESTURES.items()}
        for j, (kind, g) in enumerate(rng.permutation(np.array(items, dtype=object))):
            if kind == "episode":
                add(rest_slice(1.5), "rest")
                a0 = pos; add(slices.pop(), "hand_open", "activation", g)
                add(rest_slice(1.0), "rest")
                add(wrist(root, 2, p, gid[g], t), g, "gesture", g)
                add(rest_slice(2.0), "rest")
                seg.append(("episode", g, a0, pos))
            else:
                add(rest_slice(2.0), "rest")
                add(wrist(nv_root, 2, p, int(g), t), NONVOCAB[int(g)], "nonvocab", NONVOCAB[int(g)])
                add(rest_slice(2.0), "rest")
    return np.concatenate(xs), np.concatenate(labs), seg


class Recorder:
    def __init__(self, dec, osm):
        self.dec, self.osm, self.rows = dec, osm, []

    def decide(self, window, t_end_ns):
        f = td_features(window[None])
        d = self.dec.clf.decision(f)[0]
        p = np.exp(d - d.max()); p /= p.sum()
        self.rows.append((t_end_ns, p, float(self.osm.distance(f)[0])))
        i = int(np.argmax(p))
        return WindowDecision(self.dec.clf.classes_[i], float(p[i]), t_end_ns, 0, {})


def decisions(root, nv_root, p, cache: Path | None):
    if cache and cache.exists():
        z = np.load(cache, allow_pickle=True)
        return {k: z[k] for k in z.files}
    dec, osm = train(root, p)
    x, lab, seg = compose(root, nv_root, p)
    rec = Recorder(dec, osm)
    pipe = Pipeline(FS, 12, Montage("mono", RINGS), rec)
    for blk in ReplaySource(x, FS, block_ms=10.0).blocks():
        if blk.stream == "emg":
            pipe.process(blk)
    t = np.array([r[0] for r in rec.rows], np.int64)
    idx = np.minimum(np.round(t * FS / 1e9).astype(int), len(lab) - 1)
    out = {"t": t, "P": np.stack([r[1] for r in rec.rows]), "dist": np.array([r[2] for r in rec.rows]), "classes": dec.clf.classes_,
           "truth": lab[idx], "idx": idx, "n_samples": np.array(len(x)), "seg": np.array(seg, dtype=object),
           "thr": np.array([osm.threshold(q) for q in (0.99, 0.95, 0.9)])}
    if cache:
        np.savez(cache, **out)
    return out


def run_config(D: dict, c: dict) -> dict:
    P, classes, t, idx = D["P"], D["classes"], D["t"], D["idx"]
    order = np.argsort(-P, axis=1)
    top1, top2 = P[np.arange(len(P)), order[:, 0]], P[np.arange(len(P)), order[:, 1]]
    lab = classes[order[:, 0]].astype(object)
    rej = (top1 < c["min_posterior"]) | (top1 - top2 < c["min_margin"])
    if c["open_set_quantile"] is not None:
        rej |= D["dist"] > D["thr"][{0.99: 0, 0.95: 1, 0.9: 2}[c["open_set_quantile"]]]
    lab[rej] = "reject"
    cfg = InteractionConfig(activation_label="hand_open", clutch_label="hand_close", rest_label="rest", gesture_actions=ACTIONS,
                            confirm_windows=c["confirm_windows"], activation_requires_quiet_s=c["activation_requires_quiet_s"],
                            auto_disarm_after_actions=1 if c["one_shot"] else None)
    im, disp = InteractionManager(cfg), ActionDispatcher("disabled")
    cmds, arms, state_before = [], [], []
    for k in range(len(t)):
        state_before.append(im.state)
        for cmd in im.update(WindowDecision(lab[k], float(top1[k]), int(t[k]), 0, {})):
            disp.dispatch(cmd)
            if cmd.kind in ("action", "start_continuous"):
                cmds.append((int(idx[k]), cmd.label))
            elif cmd.kind == "state" and cmd.name == "ARMED" and im.log[-1]["why"] == "deliberate activation":
                arms.append(int(idx[k]))
    seg = D["seg"]
    episodes = [(s[1], s[2], s[3]) for s in seg if s[0] == "episode"]
    acts = [(s[2], s[3]) for s in seg if s[0] == "activation"]
    gests = {(s[1], s[2]): s[3] for s in seg if s[0] == "gesture"}
    used, success, act_ok, act_att, lat = set(), 0, 0, 0, []
    for g, e0, e1 in episodes:
        g0 = next(a for (gg, a) in gests if gg == g and e0 <= a < e1)
        a0 = next(a for a, b in acts if e0 <= a < g0)
        k0 = min(int(np.searchsorted(idx, a0)), len(idx) - 1)
        if state_before[k0] == "DISARMED":                 # an activation attempt only counts when the system was disarmed
            act_att += 1
            act_ok += any(a0 <= a < g0 for a in arms)
        hit = [j for j, (i, l) in enumerate(cmds) if g0 <= i < e1 and l == g and j not in used]
        if hit:
            used.add(hit[0]); success += 1; lat.append((cmds[hit[0]][0] - g0) / FS)
    unintended = [cmds[j] for j in range(len(cmds)) if j not in used]
    kinds = {"nonvocab": 0, "rest": 0, "other": 0}
    nv = [(s[2], s[3]) for s in seg if s[0] == "nonvocab"]
    for i, _ in unintended:
        if any(a <= i < b for a, b in nv):
            kinds["nonvocab"] += 1
        elif any(a <= i < b for a, b in [(s[2], s[3]) for s in seg if s[0] in ("gesture", "activation")]):
            kinds["other"] += 1
        else:
            kinds["rest"] += 1
    unint_arms = sum(not any(a0 <= a < a1 + int(1.0 * FS) for a0, a1 in acts) for a in arms)
    hours = float(D["n_samples"]) / FS / 3600
    return {"episodes": len(episodes), "success": success, "activation_attempts": act_att, "activations_detected": act_ok, "commands": len(cmds),
            "unintended_commands": len(unintended), "unintended_by_segment": kinds, "unintended_activations": unint_arms,
            "hours": hours, "onset_to_command_s": lat, "shadow_actions": disp.counts()["shadow_actions"],
            "executed_external_actions": disp.counts()["executed_external_actions"], "rejected_fraction": float(rej.mean())}


def aggregate(rows: list[dict]) -> dict:
    h = sum(r["hours"] for r in rows); n = sum(r["episodes"] for r in rows)
    lat = [v for r in rows for v in r["onset_to_command_s"]]
    return {"participants": len(rows), "hours": h, "episodes": n, "success_fraction": sum(r["success"] for r in rows) / n,
            "activation_attempts": sum(r["activation_attempts"] for r in rows),
            "activation_detected_fraction": sum(r["activations_detected"] for r in rows) / max(sum(r["activation_attempts"] for r in rows), 1),
            "unintended_commands": sum(r["unintended_commands"] for r in rows),
            "unintended_commands_per_h": sum(r["unintended_commands"] for r in rows) / h,
            "unintended_nonvocab_per_h": sum(r["unintended_by_segment"]["nonvocab"] for r in rows) / h,
            "unintended_activations_per_h": sum(r["unintended_activations"] for r in rows) / h,
            "participants_with_zero_unintended": sum(r["unintended_commands"] == 0 for r in rows),
            "onset_to_command_s_median": float(np.median(lat)) if lat else None,
            "onset_to_command_s_p95": float(np.percentile(lat, 95)) if lat else None,
            "rejected_fraction_mean": float(np.mean([r["rejected_fraction"] for r in rows])),
            "executed_external_actions": sum(r["executed_external_actions"] for r in rows),
            "shadow_actions": sum(r["shadow_actions"] for r in rows)}


def configs():
    keys = list(GRID)
    for vals in itertools.product(*GRID.values()):
        yield dict(zip(keys, vals))


def cname(c):
    return ",".join(f"{k}={c[k]}" for k in GRID)


def select(dev: dict) -> str:
    naive = dev[cname(NAIVE)]["success_fraction"]
    ok = [(k, v) for k, v in dev.items() if v["success_fraction"] >= 0.8 * naive]
    grid_order = {cname(c): i for i, c in enumerate(configs())}
    return min(ok, key=lambda kv: (kv[1]["unintended_commands_per_h"], kv[1]["unintended_activations_per_h"], -kv[1]["success_fraction"],
                                   grid_order[kv[0]]))[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True); ap.add_argument("--heldout-root", required=True); ap.add_argument("--nonvocab-root", required=True)
    ap.add_argument("--cache-dir"); ap.add_argument("--reselect", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    cd = Path(a.cache_dir) if a.cache_dir else None
    if cd:
        cd.mkdir(parents=True, exist_ok=True)
    DEV, HO = list(range(1, 11)), list(range(11, 21))
    Ddev = {p: decisions(Path(a.root), Path(a.nonvocab_root), p, cd / f"m10_ir_p{p}.npz" if cd else None) for p in DEV}
    dev = {}
    for c in configs():
        dev[cname(c)] = aggregate([run_config(Ddev[p], c) for p in DEV])
    sel = select(dev)
    if SEL_PATH.exists() and not a.reselect:
        prev = json.loads(SEL_PATH.read_text())
        if prev["selected"] != sel:
            raise SystemExit("selection differs from the frozen selection; refusing (use --reselect, which is recorded)")
        sel_doc = prev
    else:
        sel_doc = {"frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rule": __doc__.split("Selection (")[1].split("TEST =")[0].strip(),
                   "selected": sel, "naive": cname(NAIVE), "dev_selected": dev[sel], "dev_naive": dev[cname(NAIVE)],
                   "reselected": bool(a.reselect and SEL_PATH.exists())}
        SEL_PATH.write_text(json.dumps(sel_doc, indent=1))
    # ---- held-out test (participants 11-20): naive, selected and fixed reference configurations only
    refs = {"naive (M9 interaction)": NAIVE,
            "selected on dev": dict(next(c for c in configs() if cname(c) == sel)),
            "posterior 0.9 only": {**NAIVE, "min_posterior": 0.9},
            "open-set q0.95 only": {**NAIVE, "open_set_quantile": 0.95},
            "quiet 0.5 s + one-shot only": {**NAIVE, "activation_requires_quiet_s": 0.5, "one_shot": True}}
    Dho = {p: decisions(Path(a.heldout_root), Path(a.nonvocab_root), p, cd / f"m10_ir_p{p}.npz" if cd else None) for p in HO}
    test, dev_refs, per_part = {}, {}, {}
    for name, c in refs.items():
        rows = [run_config(Dho[p], c) for p in HO]
        test[name] = aggregate(rows)
        dev_refs[name] = dev[cname(c)]
        per_part[name] = {f"P{p}": {k: v for k, v in r.items() if k != "onset_to_command_s"} for p, r in zip(HO, rows)}
    # Pareto front on dev (success vs unintended/h)
    pts = sorted(((v["unintended_commands_per_h"], -v["success_fraction"], k) for k, v in dev.items()))
    front, best = [], -1.0
    for u, s, k in pts:
        if -s > best:
            front.append({"config": k, "unintended_commands_per_h": u, "success_fraction": -s}); best = -s
    out = {"schema": "gesture-os/m10-interaction-replay@1", "provenance": {"kind": "replay of public data", "dataset": "GRABMyo v1.1.0 (CC BY 4.0)",
           "evidence": "software verification of rejection/activation logic on spliced wet-electrode static holds; NOT E1 evidence and NOT an "
                       "estimate of real-world accidental actions (no daily activity, no transitions, rest EMG reused)"},
           "dispatcher_mode": "disabled", "method": __doc__, "grid": {k: list(v) for k, v in GRID.items()}, "n_configs": len(dev),
           "selection": sel_doc, "dev_reference_configs": dev_refs, "test_heldout": test, "test_per_participant": per_part,
           "dev_pareto_front": front, "runtime_s": round(time.time() - t0, 1)}
    (ROOT / "web/samples/m10_interaction_replay.json").write_text(json.dumps(out, indent=1, default=float))
    report(out)


def report(o):
    L = ["# M10 interaction-safeguard replay (GRABMyo; generated by `python/tools/m10_interaction_replay.py`)", "",
         "> Software verification of rejection and activation logic. Streams are spliced from 5 s static holds (wet electrodes, "
         "seated) with non-vocabulary movements inserted; rest EMG is reused within a run; there is no daily background activity. "
         "**Nothing here is E1 evidence or an estimate of accidental external actions (A2).** The dispatcher was `disabled`: "
         f"executed external actions = {sum(v['executed_external_actions'] for v in o['test_heldout'].values())}; all commands are shadow actions.", "",
         f"Selection rule (frozen {o['selection']['frozen_at']} before the held-out test): "
         + " ".join(o["selection"]["rule"].split("):", 1)[-1].split()), "",
         f"Selected: `{o['selection']['selected']}` ({o['n_configs']} configurations evaluated on development participants 1–10).", "",
         "## Held-out participants 11–20 (never used for any choice)", "",
         "| configuration | episodes succeeded | activations detected (attempts from DISARMED) | unintended commands / replayed h | of which during non-vocabulary movements / h | unintended activations / h | participants with 0 unintended | onset → command median (p95) s | windows rejected |",
         "|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    for name, v in o["test_heldout"].items():
        L.append(f"| {name} | {100 * v['success_fraction']:.0f} % ({v['episodes']}) | {100 * v['activation_detected_fraction']:.0f} % of {v['activation_attempts']} | "
                 f"{v['unintended_commands_per_h']:.1f} ({v['unintended_commands']}) | {v['unintended_nonvocab_per_h']:.1f} | {v['unintended_activations_per_h']:.1f} | "
                 f"{v['participants_with_zero_unintended']}/{v['participants']} | {v['onset_to_command_s_median']:.2f} ({v['onset_to_command_s_p95']:.2f}) | "
                 f"{100 * v['rejected_fraction_mean']:.0f} % |" if v["onset_to_command_s_median"] is not None else f"| {name} | 0 | – | – | – | – | – | – | – |")
    L += ["", f"Held-out replayed time: {o['test_heldout']['naive (M9 interaction)']['hours']:.2f} h.", "",
          "## Development participants 1–10 (same reference configurations)", "",
          "| configuration | episodes succeeded | unintended commands / replayed h | unintended activations / h |", "|---|---:|---:|---:|"]
    for name, v in o["dev_reference_configs"].items():
        L.append(f"| {name} | {100 * v['success_fraction']:.0f} % | {v['unintended_commands_per_h']:.1f} | {v['unintended_activations_per_h']:.1f} |")
    L += ["", "Development Pareto front (fewest unintended commands for a given success):", "", "| configuration | success | unintended / h |", "|---|---:|---:|"]
    for f in o["dev_pareto_front"]:
        L.append(f"| `{f['config']}` | {100 * f['success_fraction']:.0f} % | {f['unintended_commands_per_h']:.1f} |")
    L += ["", "Definitions: an episode succeeds when the intended command (or clutch start) occurs during its gesture or the following "
          "rest; every other command (wrong label, duplicate, during rest or a non-vocabulary movement) is unintended. An unintended "
          "activation is a DISARMED → ARMED transition outside an activation slice (+1 s). An activation attempt counts only when the system was "
          "DISARMED at the start of the slice. Rates are per replayed hour of spliced data."]
    (ROOT / "docs/reports/m10-interaction-replay.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
