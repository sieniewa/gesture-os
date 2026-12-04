"""M9 real-time core: causality/equivalence, windowing, clock sync, recorder, interaction safety, dispatcher defaults."""
import json
from pathlib import Path

import numpy as np
import pytest

from gesture_os.rt.streams import Block, ClockSync, RingBuffer
from gesture_os.rt.sources import ReplaySource, synthetic_emg
from gesture_os.rt.pipeline import StreamingFilter, Windower, Montage, Pipeline, EmgDecoder, WindowDecision
from gesture_os.rt.interaction import InteractionManager, InteractionConfig
from gesture_os.rt.actions import ActionDispatcher
from gesture_os.rt.recorder import SessionRecorder, read_session
from gesture_os.rt.streams import StreamInfo

ROOT = Path(__file__).resolve().parents[2]
FS = 2000.0


def test_streaming_filter_equals_offline_forward_filter():
    from scipy.signal import butter, sosfilt
    x = np.random.default_rng(0).normal(size=(5003, 3))
    f = StreamingFilter(FS, 3)
    y = np.concatenate([f.process(x[i:i + 37]) for i in range(0, len(x), 37)])
    sos = butter(4, [20, 450], btype="bandpass", fs=FS, output="sos")
    assert np.allclose(y, sosfilt(sos, x, axis=0), atol=1e-12)


def test_windower_independent_of_block_size():
    x = np.random.default_rng(1).normal(size=(1000, 2)); t = np.arange(1000) * 500_000
    def run(bs):
        w = Windower(400, 100, 2); out = []
        for i in range(0, 1000, bs):
            out += w.push(x[i:i + bs], t[i:i + bs])
        return out
    a, b = run(7), run(250)
    assert len(a) == len(b) == 7 and all(np.array_equal(p[0], q[0]) and p[1] == q[1] for p, q in zip(a, b))


def test_montages():
    x = np.arange(24, dtype=float).reshape(2, 12)
    assert Montage("bipolar", [list(range(6)), list(range(6, 12))]).apply(x).tolist() == [[-6.0] * 6] * 2
    assert np.allclose(Montage("car", [list(range(6)), list(range(6, 12))]).apply(x).sum(1), 0)
    with pytest.raises(ValueError):
        Montage("bipolar", [[0, 1], [2]])


def test_clock_sync_recovers_offset_and_drift():
    rng = np.random.default_rng(2); cs = ClockSync()
    for k in range(600):                                               # 10 min of 1 s pairs: drift needs minutes, not seconds
        dev = k * 1_000_000_000
        cs.add(dev, 5_000_000_000 + dev * (1 + 40e-6) + 2_000_000 + rng.exponential(3_000_000))   # 2 ms fixed + jittered delay
    f = cs.fit()
    assert abs(f["drift_ppm"] - 40) < 1 and abs(f["offset_ns"] - 5_002_000_000) < 500_000


def test_ring_buffer_and_gap_detection():
    rb = RingBuffer(5, 1)
    for seq, i in enumerate((0, 3, 6)):
        rb.push(Block("emg", np.arange(i, i + 3, dtype=float)[:, None], 0, FS, 0, seq=seq if seq < 2 else 5))
    assert rb.last(5)[:, 0].tolist() == [4, 5, 6, 7, 8] and rb.gaps == 1 and rb.total == 9


PLACEMENT = {"layout_id": "grabmyo-wrist12-v1", "recorded_as": "monopolar", "arm": "right", "electrode_type": "gel_AgAgCl",
             "skin_prep": "synthetic", "circumference_mm": 160.0, "ring_axial_from_ulnar_styloid_mm": [30.0, 50.0],
             "electrode1_landmark": "volar_midline", "index_direction": "toward_ulnar", "reference": {"site": "olecranon", "electrode_type": "gel_AgAgCl"},
             "bias": {"site": "lateral_epicondyle", "electrode_type": "gel_AgAgCl"}, "donning_index": 1}


def test_recorder_roundtrip_and_refuses_repo(tmp_path):
    meta = {"session_id": "E1a-dev-001", "participant_code": "P-DEV-01", "consent_form_version": "dev-self", "data_environment": "product",
            "contact": "none", "device": {"class": "synthetic"}, "montage": PLACEMENT, "protocol": "E1a"}
    info = [StreamInfo("emg", "emg", 12, FS, "uV"), StreamInfo("markers", "marker", 1, 0.0, "label")]
    with pytest.raises(ValueError):
        SessionRecorder(ROOT / "tmp_rec", meta, info, repo_root=ROOT)
    labels = np.repeat(np.array([0, 1, 0]), 400)
    x = synthetic_emg(labels, FS, 12)
    rec = SessionRecorder(tmp_path / "s", meta, info, repo_root=ROOT)
    for b in ReplaySource(x, FS, 10.0, labels=labels).blocks():
        rec.write(b)
    rec.event("prompt", value="gesture 1"); rec.close()
    s = read_session(tmp_path / "s")
    assert np.allclose(s["streams"]["emg"]["x"], x.astype("<f4")) and len(s["streams"]["emg"]["t_device_ns"]) == len(x)
    assert [e["value"] for e in s["events"] if e["kind"] == "marker"] == ["0", "1", "0"] and s["meta"]["samples"]["emg"] == len(x)


def dec(label, conf, t_s):
    return WindowDecision(label, conf, int(t_s * 1e9), 0, {})


def cfg():
    return InteractionConfig(activation_label="open", clutch_label="fist", rest_label="rest", gesture_actions={"pinch": "next_slide"},
                             activation_hold_s=0.4, confirm_windows=3, refractory_s=0.5, arm_timeout_s=2.0)


def test_interaction_activation_actions_clutch_stop_timeout():
    im = InteractionManager(cfg()); out = []
    t = 0.0
    for lab, n in (("pinch", 10), ("rest", 5)):                     # gestures before activation never act
        for _ in range(n):
            out += im.update(dec(lab, 0.95, t)); t += 0.05
    assert im.state == "DISARMED" and not [c for c in out if c.kind == "action"]
    for _ in range(10):
        out += im.update(dec("open", 0.95, t)); t += 0.05
    assert im.state == "ARMED"
    t += 0.6
    for _ in range(4):
        out += im.update(dec("pinch", 0.95, t)); t += 0.05
    acts = [c for c in out if c.kind == "action"]
    assert len(acts) == 1 and acts[0].name == "next_slide"
    for _ in range(4):
        out += im.update(dec("fist", 0.95, t)); t += 0.05
    assert im.state == "ENGAGED"
    res = im.update(dec("rest", 0.95, t)); t += 0.05                 # release: STOP in the same update call
    assert res[0].kind == "stop" and im.state == "ARMED"
    for _ in range(3):
        im.update(dec("rest", 0.95, t)); t += 1.0
    assert im.state == "DISARMED"


def test_low_confidence_and_rest_never_act():
    im = InteractionManager(cfg()); t = 0.0
    for _ in range(10):
        im.update(dec("open", 0.95, t)); t += 0.05
    out = []
    for lab, c in (("pinch", 0.5),) * 10 + (("rest", 0.99),) * 10:
        out += im.update(dec(lab, c, t)); t += 0.05
    assert not [c for c in out if c.kind == "action"]


def test_dispatcher_defaults_and_allowlist():
    im = InteractionManager(cfg()); d = ActionDispatcher()            # default: disabled
    assert d.mode == "disabled"
    calls = []
    with pytest.raises(ValueError):
        d.register("delete_files", lambda c: None)
    d.register("next_slide", lambda c: calls.append(c))
    t = 0.0
    for lab, n in (("open", 10), ("rest", 12), ("pinch", 4)):
        for _ in range(n):
            for c in im.update(dec(lab, 0.95, t)):
                d.dispatch(c)
            t += 0.05
    assert d.external_actions == 0 and not calls and any(e.get("outcome") == "suppressed" for e in d.log)
    with pytest.raises(PermissionError):                               # M10: 'enabled' needs a reviewed E1b gate record
        ActionDispatcher("enabled")
    from test_m10_safeguards import e1b_fixture
    d2 = ActionDispatcher("enabled", e1b_gate=e1b_fixture(), interaction_config_id="cfg-test", today="2027-01-01")
    d2.register("next_slide", lambda c: calls.append(c))
    from gesture_os.rt.interaction import Command
    d2.dispatch(Command("action", "next_slide", 0, 0)); d2.dispatch(Command("stop", "pointer_move", 0, 0))
    assert d2.external_actions == 1 and len(calls) == 1 and len(d2.latency["safe_stop_s"]) == 1


def test_end_to_end_synthetic_chain():
    rng = np.random.default_rng(3)
    names = {0: "rest", 1: "open", 2: "pinch", 3: "fist"}
    def stream(seq):
        lab = np.concatenate([np.full(int(s * FS), g) for g, s in seq]); return synthetic_emg(lab, FS, 12, seed=7), lab
    xtr, ltr = stream([(g, 3.0) for g in (0, 1, 2, 3)] * 3)
    by = {}
    w = Windower(400, 100, 12); f = StreamingFilter(FS, 12)
    y = f.process(xtr)
    for win, t_end in w.push(y, np.arange(len(y))):
        by.setdefault(names[int(ltr[t_end])], []).append(win)
    decoder = EmgDecoder.train(by)
    xte, lte = stream([(0, 1.0), (1, 1.0), (0, 1.0), (2, 1.0), (0, 1.0), (3, 1.5), (0, 1.0)])
    pipe = Pipeline(FS, 12, Montage("mono", [list(range(12))]), decoder)
    c = cfg(); c.arm_timeout_s = 5.0
    im, disp = InteractionManager(c), ActionDispatcher("dry_run", feedback=lambda c: None)
    for b in ReplaySource(xte, FS, 10.0).blocks():
        for d in pipe.process(b):
            for c in im.update(d):
                disp.dispatch(c)
    kinds = [e["kind"] for e in disp.log]
    assert "action" in kinds and "stop" in kinds and disp.external_actions == 0
    assert max(disp.latency["safe_stop_s"]) < 0.1 and max(disp.latency["action_s"]) < 0.2
    del rng


def test_replay_output_flags_not_evidence():
    o = json.loads((ROOT / "web/samples/m9_rt_replay.json").read_text())
    assert o["summary"]["external_actions_executed"] == 0
    assert set(o["modes"]) == {"cross_day", "calibrated"}
