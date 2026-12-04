"""E1a bench analysis (M10).

  python tools/m10_bench_analysis.py --synthetic
      R0 self-test: analyses a clean and an impaired SYNTHETIC test-signal session and shows that every injected impairment is
      detected (writes web/samples/m10_bench_synthetic.json, docs/reports/m10-bench-synthetic.md). Says nothing about hardware.
  python tools/m10_bench_analysis.py --session <emg-session@2 dir> --test T3 [--f0 7.3] [--channel 0]
      continuity/rate/clock audit of a real bench recording (contact must be 'none' or 'phantom').
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.rt import bench as B  # noqa: E402

GATES = json.loads((ROOT / "research/m10/bench_gates.json").read_text())


def continuity_report(x, seq, t_dev, first_dev, host_rx, fs, f0=None, ch=0) -> dict:
    r = {"sequence": B.sequence_audit(seq), "rate": B.effective_rate(t_dev, fs, seq)}
    if f0:
        r["phase"] = B.phase_continuity(x[:, ch], fs, f0, seq)
    if host_rx is not None and len(host_rx) > 10:
        r["clock"] = B.clock_audit(first_dev, host_rx)
    return r


def check(gid: str, value) -> dict:
    g = next(x for x in GATES["gates"] if x["id"] == gid)
    ok = {"<=": value <= g["limit"], ">=": value >= g["limit"]}.get(g["op"]) if isinstance(g["limit"], (int, float)) else None
    return {"gate": gid, "value": value, "limit": g["limit"], "op": g["op"], "pass": bool(ok) if ok is not None else None}


def gate_continuity(r: dict) -> list[dict]:
    out = [check("BG1a-visible-loss", r["sequence"]["loss_fraction"]), check("BG2-rate", abs(r["rate"]["rate_error_ppm"]))]
    if "phase" in r:
        out.append(check("BG1b-silent-loss", r["phase"]["missing_samples_est"]))
    if "clock" in r:
        out.append(check("BG3-transport", r["clock"]["transport_delay_ns_p95"]))
    return out


def synthetic():
    fs, f0, amp = 2000.0, 7.3, 500.0
    cases = {
        "clean": B.synthetic_bench(fs, 16, 120.0, f0, amp, seed=1),
        "impaired": B.synthetic_bench(fs, 16, 120.0, f0, amp, noise_uv=8.0, seq_drops=((40000, 25),), silent_drops=((150000, 9),),
                                      skew_us=(0,) * 8 + (180,) * 8, clock_ppm=60.0, delay_ms=(20, 90), seed=2),
    }
    injected = {"clean": {}, "impaired": {"visible_lost": 25, "silent_missing": 9, "skew_us_chip2": 180, "noise_uv": 8.0,
                                         "clock_ppm": 60.0, "transport_delay_ms": [20, 90]}}
    rep = {"provenance": {"kind": "synthetic", "evidence_level": "R0", "note": "tests the analysis software only; no hardware measured"},
           "gates_status": GATES["status"], "cases": {}}
    for name, s in cases.items():
        r = continuity_report(s["x"], s["seq"], s["t_device_ns"], s["block_first_device_ns"], s["block_host_rx_ns"], fs, f0)
        n_clean = int(30 * fs)                                     # first 30 s: no drops in either case
        sr = B.sine_response(s["x"][:n_clean], fs, f0, amp)
        noise = B.synthetic_bench(fs, 16, 10.0, f0, 0.0, noise_uv=8.0 if name == "impaired" else 1.0, seed=3)
        nr = float(B.band_rms(noise["x"], fs).max())
        g = gate_continuity(r) + [check("BG5-gain", float(np.abs(sr["gain_error_pct"]).max())), check("BG7-skew", sr["max_abs_skew_us"]),
                                  check("BG4-noise", nr)]
        rep["cases"][name] = {"injected": injected[name], "continuity": r, "sine": {"max_abs_skew_us": sr["max_abs_skew_us"],
                              "max_abs_gain_error_pct": float(np.abs(sr["gain_error_pct"]).max())}, "noise_uv_rms_max": nr, "gates": g}
    (ROOT / "web/samples/m10_bench_synthetic.json").write_text(json.dumps(rep, indent=1, default=float))
    L = ["# M10 E1a bench-analysis self-test on synthetic sessions (R0)", "",
         "> **Synthetic (R0).** Verifies that the bench analysis detects injected impairments. No hardware has been measured; these "
         "numbers are not acquisition performance.", "", f"Gates: {GATES['status']}", "",
         "| case | injected | visible lost (seq) | silent missing (phase) | rate error ppm | drift ppm | transport p95 ms | max skew µs | noise µV rms | gates failed |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for name, c in rep["cases"].items():
        r = c["continuity"]
        failed = ", ".join(x["gate"] for x in c["gates"] if x["pass"] is False) or "none"
        L.append(f"| {name} | {json.dumps(c['injected'])} | {r['sequence']['lost']} | {int(round(r['phase']['missing_samples_est']))} | "
                 f"{r['rate']['rate_error_ppm']:.1f} | {r['clock']['drift_ppm']:.1f} | {r['clock']['transport_delay_ns_p95'] / 1e6:.1f} | "
                 f"{c['sine']['max_abs_skew_us']:.1f} | {c['noise_uv_rms_max']:.2f} | {failed} |")
    L += ["", "Note: the drift estimate of the impaired case also absorbs the silent drop (a 9-sample step on the device time axis). "
          "Silent drops are therefore checked first (BG1b); drift is only interpreted on drop-free runs.", ""]
    (ROOT / "docs/reports/m10-bench-synthetic.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return rep


def session(path: str, test: str, f0: float | None, ch: int):
    from gesture_os.rt.recorder import read_session
    s = read_session(path)
    if s["meta"].get("contact") == "body":
        raise SystemExit("bench analysis is for contact='none'/'phantom' sessions")
    e = s["streams"]["emg"]
    fs = s["meta"]["streams"]["emg"]["rate_hz"]
    x = e.get("x_units", e["x"]).astype(float)
    seq = e.get("sample_seq", np.arange(len(x)))
    rx = e["rx"]
    first_dev = e["t_device_ns"][rx[:, 0]]
    r = continuity_report(x, seq, e["t_device_ns"], first_dev, rx[:, -1], fs, f0, ch)
    print(json.dumps({"test": test, "report": r, "gates": gate_continuity(r)}, indent=1, default=float))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--session")
    ap.add_argument("--test", default="T3")
    ap.add_argument("--f0", type=float)
    ap.add_argument("--channel", type=int, default=0)
    a = ap.parse_args()
    if a.synthetic:
        synthetic()
    elif a.session:
        session(a.session, a.test, a.f0, a.channel)
    else:
        ap.error("--synthetic or --session")


if __name__ == "__main__":
    main()
