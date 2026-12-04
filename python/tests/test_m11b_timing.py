"""M11b two-level inter-chip timing protocol (gesture_os/rt/skew.py): raw offset, independent calibration, corrected residual,
BG7/BG7b/BG14 and the timing layers (synthetic, R0)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python/tools"))
from gesture_os.rt import bench as B  # noqa: E402
from gesture_os.rt import skew as K  # noqa: E402
import m11_bench_run as R  # noqa: E402


def tones(fs=2000.0, seconds=20.0, delays_us=(0.0, 0.0, 0.0), freqs=(7.3, 100.0), amps=(500.0, 200.0), noise=1.0, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * fs)) / fs
    x = np.zeros((len(t), len(delays_us)))
    for c, d in enumerate(delays_us):
        for f, a in zip(freqs, amps):
            x[:, c] += a * np.sin(2 * np.pi * f * (t + d * 1e-6))         # channel c samples d us LATER than nominal
    return x + rng.normal(0, noise, x.shape)


def small_gates():
    G = K.load_timing_gates()
    G["protocol"]["calibration"]["min_duration_s"] = 10
    G["protocol"]["sustained"]["min_duration_s"] = 20
    G["protocol"]["sustained"]["max_session_s"] = 60        # short test runs cannot bound drift over an hour (by design)
    return G


def test_gates_file_encodes_the_two_level_protocol():
    G = K.load_timing_gates()
    assert G["gates"]["BG7"]["kind"] == "report" and G["gates"]["BG7b"]["limit_us"] == 50.0
    assert set(G["gates"]["BG14"]["subchecks"]) == {"a_raw_offset_determined", "b_correction_validity", "c_stability_restarts_rates",
                                                    "d_sustained", "e_timing_budget", "f_adc_conversion_timing"}
    assert G["protocol"]["rates_hz"] == [1000, 2000] and G["protocol"]["calibration"]["min_restarts_per_rate"] >= 3
    assert "PROPOSED" in G["status"] and set(G["timing_layers"]) == {"adc_conversion", "spi_readout", "host_receive", "timestamp_reconstruction"}


def test_offset_recovered_and_fine_tone_improves_resolution():
    x = tones(delays_us=(0.0, 0.0, 180.0))
    fine = K.measure_run(x, 2000.0, 0, 2, 7.3, 100.0, control=(0, 1))
    coarse = K.measure_run(x, 2000.0, 0, 2, 7.3, None)
    assert abs(fine["offset_us_median"] - 180.0) < 0.5 and fine["whole_samples"] == 0
    assert abs(fine["control"]["offset_us_median"]) < 0.5
    assert coarse["resolution_us"] > 5 * fine["resolution_us"]


def test_fine_tone_is_unwrapped_on_the_coarse_estimate():
    x = tones(delays_us=(0.0, 7500.0))                   # beyond +-5 ms: the 100 Hz phase alone wraps to -2.5 ms
    m = K.measure_run(x, 2000.0, 0, 1, 7.3, 100.0)
    assert abs(m["offset_us_median"] - 7500.0) < 1.0 and m["whole_samples"] == 15


def test_correction_whole_and_fractional_with_gaps_and_causality():
    fs = 2000.0
    x = tones(delays_us=(0.0, 0.0, 680.0), seed=1)       # 1 sample + 180 us
    c = K.correction_from_constant(680e-6, fs, 10.0)
    assert c["mode"] == "whole_plus_linear_fraction" and c["shift_samples"] == 1 and abs(c["fraction"] - 0.36) < 1e-9
    assert c["added_latency_s"] == 0.0
    idx = np.arange(len(x)); keep = np.ones(len(x), bool); keep[5000:5003] = False   # a visible sequence gap
    xc, ok = K.apply_correction(x[keep], [2], c, idx[keep])
    assert (~ok).sum() == 4                                # 2 at the start + 2 after the gap: missing sources -> NaN, never mis-paired
    assert not ok[:2].any() and not ok[5000:5002].any()
    m = K.measure_run(xc[ok], fs, 0, 2, 7.3, 100.0, idx[keep][ok])
    assert abs(m["offset_us_median"]) < 2.0
    x2 = x.copy(); x2[3000:, 2] += 1000.0                  # a later chip-B sample must not change earlier corrected rows
    a, _ = K.apply_correction(x, [2], c); b, _ = K.apply_correction(x2, [2], c)
    assert np.allclose(a[:3000], b[:3000], equal_nan=True)
    w = K.correction_from_constant(503e-6, fs, 10.0)
    assert w["mode"] == "whole_samples" and w["shift_samples"] == 1 and w["fraction"] == 0.0
    assert K.correction_from_constant(-1500e-6, fs, 10.0)["added_latency_s"] == pytest.approx(3 / fs)


def test_interpolation_gain_and_common_mode_residual():
    assert K.interpolation_gain(0.0, 450, 2000) == pytest.approx(1.0)
    assert K.interpolation_gain(0.5, 450, 2000) == pytest.approx(np.cos(np.pi * 450 / 2000))
    assert K.common_mode_residual(50e-6, 150) == pytest.approx(0.0471, abs=1e-3)
    assert K.common_mode_residual(500e-6, 150) == pytest.approx(0.459, abs=1e-2)


def test_short_sustained_run_cannot_bound_drift_over_a_long_session():
    G = small_gates(); G["protocol"]["sustained"]["max_session_s"] = 3600
    rep = K.evaluate_timing(_runs(C5), G, 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert rep["BG14"]["failed"] == ["d_sustained"]                                # 24 s of data: drift upper bound too loose


def test_summary_flags_slips_and_drift():
    t = np.arange(200) * 0.5
    off = np.full(200, 500e-6); off[120:] += 500e-6         # one chip-B conversion lost at window 120
    s = K.summarize_offsets(off + np.random.default_rng(0).normal(0, 1e-7, 200), t, 2000.0)
    assert s["slips"] == 1 and s["first_last_change_us"] == pytest.approx(500, abs=2)
    d = K.summarize_offsets(500e-6 + 2e-6 * t, t, 2000.0)  # 2 ppm drift
    assert d["drift_ppm"] == pytest.approx(2.0, rel=1e-3) and d["slips"] == 0


def test_interchip_slip_keeps_trace_on_request():
    sb = B.synthetic_bench(seconds=10, skew_us=(0.0, 120.0))
    r = B.interchip_slip(sb["x"], sb["fs"], sb["f0"], 0, 1, keep_offsets=True)
    assert len(r["offsets_s"]) == r["windows"] == len(r["tmid_s"])
    assert "offsets_s" not in B.interchip_slip(sb["x"], sb["fs"], sb["f0"], 0, 1)


def _runs(rate_offsets, seconds=12.0, sustained=24.0, reuse=False, control_mismatch_us=0.0, seed=0):
    """rate_offsets: {rate: [offset_us per restart]} for 3 calibration + 2 evaluation restarts; + one sustained run (offset of C0)."""
    runs, k = [], seed
    for rate, offs in rate_offsets.items():
        plan = [("calibration", f"C{i}") for i in range(3)] + [("evaluation", f"E{i}") for i in range(2)] + [("sustained", "S0")]
        for (role, rs), off in zip(plan, list(offs) + [offs[0]]):
            k += 1
            x = tones(fs=rate, seconds=sustained if role == "sustained" else seconds, delays_us=(control_mismatch_us, 0.0, off), seed=k)
            rid = rst = f"{rate}-{rs}"
            if reuse and role == "evaluation":
                rid = rst = f"{rate}-C{rs[1:]}"
            runs.append(K.TimingRun(rid, "SIM", float(rate), rst, role, x, 1, 2, [2], (0, 1), 7.3, 100.0))
    return runs


def _drdy(rate, off_us=0.0, overrun=False, skip_every=0):
    n = int(5 * rate); a = np.arange(n) / rate
    b = a + off_us * 1e-6
    ns = lambda v: np.round(v * 1e9).astype(np.int64)  # noqa: E731
    nb = b[np.clip(np.searchsorted(b, a + 60e-6), 0, n - 1)]          # chip 2 serviced after its next DRDY (C5)
    if skip_every:
        nb = nb[np.arange(len(nb)) % skip_every != 0]
    end_b = nb + (1.0 / rate + 50e-6 if overrun else 40e-6)           # overrun: transfer outlasts the next conversion
    return K.drdy_analysis(ns(a), ns(b), rate, (ns(a + 5e-6), ns(a + 40e-6)), (ns(nb + 5e-6), ns(end_b)))


C5 = {1000: [1000.0] * 5, 2000: [500.0] * 5}               # shared clock, chip 2 read after its next DRDY (C5)


def test_shared_clock_one_sample_skew_passes_after_independent_calibration():
    G = small_gates()
    rep = K.evaluate_timing(_runs(C5), G, loopback_p95_s=0.012, drdy={1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert rep["BG7"]["pass"] is None                                              # raw offset reported, not gated
    assert all(abs(v["median_us"] - 1e6 / R_) < 2 for v, R_ in ((rep["BG7"]["per_run"]["1000-C0"], 1000), (rep["BG7"]["per_run"]["2000-C0"], 2000)))
    assert rep["calibration"]["2000"]["correction"]["mode"] == "whole_samples"
    assert rep["BG7b"]["pass"] and rep["BG7b"]["corrected"] and rep["BG7b"]["value_us"] < 10
    assert rep["BG14"]["pass"], rep["BG14"]["failed"]
    assert rep["BG14"]["subchecks"]["f_adc_conversion_timing"]["per_rate"]["2000"]["paired_whole_samples"] == 1
    assert rep["bench_timing_pass"]


def test_missing_measurements_fail_never_pass():
    rep = K.evaluate_timing(_runs(C5), small_gates(), loopback_p95_s=None, drdy=None)
    assert set(rep["BG14"]["failed"]) == {"e_timing_budget", "f_adc_conversion_timing"}
    assert "not measured" in rep["BG14"]["subchecks"]["e_timing_budget"]["why"]
    assert not rep["bench_timing_pass"]


def test_unstable_restart_offsets_forbid_correction_and_bg7b_uses_raw():
    rng = np.random.default_rng(3)
    offs = {1000: list(rng.uniform(30, 470, 5)), 2000: list(rng.uniform(30, 470, 5))}
    rep = K.evaluate_timing(_runs(offs), small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert not rep["calibration"]["2000"]["valid"] and rep["calibration"]["2000"]["correction"] is None
    assert not rep["BG7b"]["corrected"] and not rep["BG7b"]["pass"]
    assert "b_correction_validity" in rep["BG14"]["failed"]


def test_calibration_must_be_independent_of_evaluation():
    rep = K.evaluate_timing(_runs(C5, reuse=True), small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert rep["BG14"]["failed"] == ["b_correction_validity"]
    assert rep["BG14"]["subchecks"]["b_correction_validity"]["calibration_disjoint_from_evaluation"] == {"run_ids": False, "restarts": False}


def test_too_few_restarts_invalidate_calibration():
    runs = [r for r in _runs(C5) if r.run_id not in ("2000-C2",)]
    rep = K.evaluate_timing(runs, small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert not rep["calibration"]["2000"]["checks"]["restarts"]["pass"] and not rep["BG14"]["pass"]


def test_excessive_raw_offset_fails_budget_even_if_stable():
    offs = {1000: [-3000.0] * 5, 2000: [-1500.0] * 5}
    rep = K.evaluate_timing(_runs(offs), small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert rep["BG7b"]["pass"]                                                     # stable, so correctable ...
    assert rep["BG14"]["failed"] == ["e_timing_budget"]                            # ... but excessive delay fails the gate


def test_large_fractional_correction_is_not_accepted_silently():
    offs = {1000: [1040.0] * 5, 2000: [700.0] * 5}            # stable, but 1 sample + 40 us (1 kHz) / 1 sample + 200 us (2 kHz)
    rep = K.evaluate_timing(_runs(offs), small_gates(), 0.012, {1000.0: _drdy(1000, 40.0), 2000.0: _drdy(2000, 200.0)})
    assert rep["calibration"]["2000"]["correction"]["mode"] == "whole_plus_linear_fraction"
    assert rep["BG7b"]["pass"]                                                     # the residual is corrected ...
    e = rep["BG14"]["subchecks"]["e_timing_budget"]
    assert not e["fractional_correction_gain_ok"] and rep["BG14"]["failed"] == ["e_timing_budget"]   # ... at a cost in the band
    assert e["fractional_interpolation_gain"]["2000"]["450_hz"] < 0.9


def test_control_pair_mismatch_means_offset_not_attributable_to_sampling():
    rep = K.evaluate_timing(_runs(C5, control_mismatch_us=30.0), small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000)})
    assert "a_raw_offset_determined" in rep["BG14"]["failed"]


def test_drdy_analysis_detects_overrun_and_inconsistency():
    d = _drdy(2000, overrun=True)
    assert d["readout"]["b"]["overruns"] > 0 and d["readout"]["a"]["overruns"] == 0
    assert _drdy(2000, skip_every=500)["readout"]["b"]["missed_conversions"] > 0
    assert _drdy(2000)["readout"]["b"] == {**_drdy(2000)["readout"]["b"], "overruns": 0, "missed_conversions": 0, "repeated_reads": 0}
    rep = K.evaluate_timing(_runs(C5), small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: d})
    assert rep["BG14"]["failed"] == ["f_adc_conversion_timing"]
    # phase says 500 us, logic analyser says the conversions are 180 us apart: analog mismatch / misattribution -> fail
    rep = K.evaluate_timing(_runs(C5), small_gates(), 0.012, {1000.0: _drdy(1000), 2000.0: _drdy(2000, off_us=180.0)})
    assert rep["BG14"]["subchecks"]["f_adc_conversion_timing"]["per_rate"]["2000"]["pass"] is False
    assert abs(_drdy(2000, off_us=-180.0)["conversion_offset_us_median"] + 180.0) < 0.01


def test_transitions_csv_roundtrip(tmp_path):
    fs, n = 2000.0, 400
    a = np.arange(n) / fs                                  # DRDY falling at each conversion; CS low 5-40 us after it
    rows = []
    for ta in a:
        rows += [(ta - 10e-6, 1, 1, 1), (ta, 0, 0, 1), (ta + 5e-6, 0, 0, 0), (ta + 40e-6, 0, 0, 1), (ta + 45e-6, 1, 1, 1)]   # CS idle high
    rows.sort()
    p = tmp_path / "la.csv"
    p.write_text("Time [s],Channel 0,Channel 1,Channel 2\n" + "\n".join(f"{t:.9f},{x},{y},{z}" for t, x, y, z in rows))
    tr = K.parse_transitions_csv(p, {"DRDY1": "Channel 0", "DRDY2": "Channel 1", "CS1": "Channel 2"})
    assert len(tr["drdy_a_ns"]) == n and tr["cs_b_ns"] is None
    d = K.drdy_analysis(tr["drdy_a_ns"], tr["drdy_b_ns"], fs, tr["cs_a_ns"])
    assert abs(d["conversion_offset_us_median"]) < 0.01 and d["readout"]["a"]["overruns"] == 0
    assert d["readout"]["a"]["transfers"] >= n - 2 and abs(d["readout"]["a"]["latency_us_p50"] - 40.0) < 0.01


def test_host_receive_and_timestamp_layers():
    sb = B.synthetic_bench(seconds=60, clock_ppm=30.0, delay_ms=(2.0, 6.0))
    first = sb["block_first_device_ns"] * 0 + np.arange(0, len(sb["x"]), 20)[:len(sb["block_first_device_ns"])]
    h = K.host_receive_audit(first, np.full(len(first), 20), sb["block_host_rx_ns"] - int(20 / sb["fs"] * 1e9), sb["fs"])
    assert 1.0 < h["excess_ms_p99"] < 4.5 and h["host_vs_device_rate_ppm"] == pytest.approx(30.0, abs=5)
    ok = K.timestamp_reconstruction_check(sb["t_device_ns"], sb["seq"], sb["fs"])
    assert ok["sequence_reconstructed"] and ok["monotonic"]
    wall = sb["t_device_ns"] + np.random.default_rng(0).integers(0, 200_000, len(sb["t_device_ns"]))   # per-frame wall clock (C8)
    assert not K.timestamp_reconstruction_check(wall, sb["seq"], sb["fs"])["sequence_reconstructed"]


def test_timing_selftest_scenarios_match_expectations(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "SELFTEST_DURATIONS", {"calibration": 12.0, "evaluation": 12.0, "sustained": 24.0})
    G = small_gates()
    monkeypatch.setattr(R.K, "load_timing_gates", lambda path=None: json.loads(json.dumps(G)))
    monkeypatch.setattr(R, "ROOT", tmp_path)
    (tmp_path / "web/samples").mkdir(parents=True); (tmp_path / "docs/reports").mkdir(parents=True)
    o = R.timing_selftest()
    res = {k: v["result"] for k, v in o["cases"].items()}
    assert res["shared_clock_c5"]["bench_timing_pass"]
    assert all(not r["bench_timing_pass"] for k, r in res.items() if k != "shared_clock_c5")
    assert set(res["shared_clock_c5_phase_only"]["BG14"]["failed"]) == {"e_timing_budget", "f_adc_conversion_timing"}
    assert res["excessive_buffering"]["BG14"]["failed"] == ["e_timing_budget"]
    assert res["calibration_reused"]["BG14"]["failed"] == ["b_correction_validity"]
    assert {"c_stability_restarts_rates", "d_sustained"} <= set(res["missed_conversion_sustained"]["BG14"]["failed"])
    assert o["provenance"]["kind"] == "synthetic"
