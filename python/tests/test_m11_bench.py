"""M11 phantom-bench readiness: capture tool refusals, decode inversion, importer, bench analyses and the simulated chain (R0)."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "python/tools"))
sys.path.insert(0, str(ROOT / "bench/pieeg_capture"))
from gesture_os.rt import bench as B  # noqa: E402
from gesture_os.rt import pieeg_import as PI  # noqa: E402
from gesture_os.rt.recorder import SessionRecorder  # noqa: E402
from gesture_os.rt.streams import StreamInfo  # noqa: E402
import simulate as SIM  # noqa: E402
import m11_bench_run as R  # noqa: E402

CAP = ROOT / "bench/pieeg_capture/pieeg_capture.py"


def _cap(tmp, scen, extra=(), ch=16, rate=2000, layout="pieeg16-phantom-v1", name="c"):
    sp = tmp / f"{name}.json"; sp.write_text(json.dumps(scen))
    out = tmp / name
    cmd = [sys.executable, str(CAP), "--simulate", str(sp), "--out", str(out), "--channels", str(ch), "--rate", str(rate),
           "--seconds", str(scen.get("seconds", 5)), "--contact", "phantom", "--test", "T3", "--config-id", "SIM", "--layout", layout, *extra]
    return subprocess.run(cmd, capture_output=True, text=True), out


@pytest.mark.parametrize("bad", [["--rate", "1500"], ["--channels", "12"], ["--contact", "body"]])
def test_capture_tool_refuses_silent_changes_and_body(tmp_path, bad):
    sp = tmp_path / "s.json"; sp.write_text("{}")
    args = {"--rate": "2000", "--channels": "16", "--contact": "phantom"}
    args[bad[0]] = bad[1]
    cmd = [sys.executable, str(CAP), "--simulate", str(sp), "--out", str(tmp_path / "o"), "--seconds", "1", "--test", "T3",
           "--config-id", "SIM", "--layout", "pieeg16-phantom-v1"] + sum(([k, v] for k, v in args.items()), [])
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 2 and "error" in p.stderr


def test_decode_inversion_roundtrip():
    rng = np.random.default_rng(0)
    codes = np.r_[rng.integers(-2 ** 23, 2 ** 23, 5000), np.arange(-5, 6)]
    s, bad = PI.uv_to_decoded(SIM.pieeg_decode(codes))
    back, amb = PI.decoded_to_code(s)
    assert bad == 0
    assert np.all(back[~amb] == codes[~amb])                      # exact except the flagged ambiguous codes
    assert set(codes[amb]) <= {-2, -1, 0, 1}
    assert PI.decoded_to_code(np.array([-1]))[0][0] == -3          # +2 negative offset (C13) undone


def test_simulated_chain_clean_and_impaired(tmp_path):
    p, cap = _cap(tmp_path, {"seconds": 20, "ladder": True, "seed": 1, "chip2_offset_us": 0.0}, name="clean")
    assert p.returncode == 0
    rep = PI.capture_to_session(cap, tmp_path / "s_clean")
    assert rep["sequence_available"] and rep["simulated"] is True
    a = R.analyze_session(tmp_path / "s_clean", ladder=True)
    assert a["failed"] == [] and a["timing_rules"] == "m11b"       # M11b: raw offset reported, BG7b/BG14 need the timing protocol
    assert a["pending"] == ["BG7b-corrected-residual", "BG14-timing-validity"]
    g7 = next(g for g in a["gates"] if g["gate"] == "BG7-raw-offset")
    assert g7["pass"] is None and g7["whole_samples"] == 1
    assert a["interchip"]["integer_sample_skew"] and round(a["interchip"]["offset_samples_median"]) == 1
    h = R.analyze_session(tmp_path / "s_clean", ladder=True, timing_rules="m11")
    assert h["failed"] == ["BG7-skew"] and h["pending"] == []     # historical M11 rule: one-sample skew by construction (C5)
    with pytest.raises(ValueError):
        R.analyze_session(tmp_path / "s_clean", timing_rules="raw")
    scen = {"seconds": 40, "ladder": True, "seed": 3, "ring_overflow": [[10000, 20]], "kernel_overflow": [[30000, 5]],
            "late_reads": [[50000, 2]], "chip2_ppm": 60.0, "bad_chip1": [15000]}
    p, cap = _cap(tmp_path, scen, name="imp")
    PI.capture_to_session(cap, tmp_path / "s_imp")
    a = R.analyze_session(tmp_path / "s_imp", ladder=True)
    assert a["sequence"]["lost"] == 20
    assert round(a["phase"]["chip1"]["missing_samples_est"]) == 5
    assert a["duplicates"]["groups"][0]["duplicates"] == 2 and a["duplicates"]["groups"][1]["duplicates"] == 0
    assert a["interchip"]["slips"] >= 3
    assert {"BG1a-visible-loss", "BG1b-silent-loss", "BG13-duplicates", "BG14-chip-slip", "BG16-bad-frames"} <= set(a["failed"])
    assert a["channel_order"]["order_ok"]                         # robust to the single corrupted frame


def test_no_rt_capture_refused_and_import_blocked(tmp_path):
    p, cap = _cap(tmp_path, {"seconds": 2, "rt_granted": False}, name="nort")
    assert p.returncode == 3
    meta = json.loads((cap / "capture.json").read_text())
    assert meta["status"] == "aborted" and "SCHED_FIFO" in meta["abort_reason"]
    assert "SCHED_FIFO" in (cap / "native_stderr.log").read_text()
    with pytest.raises(ValueError):
        PI.capture_to_session(cap, tmp_path / "s")


def test_12ch_layout_from_16ch_acquisition(tmp_path):
    p, cap = _cap(tmp_path, {"seconds": 10, "ladder": True, "chip2_offset_us": 0.0}, rate=1000, layout="pieeg12-phantom-v1", name="c12")
    rep = PI.capture_to_session(cap, tmp_path / "s12")
    assert rep["acquired_channels"] == 16 and rep["kept_channels"] == list(range(6)) + list(range(8, 14))
    a = R.analyze_session(tmp_path / "s12", ladder=True)
    assert a["channels"] == 12 and a["channel_order"]["order_ok"] and a["failed"] == []


def test_stock_csv_has_no_sequence(tmp_path):
    p, cap = _cap(tmp_path, {"seconds": 10, "ladder": True, "chip2_offset_us": 0.0}, name="c")
    fr = PI.read_capture(cap)["frames"]
    SIM.write_stock_csv((fr["seq"], fr["t_wall"], fr["x"]), tmp_path / "s.csv", queue_drops=[(8000, 40)])
    rep = PI.stock_csv_to_session(tmp_path / "s.csv", tmp_path / "scsv", 2000, "pieeg16-phantom-v1", "SIM")
    assert rep["sequence_available"] is False and "UNVERIFIABLE" in rep["continuity_from_sequence"]
    a = R.analyze_session(tmp_path / "scsv")
    assert isinstance(a["sequence"], str) and round(a["phase"]["chip1"]["missing_samples_est"]) == 40


def test_phantom_layout_never_with_body_contact(tmp_path):
    meta = {"session_id": "x", "participant_code": "DEV1", "consent_form_version": "v", "data_environment": "research-noncommercial",
            "contact": "phantom", "device": {"config_id": "c"}, "protocol": {},
            "montage": {"layout_id": "pieeg16-phantom-v1", "recorded_as": "monopolar", "phantom_id": "P", "phantom_description": "d",
                        "reference": {"connection": "c"}, "bias": {"connection": "open"}, "channel_index": list(range(16))}}
    st = [StreamInfo("emg", "emg", 16, 2000, "uV", tuple(f"IN{i}" for i in range(1, 17)))]
    SessionRecorder(tmp_path / "ok", meta, st).close()
    with pytest.raises(PermissionError):                         # wear gate (no sign-off) refuses first; phantom check is a second barrier
        SessionRecorder(tmp_path / "body", {**meta, "contact": "body"}, st)


def test_analysis_functions_detect_wiring_and_skew():
    fs, f0 = 2000.0, 7.3
    t = np.arange(int(20 * fs)) / fs
    ratio = (np.arange(16) + 1) / 16
    x = 300 * ratio * np.sin(2 * np.pi * f0 * t[:, None]) + np.random.default_rng(0).normal(0, 1, (len(t), 16))
    assert B.channel_order_check(x, fs, f0, ratio)["order_ok"]
    sw = x.copy(); sw[:, [3, 4]] = sw[:, [4, 3]]
    r = B.channel_order_check(sw, fs, f0, ratio)
    assert not r["order_ok"] and {m[0] for m in r["mismatches"]} == {3, 4}
    y = x.copy(); y[:, 8:] = 300 * ratio[8:] * np.sin(2 * np.pi * f0 * (t[:, None] + 250e-6))
    ic = B.interchip_slip(y, fs, f0, 7, 15)
    assert abs(ic["offset_us_median"] - 250) < 10 and ic["slips"] == 0 and not ic["integer_sample_skew"]


def test_bench_matrix_complete():
    m = R.MATRIX
    assert {c["id"] for c in m["configurations"]} == {"12x1000", "12x2000", "16x1000", "16x2000"}
    assert [t["id"] for t in m["tests"]] == [f"T{i}" for i in range(1, 15)]
    assert all(t["status"].startswith("BLOCKED") for t in m["tests"])
    for t in m["tests"]:
        for g in t["gates"]:
            assert g in R.GATES or g in ("reviewer", "report"), g
    assert "PROTOCOL READY; HARDWARE TESTS BLOCKED" in m["status"]
