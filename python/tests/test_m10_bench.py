"""M10 E1a bench analysis: every injected impairment in a synthetic test-signal session is detected; clean sessions pass."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.rt import bench as B  # noqa: E402
from gesture_os.rt.recorder import SessionRecorder  # noqa: E402
from gesture_os.rt.streams import Block, StreamInfo  # noqa: E402
import m10_bench_analysis as T  # noqa: E402


def test_sequence_and_silent_drop_detection():
    s = B.synthetic_bench(seconds=60, seq_drops=((10000, 37),), silent_drops=((50000, 12), (80000, 3)))
    a = B.sequence_audit(s["seq"])
    assert a["lost"] == 37 and a["gaps"] == 1 and a["longest_gap"] == 37        # counter sees only the visible drop
    p = B.phase_continuity(s["x"][:, 0], s["fs"], s["f0"], s["seq"])
    assert p["missing_samples_est"] == 15 and p["discontinuities"] >= 2          # phase reveals the 12 + 3 silent ones
    c = B.synthetic_bench(seconds=60)
    assert B.phase_continuity(c["x"][:, 0], c["fs"], c["f0"], c["seq"])["discontinuities"] == 0
    assert B.sequence_audit(np.array([0, 1, 1, 3, 2]))["duplicates"] == 1 and B.sequence_audit(np.array([0, 1, 1, 3, 2]))["out_of_order"] == 1


def test_rate_clock_and_latency():
    s = B.synthetic_bench(seconds=600, n_ch=2, clock_ppm=40.0, block=40)
    assert abs(B.clock_audit(s["block_first_device_ns"], s["block_host_rx_ns"])["drift_ppm"] - 40) < 1
    r = B.effective_rate(s["t_device_ns"], 2000.0, s["seq"])
    assert abs(r["rate_error_ppm"]) < 1e-6
    t = np.arange(0, 10 * 2000) * 500_000                                        # device ns at 2 kHz
    x = np.zeros(len(t)); x[[4000, 9000, 15000]] = 100.0
    e = B.edge_times(x, t, 50.0)
    lat = B.loopback_latency(e - 30_000_000, e)
    assert len(e) == 3 and abs(lat["p95_s"] - 0.03) < 1e-9


def test_analogue_measurements():
    s = B.synthetic_bench(seconds=10, skew_us=(0,) * 8 + (120,) * 8)
    r = B.sine_response(s["x"], 2000.0, 7.3, 500.0)
    assert abs(r["max_abs_skew_us"] - 120) < 3 and max(abs(g) for g in r["gain_error_pct"]) < 0.1
    n = B.synthetic_bench(seconds=10, amp_uv=0.0, noise_uv=2.0)
    assert np.allclose(B.band_rms(n["x"], 2000.0), 2.0 * np.sqrt(430 / 1000), rtol=0.05)   # white noise in 20-450 Hz
    fs, t = 2000.0, np.arange(4000) / 2000.0
    segs = [(f, np.column_stack([500 * g * np.sin(2 * np.pi * f * t) for g in (1.0, 0.5)])) for f in (20, 100, 450)]
    m = B.stepped_sine(segs, fs, 500.0)
    assert abs(m[100.0][1] - 20 * np.log10(0.5)) < 1e-6
    x = np.column_stack([500 * np.sin(2 * np.pi * 50 * t), 0.4 * np.sin(2 * np.pi * 50 * t)])
    assert abs(B.crosstalk_db(x, fs, 50.0, 0)["worst_db"] - 20 * np.log10(0.4 / 500)) < 1e-6
    assert abs(B.cmrr_db(x[:, 1:], fs, 50.0, 1e5)[0] - 20 * np.log10(1e5 / 0.4)) < 1e-6
    lo = B.lead_off_detection(np.array([1e9, 5e9], np.int64), np.array([1.2e9], np.int64))
    assert lo["detected"] == 1 and lo["events"] == 2


def test_synthetic_report_flags_exactly_the_injected_failures():
    rep = T.synthetic()
    clean, bad = rep["cases"]["clean"], rep["cases"]["impaired"]
    assert all(g["pass"] for g in clean["gates"])
    failed = {g["gate"] for g in bad["gates"] if g["pass"] is False}
    assert failed == {"BG1a-visible-loss", "BG1b-silent-loss", "BG3-transport", "BG7-skew", "BG4-noise"}
    assert rep["provenance"]["kind"] == "synthetic"
    saved = json.loads((ROOT / "web/samples/m10_bench_synthetic.json").read_text())
    assert saved["cases"]["impaired"]["continuity"]["sequence"]["lost"] == 25


def test_session_mode_reads_emg_session_v2(tmp_path, capsys):
    from test_m10_layout_safety import PLACEMENT, meta
    s = B.synthetic_bench(seconds=8, n_ch=12, seq_drops=((3000, 5),))
    info = [StreamInfo("emg", "emg", 12, 2000.0, "uV")]
    rec = SessionRecorder(tmp_path / "b", meta(montage=PLACEMENT), info)
    for i in range(0, len(s["x"]), 20):
        rec.write(Block("emg", s["x"][i:i + 20], 0, 2000.0, int(s["block_host_rx_ns"][i // 20]), seq=i // 20,
                        t_device_ns=s["t_device_ns"][i:i + 20], sample_seq=s["seq"][i:i + 20]))
    rec.close()
    T.session(str(tmp_path / "b"), "T3", 7.3, 0)
    out = json.loads(capsys.readouterr().out)
    assert out["report"]["sequence"]["lost"] == 5 and out["report"]["phase"]["missing_samples_est"] == 0
