"""M9 end-to-end replay of the real-time chain on GRABMyo trials (software verification only; NOT E1 evidence).

  python tools/m9_rt_replay.py --root <GRABMyo dir> [--participants 1-10] [--montage car|bipolar|mono]
Writes web/samples/m9_rt_replay.json and docs/reports/m9-rt-replay.md.

Per participant: the decoder is trained on day-1 trials (causal filter -> montage -> 200 ms windows / 50 ms hop -> TD + LDA);
a day-8 stream is composed from that participant's day-8 trials (runs 1-7, gestures in a seeded random order, each 5 s
gesture trial followed by a 2 s segment of a rest trial; the 10 s relaxation periods of the protocol were not recorded) and
streamed in 10 ms blocks through Pipeline -> InteractionManager -> ActionDispatcher(mode='dry_run').
Interaction mapping (illustrative): activation = hand_open held >= 0.4 s; clutch = hand_close (continuous control while held);
discrete: lateral_prehension -> next_slide, thumb_index_opposition -> media_play_pause, index_extension -> scroll_down,
wrist_extension -> volume_up, wrist_flexion -> volume_down.
Measured: per-block compute time on THIS machine, onset -> first matching command latency, commands whose label differs from
the true label at decision time ('false commands', per replayed hour), and dispatch-side safe-stop time. Spliced trials have
artificial transitions and no background activity, so false-command rates here are NOT estimates of real-world accidental actions.
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
from m8_grabmyo_baseline import read_record, GESTURES, FS, parse_range  # noqa: E402
from gesture_os.rt.pipeline import Pipeline, Montage, EmgDecoder, StreamingFilter, Windower  # noqa: E402
from gesture_os.rt.interaction import InteractionManager, InteractionConfig  # noqa: E402
from gesture_os.rt.actions import ActionDispatcher  # noqa: E402
from gesture_os.rt.sources import ReplaySource  # noqa: E402
from gesture_os.sensing.gates import evaluate  # noqa: E402

NAME = {k: v.replace("rest", "rest") for k, v in GESTURES.items()}
RINGS = [list(range(0, 6)), list(range(6, 12))]


def wrist(root, s, p, g, t):
    x, names = read_record(root / f"session{s}_participant{p}_gesture{g}_trial{t}")
    return x[:, [names.index(f"W{i}") for i in range(1, 13)]]


def train_decoder(root, p, montage, session=1, runs=range(1, 8)):
    by = {}
    for g in GESTURES:
        for t in runs:
            x = wrist(root, session, p, g, t)
            f, m = StreamingFilter(FS, 12), Montage(montage, RINGS)
            y = m.apply(f.process(x))[int(0.5 * FS):]                 # steady state for training labels
            w = Windower(int(0.2 * FS), int(0.05 * FS), y.shape[1])
            by.setdefault(NAME[g], []).extend(win for win, _ in w.push(y, np.arange(len(y))))
    return EmgDecoder.train(by)


def compose_stream(root, p, s, seed, runs=range(1, 8)):
    rng = np.random.default_rng(seed)
    xs, labs = [], []
    order = [g for g in GESTURES if g != 17]
    for t in runs:
        rest = wrist(root, s, p, 17, t)
        for g in rng.permutation(order):
            x = wrist(root, s, p, int(g), t)
            xs += [x, rest[:int(2 * FS)]]; labs += [np.full(len(x), NAME[int(g)], object), np.full(int(2 * FS), "rest", object)]
    return np.concatenate(xs), np.concatenate(labs)


def run_participant(root, p, montage, mode="cross_day"):
    if mode == "cross_day":                                   # day-1 model, replay all day-8 runs
        dec = train_decoder(root, p, montage); x, lab = compose_stream(root, p, 2, seed=p)
    else:                                                     # calibrated on day-8 runs 1-3, replay day-8 runs 4-7
        dec = train_decoder(root, p, montage, session=2, runs=range(1, 4)); x, lab = compose_stream(root, p, 2, seed=p, runs=range(4, 8))
    cfg = InteractionConfig(activation_label="hand_open", clutch_label="hand_close", rest_label="rest",
                            gesture_actions={"lateral_prehension": "next_slide", "thumb_index_opposition": "media_play_pause",
                                             "index_extension": "scroll_down", "wrist_extension": "volume_up", "wrist_flexion": "volume_down"})
    pipe, im, disp = Pipeline(FS, 12, Montage(montage, RINGS), dec), InteractionManager(cfg), ActionDispatcher("dry_run", feedback=lambda c: None)
    t_dev_to_idx = lambda t_ns: int(round(t_ns * FS / 1e9))
    onsets = np.flatnonzero(np.r_[True, lab[1:] != lab[:-1]])
    false_cmd, cmds, n_dec, correct_dec = 0, [], 0, 0
    for blk in ReplaySource(x, FS, block_ms=10.0).blocks():
        if blk.stream != "emg":
            continue
        for d in pipe.process(blk):
            i = min(t_dev_to_idx(d.t_window_end_device_ns), len(lab) - 1)
            n_dec += 1; correct_dec += d.label == lab[i]
            for c in im.update(d):
                disp.dispatch(c)
                if c.kind in ("action", "start_continuous"):
                    cmds.append((i, c.label, c.kind))
                    false_cmd += c.label != lab[i]
    # onset -> first matching command (gesture segments only)
    lat = []
    for k, o in enumerate(onsets):
        g = lab[o]
        end = onsets[k + 1] if k + 1 < len(onsets) else len(lab)
        hit = [i for i, l, _ in cmds if o <= i < end and l == g]
        if g in cfg.gesture_actions or g == cfg.clutch_label:
            lat.append((hit[0] - o) / FS if hit else None)
    hours = len(x) / FS / 3600
    comp = np.array(pipe.compute_ns) / 1e6
    return {"participant": p, "replayed_s": len(x) / FS, "window_decision_accuracy": correct_dec / max(n_dec, 1),
            "commands": len(cmds), "false_commands": int(false_cmd), "false_commands_per_replayed_hour": false_cmd / hours,
            "gesture_segments": len(lat), "segments_recognised": int(sum(v is not None for v in lat)),
            "onset_to_command_s": [v for v in lat if v is not None], "states": [e["to"] for e in im.log],
            "block_compute_ms": {"p50": float(np.percentile(comp, 50)), "p95": float(np.percentile(comp, 95)), "max": float(comp.max())},
            "latency": disp.latency, "external_actions_executed": disp.external_actions}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", required=True); ap.add_argument("--participants", default="1-10")
    ap.add_argument("--montage", default="car", choices=["car", "bipolar", "mono"]); a = ap.parse_args()
    t0 = time.time(); P = parse_range(a.participants)
    modes = {}
    for mode in ("cross_day", "calibrated"):
        modes[mode] = [run_participant(Path(a.root), p, a.montage, mode) for p in P]
    rows = modes["cross_day"]
    allc = np.concatenate([np.array(r["onset_to_command_s"]) for r in rows if r["onset_to_command_s"]])
    comp95 = [r["block_compute_ms"]["p95"] for r in rows]
    results_like = {"schema": "gesture-os/e1-results@1", "provenance": "REPLAY of spliced GRABMyo trials — software verification, NOT E1 evidence",
                    "vocabulary": ["lateral_prehension", "thumb_index_opposition", "index_extension", "wrist_extension", "wrist_flexion", "hand_open", "hand_close"],
                    "participants": {f"G{r['participant']:02d}": {"latency": r["latency"],
                                                                 "false_actions": {"events": r["false_commands"], "monitored_hours": r["replayed_s"] / 3600}} for r in rows}}
    gates = json.loads((ROOT / "research/m9/acceptance_gates.json").read_text())
    gate_rep = evaluate(gates, results_like)
    def msum(rs):
        c = np.concatenate([np.array(r["onset_to_command_s"]) for r in rs if r["onset_to_command_s"]])
        return {"window_decision_accuracy_mean": float(np.mean([r["window_decision_accuracy"] for r in rs])),
                "segments_recognised_fraction": sum(r["segments_recognised"] for r in rs) / sum(r["gesture_segments"] for r in rs),
                "false_commands_total": sum(r["false_commands"] for r in rs), "replayed_hours": sum(r["replayed_s"] for r in rs) / 3600,
                "false_commands_per_replayed_hour": sum(r["false_commands"] for r in rs) / (sum(r["replayed_s"] for r in rs) / 3600),
                "onset_to_command_s_median": float(np.median(c)) if len(c) else None}
    out = {"schema": "gesture-os/m9-rt-replay@1", "milestone": "M9", "montage": a.montage, "participants": rows,
           "modes": {m: msum(rs) for m, rs in modes.items()}, "participants_calibrated": modes["calibrated"],
           "summary": {"onset_to_command_s_median": float(np.median(allc)), "onset_to_command_s_p95": float(np.percentile(allc, 95)),
                       "segments_recognised_fraction": sum(r["segments_recognised"] for r in rows) / sum(r["gesture_segments"] for r in rows),
                       "false_commands_total": sum(r["false_commands"] for r in rows), "replayed_hours": sum(r["replayed_s"] for r in rows) / 3600,
                       "block_compute_ms_p95_max": float(max(comp95)), "external_actions_executed": sum(r["external_actions_executed"] for r in rows)},
           "gate_report_on_replay": {g["id"]: {k: g.get(k) for k in ("value", "ci", "point_pass", "demonstrated", "exceedances")} for g in gate_rep["gates"]
                                     if g["id"].startswith(("A2", "A4", "A5", "A6"))},
           "method": __doc__.split("Per participant:", 1)[1].split('"""')[0].strip(), "runtime_s": round(time.time() - t0, 1)}
    (ROOT / "web/samples/m9_rt_replay.json").write_text(json.dumps(out, indent=1, default=float))
    report(out)
    print(json.dumps(out["summary"], indent=1)); print(json.dumps(out["gate_report_on_replay"], indent=1, default=float))


def report(o):
    s = o["summary"]
    L = ["# M9: real-time chain replay on GRABMyo (generated by `python/tools/m9_rt_replay.py`)", "",
         "> Software verification of the streaming chain (causal filter → montage → windows → decoder → interaction manager → "
         "dispatcher in dry-run). The stream is spliced from 5 s static-hold trials with 2 s rest segments; it has no real "
         "transitions and no background activity. **Nothing here is E1 evidence or an estimate of accidental actions.**", "",
         f"Montage `{o['montage']}`; {len(o['participants'])} participants; {s['replayed_hours'] * 60:.0f} min replayed in 10 ms blocks.", "",
         "| participant | window decisions correct | gesture segments recognised | commands | false commands (/replayed h) | onset → command median (s) | block compute p95 (ms) | external actions executed |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in o["participants"]:
        med = np.median(r["onset_to_command_s"]) if r["onset_to_command_s"] else float("nan")
        L.append(f"| G{r['participant']:02d} | {100 * r['window_decision_accuracy']:.1f} % | {r['segments_recognised']}/{r['gesture_segments']} | {r['commands']} | "
                 f"{r['false_commands']} ({r['false_commands_per_replayed_hour']:.0f}) | {med:.2f} | {r['block_compute_ms']['p95']:.2f} | {r['external_actions_executed']} |")
    L += ["", f"Onset → first matching command: median {s['onset_to_command_s_median']:.2f} s, p95 {s['onset_to_command_s_p95']:.2f} s (includes 200 ms windows, "
          "3-window confirmation and, for the first gesture, the activation hold). Per-block compute p95 ≤ "
          f"{s['block_compute_ms_p95_max']:.2f} ms on this container (the rig PC must be measured).", "",
          "| mode | window decisions correct | gesture segments recognised | false commands / replayed h | onset → command median (s) |", "|---|---:|---:|---:|---:|"]
    for m, v in o["modes"].items():
        L.append(f"| {m} | {100 * v['window_decision_accuracy_mean']:.1f} % | {100 * v['segments_recognised_fraction']:.0f} % | {v['false_commands_per_replayed_hour']:.0f} | {v['onset_to_command_s_median']:.2f} |")
    L += ["", "`cross_day`: day-1 decoder replayed on day 8 (re-applied electrodes). `calibrated`: decoder trained on day-8 runs 1–3, "
          "replayed on runs 4–7 (same application).", "",
          "Gate evaluator exercised on the replay log (format check of the chain, not a verdict):", "", "| gate | value | CI | point pass | demonstrated |", "|---|---|---|---|---|"]
    for k, g in o["gate_report_on_replay"].items():
        L.append(f"| {k} | {g.get('value')} | {g.get('ci')} | {g.get('point_pass')} | {g.get('demonstrated')} |")
    L += ["", "**Reading.** The dispatcher-side safe-stop and post-recognition latencies are sub-millisecond in software, so the "
          "≤ 100 ms / ≤ 200 ms budgets will be dominated by acquisition transport, windowing and the clutch-release detection "
          "itself (release is detected one 50 ms hop after the clutch label disappears, plus the window length). False commands "
          "during spliced holds show why an activation layer, confirmation windows and a refractory period are mandatory; real "
          "accidental-action rates must come from continuous E1b/E1c wear including background activity."]
    (ROOT / "docs/reports/m9-rt-replay.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
