#!/usr/bin/env python3
"""M12 inter-chip timing sequence (architect directive M12 §2): synchronization prerequisite, then the M11b gates, in the
directive's eight steps (gesture_os/rt/sync.py, research/m12/timing_sequence.json).

  python tools/m12_timing_sequence.py selftest
      R0: simulated scenarios -> web/samples/m12_timing_sequence_selftest.json, docs/reports/m12-timing-sequence-selftest.md
  python tools/m12_timing_sequence.py requirements
      logic-analyser requirements + idealised SPI-decode sweep -> docs/reports/m12-logic-analyser-requirements.md,
      web/samples/m12_logic_analyser_requirements.json
  python tools/m12_timing_sequence.py run --manifest sequence.json [--out report.json]
      real bench runs (manifest gesture-os/bench-timing-sequence@1, extends gesture-os/bench-timing-runs@1):
      {"config_id", "scope": {"channels_used", "chips", "acquired_channels"}, "runs": [...as M11b...],
       "sync_records": [{"rate": 2000, "restart": "2000-C0", "csv": "la/2000-C0.csv", "mapping": {"DRDY1": "...", "DRDY2": "...",
                         "CS1": "...", "CS2": "...", "SCLK": "...", "MOSI": "...", "START": "..."}, "spi_mode": [0, 1]}],
       "sustained_records": [...same form...], "la0": {...instrument acceptance record...}, "f_sclk_hz": 4000000,
       "loopback_p95_s": null, "drdy": {...as M11b...}}

No hardware has been measured with this tool. A simulated pass says nothing about PiEEG-16.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "python/tools"))
from gesture_os.rt import skew as K  # noqa: E402
from gesture_os.rt import sync as Y  # noqa: E402
import m11_bench_run as R  # noqa: E402

LA_RATE = 24e6                       # simulated analyser: 8 channels, 24 MS/s class (no item selected)
F_SCLK = 4e6                         # pieeg-core native default (C16)
SELFTEST_DURATIONS = {"calibration": 120.0, "evaluation": 60.0, "sustained": 300.0}
SYNC_RECORD_S = 120.0
LA0_PASS = {"spi_bytes": 1_000_000, "spi_byte_errors": 0, "continuous_s": 130.0, "dropped_samples": 0, "channel_skew_samples": 1,
            "sample_rate_hz": LA_RATE, "f_sclk_hz": F_SCLK, "note": "SIMULATED instrument-acceptance record"}

SCENARIOS = {
    "synchronized_shared_clock": {
        "expect": "PASS (all eight steps)",
        "injected": "common clock, START asserted on both chips at the same instant (shared START pin, probed), C5 read order",
        "start": "pin"},
    "vendor_16ch_path_common_clock": {
        "expect": "FAIL at step 2 (COMMON_CLOCK_PHASE_VARIES); step 6 BLOCKED; step 7 on the raw offset",
        "injected": "the documented pieeg-core 16-ch start-up (chip 1 started by opcode, chip 2 reset, configured and started "
                    "10.5-12.5 ms later) with an ASSUMED board-level common clock; START opcodes decoded from simulated SPI",
        "start": "opcodes"},
    "separate_oscillators_20ppm": {
        "expect": "FAIL at step 1 (SEPARATE_CLOCKS)",
        "injected": "each chip on its own oscillator, chip 2 +20 ppm (illustrative; the ADS1299 oscillator tolerance was not "
                    "verified here)",
        "ppm": 20.0, "start": "opcodes"},
    "no_verified_analyser": {
        "expect": "NOT_MEASURED at step 1; no correction",
        "injected": "as synchronized_shared_clock, but no LA0 instrument-acceptance record",
        "start": "pin", "la0": None, "reuse": "synchronized_shared_clock"},
    "reduced_scope_8ch": {
        "expect": "REDUCED_SCOPE_8CH: steps 1-7 NOT_APPLICABLE; never counts towards 12/16 channels",
        "injected": "single chip, 8 channels, no sequence gaps", "scope": (8, 1, 8)},
}


def _start_records(rate: int, restart: str, phase_us: float, ppm: float, start: str, rng, seconds: float) -> dict:
    """Logic-analyser record of one restart: DRDY edges (quantized to the analyser) and, for opcode starts, the START opcode
    instants decoded from a simulated SPI waveform on CS1/CS2 (chip 1 at t0, chip 2 at t0 + gap)."""
    T = 1.0 / rate
    t0 = 0.020
    settle = 0.0005                                                # ASSUMED settle time (identical for both chips)
    if start == "pin":
        gap = 0.0
    else:
        gap = phase_us * 1e-6 + T * int(rng.integers(21, 25))      # whole periods + the sub-period phase of this restart
    a = Y.quantize_to_analyser(Y.sim_drdy_edges(rate, seconds, 0.0, 0.0, t0 + settle), LA_RATE)
    b = Y.quantize_to_analyser(Y.sim_drdy_edges(rate, seconds, 0.0, ppm, t0 + gap + settle), LA_RATE)
    rec = {"rate_hz": rate, "restart": restart, "drdy_a_ns": a, "drdy_b_ns": b, "start_opcodes_ns": None, "start_pin": None}
    if start == "pin":
        rec["start_pin"] = {"transitions": 1, "static": False, "initial_level": 0, "final_level": 1,
                            "rising_ns": [int(t0 * 1e9)], "falling_ns": [], "note": "SIMULATED shared START line"}
    else:
        w1 = Y.sim_spi_waveform([(t0 - 2e-6, [Y.ADS1299_START])], F_SCLK, jitter_s=2e-9, rng=rng)
        w2 = Y.sim_spi_waveform([(t0 + gap - 2e-6, [Y.ADS1299_START])], F_SCLK, jitter_s=2e-9, rng=rng)
        sig = {"CS1": w1["CS"], "CS2": w2["CS"], "SCLK": sorted(w1["SCLK"] + w2["SCLK"][1:]), "MOSI": sorted(w1["MOSI"] + w2["MOSI"][1:])}
        smp = Y.sample_waveform(sig, LA_RATE, t0 + gap + 1e-3, float(rng.uniform(0, 1 / LA_RATE)))
        op1 = Y.start_opcode_times(Y.decode_spi(smp["t_ns"], smp["CS1"], smp["SCLK"], smp["MOSI"]))
        op2 = Y.start_opcode_times(Y.decode_spi(smp["t_ns"], smp["CS2"], smp["SCLK"], smp["MOSI"]))
        rec["start_opcodes_ns"] = (op1[0], op2[0])
    return rec


def _runs_for(sc: dict, rng, G: dict) -> tuple[list, list, dict, list]:
    runs, recs, drdy, sus = [], [], {}, []
    seed = 300
    for rate in G["protocol"]["rates_hz"]:
        plan = [("calibration", f"C{i}") for i in range(3)] + [("evaluation", f"E{i}") for i in range(2)] + [("sustained", "S0")]
        phases = {}
        for role, rs in plan:
            seed += 1
            ph = 0.0 if sc["start"] == "pin" else float(rng.uniform(30, 470) * 1000 / rate) % (1e6 / rate)
            phases[rs] = ph
            x, seq = R._sim_timing_run(rate, SELFTEST_DURATIONS[role], seed, ph, sc.get("ppm", 0.0))
            runs.append(K.TimingRun(f"{rate}-{rs}", "SIMULATED-pieeg16", float(rate), f"{rate}-{rs}", role, x, 1, 2, [2], (0, 1),
                                    7.3, 100.0, seq, note=f"chip2_phase_us={ph:.1f}"))
            if role == "calibration":
                recs.append(_start_records(rate, f"{rate}-{rs}", ph, sc.get("ppm", 0.0), sc["start"], rng, SYNC_RECORD_S))
            if role == "sustained":
                r = _start_records(rate, f"{rate}-{rs}", ph, sc.get("ppm", 0.0), sc["start"], rng, SELFTEST_DURATIONS["sustained"])
                sus.append(r)
        drdy[float(rate)] = R._sim_drdy(rate, phases["C0"], sc.get("ppm", 0.0))
    return runs, recs, drdy, sus


def _slim(rep: dict) -> dict:
    """Stored self-test result: the step table, the sync assessment without per-record fit internals, and BG7/BG7b/BG14
    summaries (the full M11b report is recomputable)."""
    o = {k: v for k, v in rep.items() if k not in ("m11b_report", "raw_offset_BG7", "sync")}
    if "sync" in rep:
        s = json.loads(json.dumps(rep["sync"], default=float))
        for v in s["per_rate"].values():
            for c in (v.get("clock_relation") or {}).values():
                for k in ("chip_a", "chip_b"):
                    c[k] = {kk: c[k][kk] for kk in ("edges", "missing_edges", "duration_s")}
        o["sync"] = s
    if "m11b_report" in rep:
        m = rep["m11b_report"]
        o["m11b_summary"] = {"BG7_median_us": {k: v["median_us"] for k, v in m["BG7"]["per_run"].items()},
                             "BG7b": {k: m["BG7b"][k] for k in ("value_us", "limit_us", "corrected", "pass")},
                             "BG14_failed": m["BG14"]["failed"],
                             "calibration": {k: {kk: c.get(kk) for kk in ("constant_us", "valid", "valid_protocol", "blocked_by")}
                                             for k, c in m["calibration"].items()}}
    for s in o.get("steps", []):
        if s["step"] == 8 and "dropped_samples" in s["evidence"]:
            s["evidence"]["dropped_samples"] = {k: {kk: v[kk] for kk in ("missing", "duplicates", "pass")}
                                                for k, v in s["evidence"]["dropped_samples"].items()}
    return o


def selftest() -> dict:
    """R0. Durations shortened for simulation cost; the sustained minimum is overridden to 300 s for the self-test only."""
    G = K.load_timing_gates()
    G["protocol"]["sustained"]["min_duration_s"] = SELFTEST_DURATIONS["sustained"]
    S = Y.load_sequence_spec()
    rng = np.random.default_rng(12)
    out = {"provenance": {"kind": "synthetic", "evidence_level": "R0",
                          "note": "simulated captures (M11b generator), simulated logic-analyser DRDY records quantized to a 24 MS/s "
                                  "analyser, simulated SPI START opcodes decoded by gesture_os.rt.sync.decode_spi, a SIMULATED LA0 "
                                  "record; loopback p95 0.012 s is an ASSUMED stand-in for T8. No hardware measured."},
           "spec": "research/m12/timing_sequence.json (PROPOSED)", "gates": "research/m11b/bench_timing_gates.json",
           "selftest_overrides": {"sustained.min_duration_s": SELFTEST_DURATIONS["sustained"], "durations_s": SELFTEST_DURATIONS,
                                  "sync_record_s": SYNC_RECORD_S},
           "cases": {}}
    cache = {}
    for name, sc in SCENARIOS.items():
        if "scope" in sc:
            c, ch, acq = sc["scope"]
            n = int(60 * 2000)
            runs = [K.TimingRun("2000-R0", "SIMULATED-pieeg8", 2000.0, "R0", "evaluation", np.zeros((n, 2)), 0, 1, [], None,
                                sample_index=np.arange(n))]
            rep = Y.evaluate_sequence(runs, None, scope=Y.acquisition_scope(c, ch, acq), G=G, spec=S)
        else:
            if sc.get("reuse"):
                runs, recs, drdy, sus = cache[sc["reuse"]]
            else:
                runs, recs, drdy, sus = cache.setdefault(name, _runs_for(sc, rng, G))
            rep = Y.evaluate_sequence(runs, recs, la0=sc.get("la0", LA0_PASS), G=G, spec=S, loopback_p95_s=0.012, drdy=drdy,
                                      f_sclk_hz=F_SCLK, sustained_records=sus)
        out["cases"][name] = {"injected": sc["injected"], "expected": sc["expect"], "result": _slim(rep)}
    (ROOT / "web/samples/m12_timing_sequence_selftest.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    report(out)
    return out


def _f(v, d=1):
    return "–" if v is None else f"{v:,.{d}f}"


def report(o: dict) -> None:
    L = ["# M12 inter-chip timing sequence: self-test on simulated captures (R0)", "",
         "> **Synthetic (R0).** Simulated captures, simulated logic-analyser records (24 MS/s class) and a simulated LA0 record "
         "exercise `gesture_os/rt/sync.py:evaluate_sequence` (spec `research/m12/timing_sequence.json`, PROPOSED). Loopback "
         "p95 0.012 s is an ASSUMED stand-in for T8. **No hardware has been measured; nothing here says which regime PiEEG-16 is "
         "in.** Regenerate: `python tools/m12_timing_sequence.py selftest`.", "",
         "Step statuses: PASS, FAIL, NOT_MEASURED (no verified record), BLOCKED (a prerequisite failed, so the step is not "
         "attempted), NOT_APPLICABLE (single chip).", "",
         "| scenario | injected | sync verdict | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | timing pass | expected |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    ab = {"PASS": "PASS", "FAIL": "FAIL", "NOT_MEASURED": "n/m", "BLOCKED": "BLOCKED", "NOT_APPLICABLE": "n/a"}
    for name, c in o["cases"].items():
        r = c["result"]
        st = {s["step"]: ab.get(s["status"], s["status"]) for s in r["steps"]}
        verdict = r.get("sync", {}).get("verdict", r["scope"]["label"])
        tp = {True: "PASS", False: "FAIL", None: "n/a"}[r["bench_timing_pass"]]
        L.append(f"| `{name}` | {c['injected']} | {verdict} | " + " | ".join(st[i] for i in range(1, 9)) + f" | {tp} | {c['expected']} |")
    v = o["cases"]["vendor_16ch_path_common_clock"]["result"]
    L += ["", "## Vendor start-up path with a common clock (the regime the documented code suggests, if the board shares a clock)", ""]
    L.append("| rate | restart | START gap µs (decoded) | predicted phase µs (gap mod T) | measured DRDY phase µs | difference µs |")
    L.append("|---|---|---:|---:|---:|---:|")
    for rate, pr in v["sync"]["per_rate"].items():
        for rs, a in (pr.get("start_opcodes") or {}).items():
            L.append(f"| {rate} | {rs} | {_f(a['start_gap_us'])} | {_f(a['predicted_phase_us'])} | {_f(a['measured_phase_us'])} | {_f(a['difference_us'], 2)} |")
    L += ["", "- The conversion phase follows the START gap modulo the sample period, so it changes after every restart: the "
          "spread across restarts exceeds 20 µs and no constant per-rate correction is permitted (step 6 BLOCKED).",
          "- Step 7 is then evaluated on the raw offset, which fails the 50 µs gate.",
          "- A per-restart correction measured from DRDY edges would be a new method and is not approved (architect decision).", "",
          "## Separate oscillators", ""]
    s = o["cases"]["separate_oscillators_20ppm"]["result"]["sync"]["per_rate"]
    for rate, pr in s.items():
        rel = [c["relative_ppm"] for c in pr["clock_relation"].values()]
        L.append(f"- {rate} SPS: relative DRDY frequency {min(rel):.2f}–{max(rel):.2f} ppm → {pr['verdict']}.")
    L += ["", "## Reduced scope", "",
          f"- `reduced_scope_8ch`: {o['cases']['reduced_scope_8ch']['result']['summary']}.", ""]
    (ROOT / "docs/reports/m12-timing-sequence-selftest.md").write_text("\n".join(L) + "\n")


def requirements() -> dict:
    req = Y.analyser_requirements(F_SCLK)
    sweep = Y.decode_sweep(F_SCLK)
    classes = {
        "fx2_class_8ch_24MSps": {"channels": 8, "max_sample_rate_hz": 24e6, "logic_threshold_ok": True,
                                 "note": "low-cost USB analysers (listings 10-45 USD, M11b); sustained streaming rate unverified"},
        "mid_range_16ch_100MSps": {"channels": 16, "max_sample_rate_hz": 100e6, "logic_threshold_ok": True,
                                   "note": "class only; not priced; a loan candidate"},
        "lab_mso_4digital_1GSps": {"channels": 4, "max_sample_rate_hz": 1e9, "logic_threshold_ok": True,
                                   "note": "mixed-signal oscilloscope class with 4 digital/analog inputs; timing capture only (4 signals)"},
    }
    asses = {k: {"class": v, "f_sclk_4MHz": Y.assess_analyser(v, 4e6), "f_sclk_2MHz": Y.assess_analyser(v, 2e6)} for k, v in classes.items()}
    out = {"provenance": {"kind": "analysis", "evidence_level": "R0 (paper requirements and idealised simulation)",
                          "note": "no analyser selected, borrowed or purchased; LA0 on the bench decides"},
           "requirements": req, "decode_sweep": sweep, "classes": asses}
    (ROOT / "web/samples/m12_logic_analyser_requirements.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    L = ["# M12 logic-analyser requirements for the B1 timing bench (paper + R0 simulation)", "",
         "> Requirements are PROPOSED engineering rules, not vendor specifications. No analyser has been selected, borrowed or "
         "purchased (the directive approves an analyser for the bench plan, not an item). The decode sweep is an idealised "
         "simulation (R0): it ignores input thresholds, ringing, crosstalk and USB drops, so it is a lower bound. The bench "
         "instrument-acceptance test LA0 decides. Regenerate: `python tools/m12_timing_sequence.py requirements`.", "",
         "## Signals (Raspberry Pi GPIO, 3.3 V CMOS)", "", "| signal | where | needed for |", "|---|---|---|"]
    need = {"DRDY1": "steps 1-4 (conversion instants)", "DRDY2": "steps 1-4", "CS1": "step 3 readout, opcode decode", "CS2": "step 3 readout, opcode decode",
            "SCLK": "SPI decode (START opcodes, readout bytes)", "MOSI": "SPI decode (START opcodes)", "MISO": "SPI decode (status words)",
            "START": "step 2, only at a documented test point", "GND": "common reference"}
    for k, v in req["signals"].items():
        L.append(f"| {k} | {v} | {need[k]} |")
    tc, sd = req["timing_capture"], req["spi_decode"]
    L += ["", "## Capture modes", "", "| mode | channels (min) | minimum sample rate | duration | rule |", "|---|---|---:|---:|---|",
          f"| timing (DRDY1/2, CS1/2, START) | {tc['channels']} ({tc['channels_min']}) | {tc['min_sample_rate_hz'] / 1e6:g} MS/s (recommended {tc['recommended_sample_rate_hz'] / 1e6:g}) | ≥ {tc['min_duration_s']:g} s | edge quantization ≤ {tc['max_quantization_us']:g} µs (5 % of the 20 µs tolerance) |",
          f"| SPI decode (+ SCLK, MOSI, MISO) | {sd['channels']} ({sd['channels_min']}) | {sd['min_sample_rate_hz'] / 1e6:g} MS/s at SCLK {sd['f_sclk_hz'] / 1e6:g} MHz | ≥ {sd['min_duration_s']:g} s | ≥ {sd['samples_per_sclk']:g} samples per SCLK period |",
          "", f"- {tc['note']}.", f"- {req['usb2_note']}.",
          "- SPI clock: the native path uses 4 MHz (C16). If 4 MHz cannot be decoded reliably, a 2 MHz run is a DIFFERENT device "
          "configuration and is labelled as such.", "",
          "## Idealised decode sweep (R0)", "",
          "| samples per SCLK | analyser rate at 4 MHz | SCLK duty | byte errors / bytes | ambiguous bits |", "|---:|---:|---:|---:|---:|"]
    for r in sweep:
        L.append(f"| {r['samples_per_sclk']:g} | {r['la_rate_hz'] / 1e6:g} MS/s | {r['duty']:.1f} | {r['byte_errors']} / {r['bytes']} | {r['ambiguous_bits']} |")
    L += ["", "Even with ideal edges, 2–2.5 samples per SCLK period lose bits once the duty cycle departs from 50 %. The 4× rule "
          "has margin only in this idealised model.", "",
          "## Analyser classes (paper only; no item selected)", "",
          "| class | timing capture | SPI decode, 4 MHz | SPI decode, 2 MHz | note |", "|---|---|---|---|---|"]
    for k, a in asses.items():
        sd4, sd2 = a["f_sclk_4MHz"]["spi_decode"], a["f_sclk_2MHz"]["spi_decode"]
        d4 = "; ".join(sd4["why"]) if sd4["why"] else f"{sd4['samples_per_sclk']:g}× SCLK"
        d2 = "; ".join(sd2["why"]) if sd2["why"] else f"{sd2['samples_per_sclk']:g}× SCLK"
        L.append(f"| {k} | {a['f_sclk_4MHz']['timing_capture']['status']} | {sd4['status']} ({d4}) | {sd2['status']} ({d2}) | {a['class']['note']} |")
    L += ["", "MARGINAL means the class meets the 4× rule with less than 2× margin; on paper a 24 MS/s class decodes 4 MHz SPI at 6× "
          "but whether it streams 8 channels continuously without drops on the host is unknown. LA0 checks exactly that.", "",
          "## LA0 instrument acceptance (before any timing record counts)", "",
          "1. A known SPI byte pattern at the configuration's SCLK (for example from the Pi's own SPI with MOSI looped to an "
          "analyser input, no PiEEG attached) decodes with zero byte errors over ≥ 1,000,000 bytes.",
          "2. A continuous capture of ≥ 120 s at the chosen rate with the analyser software reporting no dropped samples.",
          "3. One GPIO edge fanned to two inputs shows ≤ 1 sample channel-to-channel skew.",
          "4. The sample rate meets the table above.", "",
          "## Bench conditions", "",
          "- Phantom bench only; no person connected. The analyser is never connected during body contact.",
          "- The analyser's USB ground joins the Pi ground. Use a laptop on battery and disconnect the analyser for the noise "
          "and CMRR tests (T1, T6) so it cannot change those results.",
          "- Do not probe ADS1299 pins directly (fine-pitch, undocumented test points); probe only the Pi header signals above.", ""]
    (ROOT / "docs/reports/m12-logic-analyser-requirements.md").write_text("\n".join(L) + "\n")
    return out


def run_manifest(manifest: str | Path) -> dict:
    mp = Path(manifest)
    M = json.loads(mp.read_text())
    if M.get("schema") not in (None, "gesture-os/bench-timing-sequence@1"):
        raise SystemExit(f"unexpected manifest schema {M.get('schema')!r}")
    runs = R.timing_runs_from_manifest(mp, M) if M.get("runs") else []   # same loader and checks as M11b
    recs, sus = [], []
    for key, dest in (("sync_records", recs), ("sustained_records", sus)):
        for r in M.get(key) or []:
            tr = Y.transitions_from_csv(mp.parent / r["csv"], r["mapping"])
            rec = {"rate_hz": float(r["rate"]), "restart": r["restart"], "drdy_a_ns": Y.edges(tr["t_ns"], tr["DRDY1"], True),
                   "drdy_b_ns": Y.edges(tr["t_ns"], tr["DRDY2"], True), "start_opcodes_ns": None, "start_pin": None}
            if "START" in tr:
                rec["start_pin"] = Y.pin_summary(tr["t_ns"], tr["START"])
            if all(k in tr for k in ("SCLK", "MOSI", "CS1", "CS2")):
                cpol, cpha = r.get("spi_mode", [0, 1])
                o1 = Y.start_opcode_times(Y.decode_spi(tr["t_ns"], tr["CS1"], tr["SCLK"], tr["MOSI"], cpol=cpol, cpha=cpha))
                o2 = Y.start_opcode_times(Y.decode_spi(tr["t_ns"], tr["CS2"], tr["SCLK"], tr["MOSI"], cpol=cpol, cpha=cpha))
                if o1 and o2:
                    rec["start_opcodes_ns"] = (o1[-1], o2[-1])
            dest.append(rec)
    drdy = {}
    for rate, d in (M.get("drdy") or {}).items():
        tr = K.parse_transitions_csv(mp.parent / d["csv"], d["mapping"])
        drdy[float(rate)] = K.drdy_analysis(tr["drdy_a_ns"], tr["drdy_b_ns"], float(rate), tr["cs_a_ns"], tr["cs_b_ns"])
    sc = M.get("scope") or {}
    scope = Y.acquisition_scope(sc.get("channels_used", 16), sc.get("chips", 2), sc.get("acquired_channels"))
    rep = Y.evaluate_sequence(runs, recs, la0=M.get("la0"), scope=scope, loopback_p95_s=M.get("loopback_p95_s"), drdy=drdy,
                              f_sclk_hz=M.get("f_sclk_hz", F_SCLK), sustained_records=sus)
    rep["manifest"] = str(mp)
    rep["loopback_source"] = M.get("loopback_source")
    return rep


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    sub.add_parser("requirements")
    p = sub.add_parser("run"); p.add_argument("--manifest", required=True); p.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "selftest":
        o = selftest()
        for k, c in o["cases"].items():
            print(f"{k:34s} {c['result']['summary']}")
    elif a.cmd == "requirements":
        requirements()
        print("wrote docs/reports/m12-logic-analyser-requirements.md")
    else:
        r = run_manifest(a.manifest)
        js = json.dumps(r, indent=1, default=float)
        if a.out:
            Path(a.out).write_text(js + "\n")
        print(r["summary"])


if __name__ == "__main__":
    main()
