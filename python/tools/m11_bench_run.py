"""M11 phantom-bench runner for the PiEEG-16 B1 candidate.

  python tools/m11_bench_run.py plan --config 16x2000
      print the test checklist (T1-T14) for one of the four configurations (12/16 ch x 1/2 kHz)
  python tools/m11_bench_run.py import --capture <pieeg-native-capture dir> --out <session dir> [--phantom phantom.json]
  python tools/m11_bench_run.py import-csv --csv <pieeg-server CSV> --rate 2000 --layout pieeg16-phantom-v1 --config-id ID --out DIR
  python tools/m11_bench_run.py analyze --session <session dir> [--f0 7.3] [--ladder] [--amp-in-uv A] [--out results.json]
  python tools/m11_bench_run.py timing --manifest runs.json [--out timing.json]
      M11b two-level inter-chip timing protocol (BG7 report, BG7b corrected residual, BG14 composite) over calibration, evaluation
      and sustained runs of one device configuration (gesture_os/rt/skew.py, research/m11b/bench_timing_gates.json)
  python tools/m11_bench_run.py timing-selftest
      R0: simulated timing scenarios -> web/samples/m11b_bench_timing_selftest.json, docs/reports/m11b-bench-timing-selftest.md
  python tools/m11_bench_run.py selftest
      R0 self-test: simulated captures (bench/pieeg_capture/simulate.py) run through the real capture tool as a separate process,
      the importer and the analysis; shows that each injected impairment is caught. Writes web/samples/m11_bench_selftest.json and
      docs/reports/m11-bench-selftest.md. Says nothing about hardware.

Hardware results: none. Purchase or loan of hardware is not authorized; every hardware row of the matrix is BLOCKED.
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.rt import bench as B  # noqa: E402
from gesture_os.rt import layout as L  # noqa: E402
from gesture_os.rt import pieeg_import as PI  # noqa: E402
from gesture_os.rt import skew as K  # noqa: E402
from gesture_os.rt.recorder import read_session  # noqa: E402

MATRIX = json.loads((ROOT / "research/m11/bench_matrix.json").read_text())
GATES = {g["id"]: g for g in json.loads((ROOT / "research/m10/bench_gates.json").read_text())["gates"]}
GATES.update({g["id"]: g for g in MATRIX["added_gates_proposed"]})
CAPTURE = ROOT / "bench/pieeg_capture/pieeg_capture.py"


def gate(gid: str, value) -> dict:
    g = GATES[gid]
    lim, op = g["limit"], g["op"]
    if op == "<=":
        ok = value <= lim
    elif op == ">=":
        ok = value >= lim
    elif op == "==":
        ok = value == lim
    else:
        ok = None
    return {"gate": gid, "value": value, "op": op, "limit": lim, "pass": None if ok is None else bool(ok)}


def analyze_session(path: str | Path, f0: float = 7.3, ladder: bool = False, amp_in_uv: float | None = None, tone: bool = True,
                    timing_rules: str = "m11b") -> dict:
    """Per-session bench gates. timing_rules="m11b" (default, architect M11b §1): the raw inter-chip offset is REPORTED (BG7),
    BG7b/BG14 need the multi-run timing protocol (`timing` subcommand) and are listed under "pending"; chip slips remain a
    per-session failure (they fail BG14 c/d). timing_rules="m11" reproduces the historical M11 gates (raw BG7 <= 50 us)."""
    if timing_rules not in ("m11", "m11b"):
        raise ValueError(f"unknown timing_rules {timing_rules!r}")
    s = read_session(path)
    m = s["meta"]
    if m.get("contact") == "body":
        raise SystemExit("bench analysis is for contact 'none'/'phantom' sessions only")
    rep = m.get("import_report", {})
    e = s["streams"]["emg"]
    fs = m["streams"]["emg"]["rate_hz"]
    x, counts = e["x_units"], e["x"]
    lay = L.load_layout(m["montage"]["layout_id"])
    n1 = len(lay["rings"][0]["electrodes"])
    chips = [list(range(n1)), list(range(n1, x.shape[1]))]
    has_seq = rep.get("sequence_available", "sample_seq" in e)
    seq = e.get("sample_seq") if has_seq else None
    r = {"session": str(path), "rate_hz": fs, "channels": int(x.shape[1]), "sequence_available": bool(has_seq),
         "simulated": rep.get("simulated"), "import": {k: rep.get(k) for k in ("frames", "ambiguous_codes", "values_not_pieeg_decoded",
                                                                             "scale_used", "scale_status", "capture_counters", "realtime")}}
    g = []
    if has_seq:
        r["sequence"] = B.sequence_audit(seq)
        g.append(gate("BG1a-visible-loss", r["sequence"]["loss_fraction"]))
    else:
        r["sequence"] = "UNVERIFIABLE: no per-sample sequence numbers (stock recorder, C1/C2)"
    r["duplicates"] = B.duplicate_frames(counts, chips)
    g.append(gate("BG13-duplicates", r["duplicates"]["duplicates"]))
    if tone:
        t = np.arange(min(len(x), int(10 * fs))) / fs           # strongest test-tone channel of each chip (best phase precision)
        best = [max(c, key=lambda k: B.sine_fit(x[:len(t), k], t, f0)[0]) for c in chips]
        r["tone_channels"] = best
        r["phase"] = {f"chip{k + 1}": B.phase_continuity(x[:, c], fs, f0, seq) for k, c in enumerate(best)}
        g.append(gate("BG1b-silent-loss", max(abs(v["missing_samples_est"]) for v in r["phase"].values())))
        r["interchip"] = B.interchip_slip(x, fs, f0, best[0], best[1], seq)
        g.append(gate("BG14-chip-slip", r["interchip"]["slips"]))
        if timing_rules == "m11":
            g.append(gate("BG7-skew", abs(r["interchip"]["offset_us_median"])))
            g.append(gate("BG7b-skew-stability", r["interchip"]["offset_us_span"]))
        else:
            g.append({"gate": "BG7-raw-offset", "value": r["interchip"]["offset_us_median"], "op": "report", "limit": None, "pass": None,
                      "span_us": r["interchip"]["offset_us_span"], "whole_samples": int(round(r["interchip"]["offset_samples_median"]))
                      if "offset_samples_median" in r["interchip"] else None})
            for gid in ("BG7b-corrected-residual", "BG14-timing-validity"):
                g.append({"gate": gid, "value": None, "op": "protocol", "limit": None, "pass": None,
                          "note": "needs independent calibration + evaluation + sustained runs: tools/m11_bench_run.py timing (M11b)"})
    else:
        r["phase"] = r["interchip"] = "not evaluated: no test tone in this test"
    rx = e["rx"]
    if has_seq and len(rx) > 10 and rx[:, -1].any():
        last = np.r_[rx[1:, 0], len(e["t_device_ns"])] - 1            # host receives a batch after its LAST sample
        r["clock"] = B.clock_audit(e["t_device_ns"][last], rx[:, -1])
        g.append(gate("BG2-rate", abs(r["clock"]["drift_ppm"])))
    cc = rep.get("capture_counters")
    if cc:
        g.append(gate("BG16-bad-frames", int(sum(cc["bad_frames"]))))
    rt = rep.get("realtime")
    if rt is not None:
        g.append(gate("BG17-realtime", bool(rt.get("sched_fifo"))))
    if ladder:
        idx = lay["acquisition"]["channel_index"]
        r["channel_order"] = B.channel_order_check(x, fs, f0, [(i % 16 + 1) / 16 for i in idx])
        g.append(gate("BG15-channel-order", r["channel_order"]["order_ok"]))
    if amp_in_uv:
        r["scale"] = B.absolute_scale(counts, fs, f0, amp_in_uv)
        used = rep.get("scale_used", "pieeg_decode")
        g.append(gate("BG18-scale", abs(r["scale"]["relative_error"][used])))
    full = Path(path) / "decoded_full.npy"
    if full.exists():
        r["decode_signature"] = B.decode_signature(np.load(full))
    r["gates"] = g
    r["failed"] = [x["gate"] for x in g if x["pass"] is False]
    r["pending"] = [x["gate"] for x in g if x["pass"] is None and x["op"] == "protocol"]
    r["timing_rules"] = timing_rules
    return r


def plan(config: str) -> str:
    c = next(c for c in MATRIX["configurations"] if c["id"] == config)
    out = [f"# Bench plan {config}: analyse {c['channels']} ch, acquire {c['acquire_channels']} ch at {c['rate_hz']} SPS, layout {c['layout']}",
           f"status: {MATRIX['status']}", ""]
    for t in MATRIX["tests"]:
        if t["configs"] == "all" or config in t["configs"]:
            out.append(f"[ ] {t['id']} {t['name']} | {t['signal']} | {t['duration']} | gates {', '.join(t['gates'])}"
                       + (f" | NOTE {t['note']}" if t["note"] else ""))
    out += ["", f"capture: python3 bench/pieeg_capture/pieeg_capture.py --channels 16 --rate {c['rate_hz']} --layout {c['layout']} "
            "--contact phantom --gpiochip <from gpiodetect> --config-id <id> --test <T> --seconds <s> --out <dir>"]
    return "\n".join(out)


# ---------------------------------------------------------------- self-test (R0)
SCENARIOS = {
    "clean_16x2000": ({"seconds": 60, "ladder": True, "seed": 1, "chip2_offset_us": 0.0}, 16, 2000, "pieeg16-phantom-v1", {}),
    "clean_12x1000": ({"seconds": 60, "ladder": True, "seed": 2, "chip2_offset_us": 0.0}, 16, 1000, "pieeg12-phantom-v1", {}),
    "impaired_16x2000": ({"seconds": 60, "ladder": True, "seed": 3, "ring_overflow": [[20000, 50]], "kernel_overflow": [[60000, 7]],
                          "late_reads": [[80000, 3]], "chip2_ppm": 40.0, "bad_chip1": [30000], "bad_chip2": [40000]}, 16, 2000,
                         "pieeg16-phantom-v1", {"visible_lost": 51, "silent_missing": 7, "duplicate_frames": 3, "chip2_ppm": 40,
                                                "bad_frames": [1, 1]}),
    "unsync_chips_16x2000": ({"seconds": 60, "ladder": True, "seed": 7, "chip2_offset_us": 180.0}, 16, 2000, "pieeg16-phantom-v1",
                             {"chip2_offset_us": 180, "chip2_ppm": 0}),
    "no_rt_16x2000": ({"seconds": 5, "ladder": True, "seed": 4, "rt_granted": False}, 16, 2000, "pieeg16-phantom-v1", {"rt_granted": False}),
    "scale_t14_16x2000": ({"seconds": 20, "ladder": False, "amp_uv": 1000.0, "seed": 5}, 16, 2000, "pieeg16-phantom-v1",
                          {"true_uv_per_count": "ads1299_gain1 (hypothesis C12)", "amp_in_uv": 1000.0}),
    "decode_zero_16x2000": ({"seconds": 10, "ladder": False, "amp_uv": 0.0, "noise_uv": 3.0, "seed": 6}, 16, 2000, "pieeg16-phantom-v1",
                            {"near-zero noise": "3 uV rms"}),
}


def _capture(tmp: Path, name: str, scen: dict, ch: int, rate: int, layout: str, extra: list[str] = ()) -> tuple[int, Path]:
    sp = tmp / f"{name}.json"
    sp.write_text(json.dumps(scen))
    out = tmp / f"{name}_capture"
    cmd = [sys.executable, str(CAPTURE), "--simulate", str(sp), "--out", str(out), "--channels", str(ch), "--rate", str(rate),
           "--seconds", str(scen["seconds"]), "--contact", "phantom", "--test", "selftest", "--config-id", "SIMULATED", "--layout", layout, *extra]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, out


def selftest() -> dict:
    sys.path.insert(0, str(ROOT / "bench/pieeg_capture"))
    import simulate as SIM  # noqa: E402  (hardware-free; no pieeg-core)
    rep = {"provenance": {"kind": "synthetic", "evidence_level": "R0",
                          "note": "simulated captures through the real capture tool (separate process), importer and analysis; no hardware measured"},
           "gates_status": "PROPOSED", "cases": {}}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name, (scen, ch, rate, layout, injected) in SCENARIOS.items():
            rc, cap = _capture(tmp, name, scen, ch, rate, layout)
            case = {"config": f"{L.load_layout(layout)['rings'][0]['electrodes'].__len__() * 2}ch x {rate}", "injected": injected, "capture_exit": rc}
            cm = json.loads((cap / "capture.json").read_text())
            case["capture_status"] = cm["status"]
            if rc != 0:
                case["abort_reason"] = cm.get("abort_reason")
                try:
                    PI.capture_to_session(cap, tmp / f"{name}_session")
                    case["import"] = "imported (unexpected)"
                except ValueError as e:
                    case["import"] = f"refused: {e}"
                rc2, cap2 = _capture(tmp, name + "_allow", scen, ch, rate, layout, ["--allow-non-rt"])
                PI.capture_to_session(cap2, tmp / f"{name}_allow_session")
                a = analyze_session(tmp / f"{name}_allow_session", ladder=True, timing_rules="m11")
                case["with_allow_non_rt"] = {"capture_exit": rc2, "failed": a["failed"], "realtime": a["import"]["realtime"]}
                rep["cases"][name] = case
                continue
            PI.capture_to_session(cap, tmp / f"{name}_session")
            a = analyze_session(tmp / f"{name}_session", ladder=bool(scen.get("ladder")), amp_in_uv=injected.get("amp_in_uv"),
                                tone=scen.get("amp_uv", 500.0) > 0, timing_rules="m11")
            case["analysis"] = a
            case["failed"] = a["failed"]
            rep["cases"][name] = case
        # stock CSV path from the clean capture: same samples, minus 100 frames dropped silently by the subscriber queue
        cap = tmp / "clean_16x2000_capture"
        fr = PI.read_capture(cap)["frames"]
        SIM.write_stock_csv((fr["seq"], fr["t_wall"], fr["x"]), tmp / "stock.csv", queue_drops=[(50000, 100)])
        r = PI.stock_csv_to_session(tmp / "stock.csv", tmp / "stock_session", 2000, "pieeg16-phantom-v1", "SIMULATED")
        a = analyze_session(tmp / "stock_session", ladder=True, timing_rules="m11")
        rep["cases"]["stock_csv_16x2000"] = {"config": "16ch x 2000", "injected": {"uncounted_queue_drop": 100}, "import_report": r,
                                             "analysis": a, "failed": a["failed"]}
    for c in rep["cases"].values():
        c.get("analysis", {}).pop("session", None)
    (ROOT / "web/samples/m11_bench_selftest.json").write_text(json.dumps(rep, indent=1, default=float))
    _report(rep)
    return rep


def _report(rep: dict) -> None:
    Lr = ["# M11 phantom-bench self-test on simulated PiEEG captures (R0)", "",
          "> **Synthetic (R0).** A simulator that mimics pieeg-core's documented behaviour fed the real capture tool (as a separate "
          "process), the importer and the analysis. It shows that each injected impairment is caught. **No hardware has been "
          "measured; nothing here is acquisition performance. B1 stays CANDIDATE.**", "",
          "| case | injected | capture | seq lost | silent missing (chip 1 / 2) | duplicates | chip slips | inter-chip offset µs (span) | bad frames | channel order | gates failed |",
          "|---|---|---|---:|---|---:|---:|---|---|---|---|"]
    for name, c in rep["cases"].items():
        a = c.get("analysis")
        if not a:
            w = c["with_allow_non_rt"]
            Lr.append(f"| {name} | {json.dumps(c['injected'])} | exit {c['capture_exit']} ({c['capture_status']}); import {c['import'][:60]} | – | – | – | – | – | – | – | "
                      f"with --allow-non-rt: {', '.join(w['failed']) or 'none'} |")
            continue
        sq = a["sequence"]["lost"] if isinstance(a["sequence"], dict) else "n/a (no seq)"
        if not isinstance(a["interchip"], dict):
            Lr.append(f"| {name} | {json.dumps(c['injected'])} | {c.get('capture_status', 'csv')} | {sq} | no tone | {a['duplicates']['duplicates']} | – | – | "
                      f"{(a['import'].get('capture_counters') or {}).get('bad_frames', '–')} | – | {', '.join(a['failed']) or 'none'} |")
            continue
        ph = " / ".join(str(int(round(v["missing_samples_est"]))) for v in a["phase"].values())
        co = a.get("channel_order", {}).get("order_ok", "–")
        bf = (a["import"].get("capture_counters") or {}).get("bad_frames", "–")
        Lr.append(f"| {name} | {json.dumps(c['injected'])} | {c.get('capture_status', 'csv')} | {sq} | {ph} | {a['duplicates']['duplicates']} | "
                  f"{a['interchip']['slips']} | {a['interchip']['offset_us_median']:.0f} ({a['interchip']['offset_us_span']:.0f}) | {bf} | {co} | {', '.join(a['failed']) or 'none'} |")
    sc = rep["cases"]["scale_t14_16x2000"]["analysis"]["scale"]
    ds = rep["cases"]["decode_zero_16x2000"]["analysis"]["decode_signature"]
    dc = rep["cases"]["clean_16x2000"]["analysis"]["decode_signature"]
    Lr += ["", "**BG7 (raw inter-chip skew ≤ 50 µs) fails in every case by construction.** pieeg-core reads chip 2 only after chip 1 and "
           "after chip 2's own next DRDY edge (C5). With synchronous chips (clean cases) chip-1 sample n is paired with chip-2 sample n + 1: "
           "a constant one-sample skew (≈ 500 µs at 2 kHz, 1,000 µs at 1 kHz), stable (BG7b) and slip-free, so it could be removed by "
           "integer realignment. Unsynchronised chips give a constant fractional offset (or drift and slips, impaired case). Whether "
           "BG7 applies to raw or compensated data is an architect decision; on hardware, T2/T3 show which regime the board is in.",
           "", "Additional checks:", "",
           f"- **T14 absolute scale** (simulated hypothesis: true LSB = ADS1299 gain-1 rule): implied {sc['implied_uv_per_count']:.4f} µV/count, "
           f"nearest candidate `{sc['nearest']}`; error vs the pieeg-core scale {sc['relative_error']['pieeg_decode'] * 100:+.1f} % → BG18 fails as intended. "
           "On hardware this test decides which scale is right.",
           f"- **Decode signature** (C13): density ratio of decoded values 0/1 vs neighbours = {ds['ratio_01_vs_neighbours']:.2f} with a near-zero "
           f"noisy input (≈ 2 expected for the +2 negative offset); {dc['ratio_01_vs_neighbours']:.2f} on the large-signal record (uninformative there).",
           "- **Stock CSV** (pieeg-server recorder): sequence audit impossible; the uncounted 100-frame queue drop is visible only through phase "
           "continuity (limit: jumps below fs/(2·f0) = 137 samples at 2 kHz with a 7.3 Hz tone are unambiguous).",
           "- **No RT**: the capture tool refuses to record when the read thread is not SCHED_FIFO; an explicitly allowed non-RT run is "
           "labelled and fails BG17.", ""]
    (ROOT / "docs/reports/m11-bench-selftest.md").write_text("\n".join(Lr) + "\n")
    print("\n".join(Lr))


# ---------------------------------------------------------------- M11b two-level inter-chip timing protocol
def _chip_cols(layout_id: str, n_cols: int) -> tuple[list, list]:
    n1 = len(L.load_layout(layout_id)["rings"][0]["electrodes"])
    return list(range(n1)), list(range(n1, n_cols))


def timing_from_manifest(manifest: str | Path) -> dict:
    """Real bench runs -> BG7 / BG7b / BG14 (skew.evaluate_timing). Manifest schema: gesture-os/bench-timing-runs@1
    {"config_id", "f_coarse", "f_fine", "runs": [{"run_id", "session", "role", "restart", "ch_a", "ch_b", "control": [i, j]}],
     "loopback_p95_s": <T8 result or null>, "loopback_source": "...",
     "drdy": {"<rate>": {"csv": "<logic-analyser transitions CSV>", "mapping": {"DRDY1": col, "DRDY2": col, "CS1": col, "CS2": col}}}}"""
    mp = Path(manifest)
    M = json.loads(mp.read_text())
    runs = timing_runs_from_manifest(mp, M)
    drdy = {}
    for rate, d in (M.get("drdy") or {}).items():
        tr = K.parse_transitions_csv(mp.parent / d["csv"], d["mapping"])
        drdy[float(rate)] = K.drdy_analysis(tr["drdy_a_ns"], tr["drdy_b_ns"], float(rate), tr["cs_a_ns"], tr["cs_b_ns"])
    rep = K.evaluate_timing(runs, loopback_p95_s=M.get("loopback_p95_s"), drdy=drdy)
    rep["manifest"] = str(mp)
    rep["loopback_source"] = M.get("loopback_source")
    return rep


def timing_runs_from_manifest(mp: Path, M: dict) -> list:
    """TimingRun list from a bench-timing manifest (phantom/none sessions with per-sample sequence numbers only)."""
    runs = []
    for d in M["runs"]:
        sp = (mp.parent / d["session"]).resolve()
        s = read_session(sp)
        m = s["meta"]
        if m.get("contact") == "body":
            raise SystemExit("timing analysis is for contact 'none'/'phantom' sessions only")
        e = s["streams"]["emg"]
        if "sample_seq" not in e:
            raise SystemExit(f"{sp}: no per-sample sequence numbers; timing protocol needs the capture tool (C1/C2)")
        x = e["x_units"]
        _, chip_b = _chip_cols(m["montage"]["layout_id"], x.shape[1])
        runs.append(K.TimingRun(d["run_id"], M["config_id"], float(m["streams"]["emg"]["rate_hz"]), d["restart"], d["role"], x,
                                d["ch_a"], d["ch_b"], chip_b, tuple(d["control"]) if d.get("control") else None,
                                M.get("f_coarse", 7.3), M.get("f_fine"), e["sample_seq"]))
        if m.get("device_config_id") not in (None, M["config_id"]):
            raise SystemExit(f"{sp}: device_config_id {m.get('device_config_id')} != manifest config_id {M['config_id']}")
    return runs


def _sim_timing_run(rate: int, seconds: float, seed: int, off_us: float = 0.0, ppm: float = 0.0, extra_lag: int = 0,
                    chip_b_skip_at: tuple = ()) -> tuple[np.ndarray, np.ndarray]:
    """Simulated capture (bench/pieeg_capture/simulate.py generator, in-process) reduced to the timing columns:
    [chip-A ch 6, chip-A ch 7 (test), chip-B ch 15 (test)]. extra_lag: chip-B values delivered k frames late (a FIFO/buffering
    fault: frame n carries chip-B conversion n - k, i.e. an apparent sampling offset of 1 - k samples);
    chip_b_skip_at: a chip-2 conversion missed at that frame (readout overrun), later chip-B values one sample late (slip)."""
    sys.path.insert(0, str(CAPTURE.parent))
    import simulate as SIM  # noqa: E402
    pad = (extra_lag + len(chip_b_skip_at) + 2) / rate                 # keep the nominal duration after trimming
    sc = {"seconds": seconds + pad, "seed": seed, "chip2_offset_us": off_us, "chip2_ppm": ppm, "f1": 100.0, "amp1_uv": 200.0, "ladder": True}
    g = SIM.SimulatedNativeAcquisition(16, rate, sc)
    g.start()
    fr = g._frames
    x, seq = fr["x"][:, [6, 7, 15]].copy(), fr["seq"].astype(np.int64)
    if extra_lag:
        x[extra_lag:, 2] = x[:-extra_lag, 2]
        x, seq = x[extra_lag:], seq[extra_lag:]
    for k in chip_b_skip_at:
        x[k:-1, 2] = x[k + 1:, 2]
        x, seq = x[:-1], seq[:-1]
    return x, seq


def _sim_drdy(rate: int, off_us: float, ppm: float, seconds: float = 10.0, read_us: float = 60.0, cs_us: float = 40.0) -> dict:
    """Simulated logic-analyser record matching the simulator: DRDY edges of both chips, CS end of each transfer
    (chip 1 read right after DRDY1, chip 2 read after chip 1 and after chip 2's next DRDY, C5)."""
    n = int(seconds * rate)
    a = np.arange(n) / rate
    fs2 = rate * (1 + ppm * 1e-6)
    b = off_us * 1e-6 + np.arange(-2, n + 4) / fs2
    b = b[(b >= 0) & (b <= a[-1] + 2 / rate)]
    nxt = b[np.clip(np.searchsorted(b, a + read_us * 1e-6), 0, len(b) - 1)]
    ns = lambda v: np.round(v * 1e9).astype(np.int64)  # noqa: E731
    cs_a = (ns(a + 5e-6), ns(a + cs_us * 1e-6))                        # chip 1: read right after its DRDY
    cs_b = (ns(nxt + 5e-6), ns(nxt + cs_us * 1e-6))                    # chip 2: after chip 1 and after its own next DRDY (C5)
    return K.drdy_analysis(ns(a), ns(b), rate, cs_a, cs_b)


TIMING_SCENARIOS = {
    "shared_clock_c5": {"expect": "PASS", "injected": "shared clock, synchronous start; pieeg-core reads chip 2 after chip 1 (C5)"},
    "shared_clock_c5_phase_only": {"expect": "FAIL: BG14 e, f not measured", "injected": "as shared_clock_c5, but no logic-analyser record and no loopback (T8) result",
                                   "drdy": False, "loopback": None},
    "separate_start_offsets": {"expect": "FAIL: no valid calibration (spread), BG7b on raw", "injected": "shared clock, chip 2 starts at a different sub-sample instant after every restart (30-470 us)",
                               "off": "random"},
    "separate_clocks_20ppm": {"expect": "FAIL: slips, drift", "injected": "chip 2 on its own crystal, +20 ppm", "ppm": 20.0},
    "excessive_buffering": {"expect": "FAIL: BG14e excessive raw offset", "injected": "chip-B values delivered 4 frames late at every restart (stable FIFO fault)", "extra_lag": 4},
    "missed_conversion_sustained": {"expect": "FAIL: BG14 c, d slip", "injected": "one chip-2 conversion missed (readout overrun) during each sustained run", "skip": True},
    "calibration_reused": {"expect": "FAIL: BG14b not independent", "injected": "evaluation runs are the calibration runs (same run ids and restarts)", "reuse": True},
}
SELFTEST_DURATIONS = {"calibration": 120.0, "evaluation": 60.0, "sustained": 300.0}


def timing_selftest() -> dict:
    """R0: every M11b timing scenario through skew.evaluate_timing. Durations are shortened (simulation cost); the sustained
    minimum is overridden to 300 s for the self-test only (the bench protocol requires 1800 s)."""
    G = K.load_timing_gates()
    G["protocol"]["sustained"]["min_duration_s"] = SELFTEST_DURATIONS["sustained"]
    rng = np.random.default_rng(11)
    out = {"provenance": {"kind": "synthetic", "evidence_level": "R0",
                          "note": "simulated captures (bench/pieeg_capture/simulate.py generator, in-process) and simulated logic-analyser "
                                  "records; loopback p95 0.012 s is an ASSUMED stand-in for a T8 result. No hardware measured."},
           "gates": "research/m11b/bench_timing_gates.json (PROPOSED; 50 us provisional)",
           "selftest_overrides": {"sustained.min_duration_s": SELFTEST_DURATIONS["sustained"], "durations_s": SELFTEST_DURATIONS},
           "cases": {}}
    for name, sc in TIMING_SCENARIOS.items():
        runs, drdy, seed = [], {}, 100
        for rate in G["protocol"]["rates_hz"]:
            plan = [("calibration", f"C{i}") for i in range(3)] + [("evaluation", f"E{i}") for i in range(2)] + [("sustained", "S0")]
            offs = {}
            for role, rs in plan:
                seed += 1
                off = float(rng.uniform(30, 470)) if sc.get("off") == "random" else 0.0
                offs[rs] = off
                skip = (int(SELFTEST_DURATIONS[role] * rate * 0.6),) if (sc.get("skip") and role == "sustained") else ()
                x, seq = _sim_timing_run(rate, SELFTEST_DURATIONS[role], seed, off, sc.get("ppm", 0.0), sc.get("extra_lag", 0), skip)
                rid, rst = f"{rate}-{rs}", f"{rate}-{rs}"
                if sc.get("reuse") and role == "evaluation":
                    j = int(rs[1:])
                    rid = rst = f"{rate}-C{j}"
                    x, seq = next((r.x, r.sample_index) for r in runs if r.run_id == rid)
                runs.append(K.TimingRun(rid, "SIMULATED-pieeg16", float(rate), rst, role, x, 1, 2, [2], (0, 1), 7.3, 100.0, seq,
                                        note=f"chip2_offset_us={off:.0f}"))
            if sc.get("drdy", True):
                drdy[float(rate)] = _sim_drdy(rate, offs["C0"], sc.get("ppm", 0.0))
        rep = K.evaluate_timing(runs, G, loopback_p95_s=sc.get("loopback", 0.012), drdy=drdy)
        out["cases"][name] = {"injected": sc["injected"], "expected": sc["expect"], "result": rep}
    (ROOT / "web/samples/m11b_bench_timing_selftest.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    _timing_report(out)
    return out


def _f(v, d=0):
    return "–" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.{d}f}"


def _timing_report(o: dict) -> None:
    Lr = ["# M11b inter-chip timing protocol: self-test on simulated captures (R0)", "",
          "> **Synthetic (R0).** Simulated PiEEG-style captures and logic-analyser records exercise the two-level timing evaluator "
          "(`gesture_os/rt/skew.py`, gates `research/m11b/bench_timing_gates.json`, PROPOSED; BG7b 50 µs provisional). The loopback "
          "p95 of 12 ms is an ASSUMED stand-in for a T8 result. **No hardware has been measured; B1 stays CANDIDATE.** Durations are "
          "shortened for simulation cost (calibration 120 s, evaluation 60 s, sustained 300 s; the bench protocol requires 1,800 s "
          "sustained).", "",
          "Protocol per rate (1,000 and 2,000 SPS): 3 calibration restarts → constant skew; 2 further evaluation restarts and 1 sustained "
          "run → corrected residual. Tones 7.3 Hz (coarse, unambiguous) + 100 Hz (fine).", "",
          "| scenario | injected | raw offset median µs, 1 kHz / 2 kHz (BG7, report) | calibration valid 1k / 2k | correction | BG7b worst p99 µs | BG14 failed sub-checks | timing pass | expected |",
          "|---|---|---|---|---|---:|---|---|---|"]
    for name, c in o["cases"].items():
        r = c["result"]
        med = {}
        for rid, v in r["runs"].items():
            med.setdefault(int(v["rate_hz"]), []).append(v["raw"]["offset_us_median"])
        raw = " / ".join(f"{np.min(med[k]):.0f}–{np.max(med[k]):.0f}" if np.ptp(med[k]) > 5 else f"{np.median(med[k]):.0f}" for k in sorted(med))
        cv = " / ".join("yes" if r["calibration"][k]["valid"] else "no" for k in sorted(r["calibration"], key=int))
        corr = "; ".join(f"{k}: {v['correction']['mode']} {v['correction']['shift_samples']}+{v['correction']['fraction']:.2f}"
                         for k, v in sorted(r["calibration"].items(), key=lambda kv: int(kv[0])) if v["valid"]) or "none permitted"
        Lr.append(f"| {name} | {c['injected']} | {raw} | {cv} | {corr} | {_f(r['BG7b']['value_us'], 1)} | "
                  f"{', '.join(r['BG14']['failed']) or 'none'} | {'PASS' if r['bench_timing_pass'] else 'FAIL'} | {c['expected']} |")
    sc = o["cases"]["shared_clock_c5"]["result"]
    e = sc["BG14"]["subchecks"]["e_timing_budget"]
    f = sc["BG14"]["subchecks"]["f_adc_conversion_timing"]["per_rate"]
    Lr += ["", "Reading the shared-clock case:", "",
           "- The raw offset is exactly one sample (1,000 µs at 1 kHz, 500 µs at 2 kHz): chip 2 is read after its next DRDY edge (C5). "
           "Raw BG7 would fail; it is now reported, not gated.",
           f"- The logic-analyser record shows DRDY edges of both chips coincide (conversion offset {f['2000']['conversion_offset_span_us']:.1f} µs span); "
           f"the phase constant is {f['2000']['paired_whole_samples']} paired sample {f['2000']['phase_minus_drdy_us']:+.2f} µs: the skew is a "
           "pairing (read-order) artefact, not a sampling-instant difference. Without that record (phase-only case) the same data cannot "
           "distinguish the two, and BG14f fails as not measured.",
           f"- Whole-sample realignment adds {e['alignment_latency_s'] * 1e3:.1f} ms latency; loopback + alignment {e['acquisition_transport_s'] * 1e3:.0f} ms "
           f"≤ {e['acquisition_transport_limit_s'] * 1e3:.0f} ms.",
           "- Common-mode residual of a software-derived cross-chip bipolar at the BG7b value: " + ", ".join(
               f"{k.replace('_hz', ' Hz')} {v * 100:.2f} %" for k, v in e["cross_chip_bipolar_common_mode_residual_at_bg7b"].items()) +
           " (at the 50 µs limit: 1.6 % at 50 Hz, 4.7 % at 150 Hz, 14 % at 450 Hz; uncorrected one-sample skew at 2 kHz: 16 %, 47 %, > 100 %).", ""]
    (ROOT / "docs/reports/m11b-bench-timing-selftest.md").write_text("\n".join(Lr) + "\n")
    print("\n".join(Lr))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("--config", required=True, choices=[c["id"] for c in MATRIX["configurations"]])
    p = sub.add_parser("import"); p.add_argument("--capture", required=True); p.add_argument("--out", required=True); p.add_argument("--phantom")
    p.add_argument("--scale", default="pieeg_decode", choices=["pieeg_decode", "ads1299_gain1"])
    p = sub.add_parser("import-csv"); p.add_argument("--csv", required=True); p.add_argument("--rate", type=float, required=True)
    p.add_argument("--layout", required=True); p.add_argument("--config-id", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("analyze"); p.add_argument("--session", required=True); p.add_argument("--f0", type=float, default=7.3)
    p.add_argument("--ladder", action="store_true"); p.add_argument("--amp-in-uv", type=float); p.add_argument("--out")
    sub.add_parser("selftest")
    p = sub.add_parser("timing"); p.add_argument("--manifest", required=True); p.add_argument("--out")
    sub.add_parser("timing-selftest")
    a = ap.parse_args()
    if a.cmd == "plan":
        print(plan(a.config))
    elif a.cmd == "import":
        ph = json.loads(Path(a.phantom).read_text()) if a.phantom else None
        print(json.dumps(PI.capture_to_session(a.capture, a.out, ph, a.scale, repo_root=ROOT), indent=1, default=str))
    elif a.cmd == "import-csv":
        print(json.dumps(PI.stock_csv_to_session(a.csv, a.out, a.rate, a.layout, a.config_id, repo_root=ROOT), indent=1, default=str))
    elif a.cmd == "analyze":
        r = analyze_session(a.session, a.f0, a.ladder, a.amp_in_uv)
        txt = json.dumps(r, indent=1, default=float)
        if a.out:
            Path(a.out).write_text(txt)
        print(txt)
    elif a.cmd == "timing":
        r = timing_from_manifest(a.manifest)
        txt = json.dumps(r, indent=1, default=float)
        if a.out:
            Path(a.out).write_text(txt)
        print(txt)
    elif a.cmd == "timing-selftest":
        timing_selftest()
    else:
        selftest()


if __name__ == "__main__":
    main()
