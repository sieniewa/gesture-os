"""M11 phantom-bench runner for the PiEEG-16 B1 candidate.

  python tools/m11_bench_run.py plan --config 16x2000
      print the test checklist (T1-T14) for one of the four configurations (12/16 ch x 1/2 kHz)
  python tools/m11_bench_run.py import --capture <pieeg-native-capture dir> --out <session dir> [--phantom phantom.json]
  python tools/m11_bench_run.py import-csv --csv <pieeg-server CSV> --rate 2000 --layout pieeg16-phantom-v1 --config-id ID --out DIR
  python tools/m11_bench_run.py analyze --session <session dir> [--f0 7.3] [--ladder] [--amp-in-uv A] [--out results.json]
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


def analyze_session(path: str | Path, f0: float = 7.3, ladder: bool = False, amp_in_uv: float | None = None, tone: bool = True) -> dict:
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
        g.append(gate("BG7-skew", abs(r["interchip"]["offset_us_median"])))
        g.append(gate("BG7b-skew-stability", r["interchip"]["offset_us_span"]))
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
                a = analyze_session(tmp / f"{name}_allow_session", ladder=True)
                case["with_allow_non_rt"] = {"capture_exit": rc2, "failed": a["failed"], "realtime": a["import"]["realtime"]}
                rep["cases"][name] = case
                continue
            PI.capture_to_session(cap, tmp / f"{name}_session")
            a = analyze_session(tmp / f"{name}_session", ladder=bool(scen.get("ladder")), amp_in_uv=injected.get("amp_in_uv"),
                                tone=scen.get("amp_uv", 500.0) > 0)
            case["analysis"] = a
            case["failed"] = a["failed"]
            rep["cases"][name] = case
        # stock CSV path from the clean capture: same samples, minus 100 frames dropped silently by the subscriber queue
        cap = tmp / "clean_16x2000_capture"
        fr = PI.read_capture(cap)["frames"]
        SIM.write_stock_csv((fr["seq"], fr["t_wall"], fr["x"]), tmp / "stock.csv", queue_drops=[(50000, 100)])
        r = PI.stock_csv_to_session(tmp / "stock.csv", tmp / "stock_session", 2000, "pieeg16-phantom-v1", "SIMULATED")
        a = analyze_session(tmp / "stock_session", ladder=True)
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
    else:
        selftest()


if __name__ == "__main__":
    main()
