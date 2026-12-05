"""M12 synchronization prerequisite and eight-step timing sequence (gesture_os/rt/sync.py; synthetic, R0)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python/tools"))
from gesture_os.rt import skew as K  # noqa: E402
from gesture_os.rt import sync as Y  # noqa: E402
import m12_timing_sequence as T  # noqa: E402

LA = 24e6


def drdy(fs, seconds, phase_us=0.0, ppm=0.0, t0=0.0):
    return Y.quantize_to_analyser(Y.sim_drdy_edges(fs, seconds, phase_us, ppm, t0), LA)


def test_spec_orders_the_eight_directive_steps_and_the_fallbacks():
    S = Y.load_sequence_spec()
    assert [s["step"] for s in S["steps"]] == list(range(1, 9))
    assert "clock" in S["steps"][0]["title"].lower() and "START" in S["steps"][1]["title"] and "50" in S["steps"][6]["title"]
    ranks = {f["rank"]: f for f in S["fallback_hierarchy"]}
    assert ranks[1]["status"] == "PREFERRED" and ranks[4]["status"] == "PREFERRED ALTERNATIVE IF B1 FAILS"
    assert "REDUCED-SCOPE" in ranks[3]["status"] and "NOT APPROVED" in ranks[5]["status"]
    assert "No board modification is authorized" in ranks[2]["documented_evidence"]
    assert set(S["verdicts"]) == set(Y.VERDICTS)


@pytest.mark.parametrize("fs", [1000.0, 2000.0])
def test_clock_relation_recovers_relative_frequency_on_long_quantized_records(fs):
    a = drdy(fs, 300)
    for ppm, cls in ((0.0, "COMMON_CLOCK"), (20.0, "SEPARATE_CLOCKS"), (-150.0, "SEPARATE_CLOCKS"), (0.002, "COMMON_CLOCK")):
        c = Y.clock_relation(a, drdy(fs, 300, 37.0, ppm), fs)
        assert c["class"] == cls
        assert c["relative_ppm"] == pytest.approx(ppm, abs=1e-3)    # regression: median-interval indexing slipped on long records


def test_clock_relation_tolerates_missing_edges_and_flags_short_records():
    a = drdy(2000.0, 120)
    b = np.delete(drdy(2000.0, 120, 0.0, 20.0), [100, 5000, 5001])
    c = Y.clock_relation(a, b, 2000.0)
    assert c["chip_b"]["missing_edges"] == 3 and c["relative_ppm"] == pytest.approx(20.0, abs=1e-3)
    assert Y.clock_relation(drdy(2000.0, 10), drdy(2000.0, 10), 2000.0)["class"] == "INDETERMINATE"


def test_relative_frequency_is_independent_of_the_analyser_time_base():
    # an analyser whose crystal runs 80 ppm fast scales both chips' edge times identically
    a, b = Y.sim_drdy_edges(2000.0, 120), Y.sim_drdy_edges(2000.0, 120, 50.0, 5.0)
    s = lambda e: Y.quantize_to_analyser(np.round(e * (1 + 80e-6)).astype(np.int64), LA)  # noqa: E731
    c = Y.clock_relation(s(a), s(b), 2000.0)
    assert c["relative_ppm"] == pytest.approx(5.0, abs=1e-3)
    assert c["absolute_period_error_ppm"][0] == pytest.approx(80.0, abs=0.01)


def test_conversion_phase_is_circular_and_start_relation_classifies_restarts():
    a = drdy(2000.0, 20)
    assert Y.conversion_phase_us(a, drdy(2000.0, 20, 37.0), 2000.0) == pytest.approx(37.0, abs=0.05)
    assert Y.conversion_phase_us(a, drdy(2000.0, 20, 499.0), 2000.0) == pytest.approx(499.0, abs=0.05)
    det = Y.start_relation({"R1": 499.0, "R2": 1.0, "R3": 3.0}, 2000.0)          # across the 0 / T wrap: spread 4 us
    assert det["class"] == "DETERMINISTIC" and det["spread_us"] == pytest.approx(4.0)
    assert Y.start_relation({"R1": 40.0, "R2": 210.0, "R3": 380.0}, 2000.0)["class"] == "VARIES_PER_RESTART"
    assert Y.start_relation({"R1": 0.0, "R2": 0.0}, 2000.0)["class"] == "INSUFFICIENT_RESTARTS"


def test_spi_decode_recovers_start_opcodes_and_reports_coarse_sampling():
    rng = np.random.default_rng(1)
    w = Y.sim_spi_waveform([(10e-6, [0x08]), (40e-6, [0x10]), (70e-6, [0x08, 0x55])], 4e6, jitter_s=2e-9, rng=rng)
    s = Y.sample_waveform(w, 24e6, 120e-6, 7e-9)
    d = Y.decode_spi(s["t_ns"], s["CS"], s["SCLK"], s["MOSI"])
    assert [x["mosi"] for x in d] == [[0x08], [0x10], [0x08, 0x55]] and all(x["incomplete_bits"] == 0 for x in d)
    assert Y.start_opcode_times(d) == [d[0]["t_start_ns"]]                   # single-byte START transfers only
    sweep = {(r["duty"], r["samples_per_sclk"]): r for r in Y.decode_sweep(trials=20)}
    assert sweep[(0.4, 2.0)]["byte_errors"] > 0 and sweep[(0.4, 2.5)]["byte_errors"] > 0
    assert all(sweep[(du, 6.0)]["byte_errors"] == 0 for du in (0.5, 0.4))


def test_start_opcode_gap_predicts_phase_under_a_common_clock():
    fs, t0, gap = 2000.0, 0.02, 0.0112345
    a, b = drdy(fs, 30, 0.0, 0.0, t0 + 5e-4), drdy(fs, 30, 0.0, 0.0, t0 + gap + 5e-4)
    r = Y.start_opcode_analysis(int(t0 * 1e9), int((t0 + gap) * 1e9), a, b, fs)
    assert r["follows_start_gap"] and r["predicted_phase_us"] == pytest.approx((gap * 1e6) % 500.0)
    assert r["settle_us"][0] == pytest.approx(500.0, abs=0.1)


def test_analyser_requirements_and_class_assessment():
    req = Y.analyser_requirements(4e6)
    assert req["spi_decode"]["min_sample_rate_hz"] == 16e6 and req["timing_capture"]["min_sample_rate_hz"] == pytest.approx(1e6)
    assert req["logic_level_v"] == 3.3 and "NOT documented" in req["signals"]["START"]
    fx2 = Y.assess_analyser({"channels": 8, "max_sample_rate_hz": 24e6, "logic_threshold_ok": True}, 4e6)
    assert fx2["timing_capture"]["status"] == "PASS_ON_PAPER" and fx2["spi_decode"]["status"] == "MARGINAL"
    assert Y.assess_analyser({"channels": 8, "max_sample_rate_hz": 12e6, "logic_threshold_ok": True}, 4e6)["spi_decode"]["status"] == "FAIL"
    assert Y.assess_analyser({"channels": 4, "max_sample_rate_hz": 1e9, "logic_threshold_ok": True}, 4e6)["spi_decode"]["status"] == "FAIL"


def test_la0_acceptance_missing_or_incomplete_fails():
    assert not Y.la0_acceptance(None)["pass"] and "not measured" in Y.la0_acceptance(None)["why"]
    ok = dict(T.LA0_PASS)
    assert Y.la0_acceptance(ok, f_sclk_hz=4e6)["pass"]
    for k, v in (("spi_byte_errors", 3), ("dropped_samples", 12), ("channel_skew_samples", 4), ("sample_rate_hz", 12e6), ("spi_bytes", 1000)):
        assert not Y.la0_acceptance({**ok, k: v}, f_sclk_hz=4e6)["pass"]


def test_scope_labels_never_let_eight_channels_count_as_twelve_or_sixteen():
    r = Y.acquisition_scope(8, 1)
    assert r["label"] == "REDUCED_SCOPE_8CH" and r["counts_towards"] == {"12ch": False, "16ch": False}
    assert not r["inter_chip_timing_applicable"]
    assert Y.acquisition_scope(12, 2, 16)["counts_towards"] == {"12ch": True, "16ch": False}
    assert Y.acquisition_scope(16, 2, 16)["counts_towards"] == {"12ch": True, "16ch": True}
    assert Y.acquisition_scope(8, 2, 16)["label"] == "OTHER"
    n = 4000
    run = K.TimingRun("r", "c", 2000.0, "R0", "evaluation", np.zeros((n, 2)), 0, 1, [], None, sample_index=np.delete(np.arange(n), [7]))
    rep = Y.evaluate_sequence([run], None, scope=r)
    assert rep["bench_timing_pass"] is None and rep["multi_chip_timing_demonstrated"] is False
    assert [s["status"] for s in rep["steps"]][:7] == ["NOT_APPLICABLE"] * 7 and rep["steps"][7]["status"] == "FAIL"   # one gap
    assert "never counts" in rep["summary"]


def test_correction_blocked_keeps_m11b_default_and_evaluates_raw():
    from test_m11b_timing import tones, small_gates  # noqa: E402  (same synthetic tones as the M11b tests)
    G = small_gates()
    runs = []
    for i, role in enumerate(["calibration"] * 3 + ["evaluation"] * 2):
        x = tones(seconds=12.0, delays_us=(0.0, 0.0, 180.0), seed=i)
        runs.append(K.TimingRun(f"R{i}", "cfg", 2000.0, f"R{i}", role, x, 1, 2, [2], (0, 1), 7.3, 100.0))
    on = K.evaluate_timing(runs, G, rates=[2000])
    off = K.evaluate_timing(runs, G, rates=[2000], correction_permitted=False, correction_block_reason="blocked for test")
    assert on["calibration"]["2000"]["valid"] and "valid_protocol" not in on["calibration"]["2000"]
    assert off["calibration"]["2000"]["valid_protocol"] and not off["calibration"]["2000"]["valid"]
    assert on["BG7b"]["corrected"] and on["BG7b"]["value_us"] < 5
    assert not off["BG7b"]["corrected"] and off["BG7b"]["value_us"] > 170 and not off["BG7b"]["pass"]
    assert off["runs"]["R3"]["residual"]["why"] == "blocked for test"
    assert on["BG7"] == off["BG7"]                                           # raw timing is never obscured


def test_selftest_scenarios_follow_the_step_order(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "SELFTEST_DURATIONS", {"calibration": 12.0, "evaluation": 12.0, "sustained": 24.0})
    monkeypatch.setattr(T, "SYNC_RECORD_S", 25.0)
    from test_m11b_timing import small_gates  # noqa: E402
    G = small_gates()
    monkeypatch.setattr(T.K, "load_timing_gates", lambda path=None: json.loads(json.dumps(G)))
    S = Y.load_sequence_spec()
    S["tolerances"].update(min_record_s=20, min_edges=500)
    monkeypatch.setattr(T.Y, "load_sequence_spec", lambda path=None: json.loads(json.dumps(S)))
    monkeypatch.setattr(T, "ROOT", tmp_path)
    (tmp_path / "web/samples").mkdir(parents=True); (tmp_path / "docs/reports").mkdir(parents=True)
    o = T.selftest()
    st = {k: [s["status"] for s in c["result"]["steps"]] for k, c in o["cases"].items()}
    assert st["synchronized_shared_clock"] == ["PASS"] * 8
    v = o["cases"]["vendor_16ch_path_common_clock"]["result"]
    assert st["vendor_16ch_path_common_clock"][:2] == ["PASS", "FAIL"] and st["vendor_16ch_path_common_clock"][5] == "BLOCKED"
    assert v["sync"]["verdict"] == "COMMON_CLOCK_PHASE_VARIES" and not v["correction_applied"]
    assert all(pr["start_opcodes_follow_gap"] for pr in v["sync"]["per_rate"].values())
    assert v["steps"][6]["evidence"]["on_raw_offset"] and v["steps"][6]["status"] == "FAIL"
    assert o["cases"]["separate_oscillators_20ppm"]["result"]["sync"]["verdict"] == "SEPARATE_CLOCKS"
    assert st["no_verified_analyser"][0] == "NOT_MEASURED" and st["no_verified_analyser"][5] == "BLOCKED"
    assert o["cases"]["reduced_scope_8ch"]["result"]["scope"]["counts_towards"] == {"12ch": False, "16ch": False}
    assert o["provenance"]["kind"] == "synthetic"


def test_stored_selftest_matches_expectations():
    o = json.loads((ROOT / "web/samples/m12_timing_sequence_selftest.json").read_text())
    assert o["provenance"]["kind"] == "synthetic" and o["provenance"]["evidence_level"] == "R0"
    r = {k: c["result"] for k, c in o["cases"].items()}
    assert r["synchronized_shared_clock"]["bench_timing_pass"]
    assert all(not v["bench_timing_pass"] for k, v in r.items() if k not in ("synchronized_shared_clock", "reduced_scope_8ch"))
    assert r["reduced_scope_8ch"]["bench_timing_pass"] is None
    rel = [c["relative_ppm"] for pr in r["separate_oscillators_20ppm"]["sync"]["per_rate"].values() for c in pr["clock_relation"].values()]
    assert all(abs(x - 20.0) < 0.01 for x in rel)
    rep = (ROOT / "docs/reports/m12-timing-sequence-selftest.md").read_text()
    assert "No hardware has been measured" in rep


def test_stored_requirements_report_is_reproducible(tmp_path, monkeypatch):
    stored = json.loads((ROOT / "web/samples/m12_logic_analyser_requirements.json").read_text())
    monkeypatch.setattr(T, "ROOT", tmp_path)
    (tmp_path / "web/samples").mkdir(parents=True); (tmp_path / "docs/reports").mkdir(parents=True)
    T.requirements()
    assert json.loads((tmp_path / "web/samples/m12_logic_analyser_requirements.json").read_text()) == stored
    assert (tmp_path / "docs/reports/m12-logic-analyser-requirements.md").read_text() == \
        (ROOT / "docs/reports/m12-logic-analyser-requirements.md").read_text()
