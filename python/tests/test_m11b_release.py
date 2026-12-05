"""M11b fast release detection and release-latency instrumentation (synthetic, R0) + the release study's stored outputs."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from gesture_os.rt.interaction import InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import WindowDecision
from gesture_os.rt.release import EnvelopeReleaseDetector, StreamingEnvelope, envelope_series, RELEASE_EVENTS

FS = 2048.0
HOP_NS = 50_000_000
ROOT = Path(__file__).resolve().parents[2]


def emg(rng, seconds, rms, ch=12):
    return rng.normal(0, rms, (int(seconds * FS), ch))


def test_envelope_matches_brute_force_and_streaming_form():
    rng = np.random.default_rng(0)
    y = emg(rng, 2.0, 1.0)
    ends, env = envelope_series(y, FS, 0.05, 0.01)
    n = int(round(0.05 * FS))
    for k in (0, 7, len(ends) - 1):
        e = ends[k]
        assert env[k] == pytest.approx(np.sqrt(np.mean(y[e - n:e] ** 2)))
    se = StreamingEnvelope(FS, 12, 0.05, 0.01)
    out = []
    for i in range(0, len(y), 97):                                  # arbitrary block sizes
        out += se.push(y[i:i + 97])
    assert [e for e, _ in out] == [int(e) for e in ends]          # identical evaluation instants
    assert np.allclose([v for _, v in out], env, rtol=0, atol=1e-9)


def test_detector_calibration_threshold_and_separability():
    rng = np.random.default_rng(1)
    d = EnvelopeReleaseDetector(FS, env_s=0.025, n_below=2)
    c = d.calibrate([emg(rng, 3, 50.0)], [emg(rng, 3, 5.0)])
    assert c["separable"] and 5.0 < d.threshold < 50.0 and c["margin_db"] > 10
    d2 = EnvelopeReleaseDetector(FS)
    assert not d2.calibrate([emg(rng, 3, 5.0)], [emg(rng, 3, 5.2)])["separable"] and d2.threshold is None
    ends, flag = d2.detections(emg(rng, 1, 1.0))
    assert not flag.any()                                           # a non-separable detector never stops anything


def test_detector_fires_shortly_after_an_abrupt_release_and_needs_consecutive_evaluations():
    rng = np.random.default_rng(2)
    d = EnvelopeReleaseDetector(FS, env_s=0.025, hop_s=0.01, n_below=3)
    d.calibrate([emg(rng, 3, 50.0)], [emg(rng, 3, 5.0)])
    y = np.concatenate([emg(rng, 1.0, 50.0), emg(rng, 1.0, 5.0)])
    ends, flag = d.detections(y)
    first = ends[np.flatnonzero(flag)[0]]
    lat = (first - int(1.0 * FS)) / FS
    assert 0.0 < lat <= 0.025 + 3 * 0.01 + 0.011                   # envelope window + n_below evaluations
    assert not flag[ends <= int(1.0 * FS)].any()


def _engaged_manager():
    cfg = InteractionConfig(activation_label="hand_open", clutch_label="hand_close", confirm_windows=3)
    im = InteractionManager(cfg)
    seq = ["rest"] * 10 + ["hand_open"] * 10 + ["rest"] * 20 + ["hand_close"] * 5
    for k, lab in enumerate(seq):
        im.update(WindowDecision(lab, 0.99, k * HOP_NS, 0, {}))
    assert im.state == "ENGAGED"
    return im, len(seq)


def test_external_release_stops_at_its_own_time_and_requires_a_quiet_window_before_reengaging():
    im, k = _engaged_manager()
    t = k * HOP_NS - 30_000_000                                     # between classifier windows
    out = im.external_release(t)
    assert [c.kind for c in out] == ["stop", "state"] and out[0].t_window_end_device_ns == t and im.state == "ARMED"
    for j in range(6):                                              # classifier still reads the clutch: must NOT restart control
        cmds = im.update(WindowDecision("hand_close", 0.99, (k + j) * HOP_NS, 0, {}))
        assert not any(c.kind == "start_continuous" for c in cmds)
    im.update(WindowDecision("rest", 0.99, (k + 6) * HOP_NS, 0, {}))
    starts = []
    for j in range(7, 12):
        starts += [c.kind for c in im.update(WindowDecision("hand_close", 0.99, (k + j) * HOP_NS, 0, {}))]
    assert "start_continuous" in starts                             # release and re-grip re-engages normally


def test_external_release_is_a_noop_unless_engaged():
    im = InteractionManager(InteractionConfig(activation_label="hand_open", clutch_label="hand_close"))
    assert im.external_release(123) == [] and im.state == "DISARMED"


def test_six_release_events_are_named():
    assert RELEASE_EVENTS == ("physical_release", "first_indication", "software_detection", "release_decision",
                              "receiver_stop_command", "receiver_confirmed_stop")


def _tool():
    sys.path.insert(0, str(ROOT / "python/tools"))
    import m11b_release_latency as M
    return M


def test_cycle_metrics_decomposes_a_classifier_release():
    M = _tool()
    b = int(2.0 * M.FS)
    ends = np.arange(M.WIN, int(4 * M.FS), M.HOP)
    e_first = ends[np.searchsorted(ends, b)]
    R = {"starts": [int(1.0 * M.FS)], "stops": [(int(e_first + 3 * M.HOP), "classifier")]}
    rec = M.cycle_metrics([("clutch", 1.0, int(1.0 * M.FS) - 10, b)], ends, R)[0]
    assert rec["engaged"] and rec["source"] == "classifier" and rec["extra_windows"] == 3
    assert rec["latency_s"] == pytest.approx(rec["hop_phase_s"] + 3 * M.HOP / M.FS)
    assert 0 <= rec["clutch_fraction_in_detecting_window"] < 1


def test_stored_release_study_frozen_first_shadow_only_and_reproducible(tmp_path, monkeypatch):
    M = _tool()
    o = json.loads(M.OUT_PATH.read_text())
    sel = json.loads(M.SEL_PATH.read_text())
    assert o["executed_external_actions"] == 0 and "NOT E1 evidence" in o["evidence"]
    assert sel["frozen_utc"] <= o["generated_utc"] and sel["participants"] == list(range(1, 11))
    assert o["selection"]["selected"] == sel["selected"]
    monkeypatch.setattr(M, "REPORT", tmp_path / "r.md")
    M.report(o)
    assert (tmp_path / "r.md").read_text() == (ROOT / "docs/reports/m11b-release-latency.md").read_text()
