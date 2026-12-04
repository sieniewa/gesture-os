"""M10 interaction safeguards: posterior/margin/open-set/motion rejection, quiet-before-activation, one-shot auto-disarm,
shadow counting and the E1b gate on enabling external actions. Synthetic data only."""
import numpy as np
import pytest

from gesture_os.rt.actions import ActionDispatcher
from gesture_os.rt.interaction import Command, InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import EmgDecoder, Montage, Pipeline, StreamingFilter, Windower, WindowDecision
from gesture_os.rt.safeguards import (E1B_CHECKS, MotionGate, OpenSetModel, RejectionConfig, SafeguardedDecoder, e1b_permitted,
                                      gate_decision)
from gesture_os.rt.sources import ReplaySource, synthetic_emg

FS = 2000.0


def e1b_fixture(cfg_id="cfg-test"):
    """TEST FIXTURE ONLY - not a real review. Shows the fields a reviewed E1b gate record must carry."""
    return {"schema": "gesture-os/e1b-gate@1", "signed_by_human": True, "reviewer": {"name": "fixture", "role": "fixture"},
            "report_ref": {"file": "fixture.pdf", "sha256": "00" * 32}, "scope": {"interaction_config_id": cfg_id},
            "valid_until": "2027-12-31", "checks": {cid: {"status": "pass"} for cid, _ in E1B_CHECKS}}


def dec(label, conf, t_s):
    return WindowDecision(label, conf, int(round(t_s * 1e9)), 0, {})


def cfg(**kw):
    return InteractionConfig(activation_label="open", clutch_label="fist", rest_label="rest", gesture_actions={"pinch": "next_slide", "tap": "volume_up"},
                             activation_hold_s=0.4, confirm_windows=3, refractory_s=0.3, arm_timeout_s=5.0, **kw)


def feed(im, seq, t=0.0, hop=0.05):
    out = []
    for lab, n in seq:
        for _ in range(n):
            out += im.update(dec(lab, 0.95, t)); t += hop
    return out, t


def test_gate_decision_reasons():
    c = RejectionConfig(min_posterior=0.8, min_margin=0.3)
    assert gate_decision("a", {"a": 0.95, "b": 0.05}, 1.0, c, 2.0) == ("a", None)
    assert gate_decision("a", {"a": 0.7, "b": 0.3}, 1.0, c, 2.0) == ("reject", "posterior")
    assert gate_decision("a", {"a": 0.81, "b": 0.6}, 1.0, RejectionConfig(min_margin=0.3), None) == ("reject", "margin")
    assert gate_decision("a", {"a": 0.95, "b": 0.05}, 3.0, c, 2.0) == ("reject", "open_set")
    assert gate_decision("a", {"a": 0.95, "b": 0.05}, 1.0, c, 2.0, motion_blocked=True) == ("reject", "motion")


def test_open_set_threshold_from_training_and_far_rejection():
    rng = np.random.default_rng(0)
    mu = rng.normal(0, 3, (3, 5))
    y = np.repeat(np.arange(3), 400); X = mu[y] + rng.normal(0, 1, (len(y), 5))
    m = OpenSetModel().fit(X, y)
    thr = m.threshold(0.99)
    assert abs(np.mean(m.distance(X) > thr) - 0.01) < 0.005               # calibrated on training data
    far = mu.mean(0) + 15 * rng.normal(0, 1, (200, 5))
    assert np.mean(m.distance(far) > thr) > 0.95


def test_motion_gate_blocks_during_and_after_motion():
    g = MotionGate(gyro_max_rad_s=2.0, hold_s=0.5)
    t = np.arange(0, 2000) * 1_000_000                                      # 1 kHz IMU, 2 s
    gyro = np.zeros((2000, 3)); gyro[800:900, 2] = 4.0                      # 0.8-0.9 s wrist rotation
    acc = np.tile([0.0, 0.0, 9.81], (2000, 1))
    g.update(t, gyro, acc)
    assert not g.blocked(int(0.7e9)) and g.blocked(int(0.85e9)) and g.blocked(int(1.35e9)) and not g.blocked(int(1.45e9))


def test_quiet_before_activation_and_one_shot():
    # without the safeguard, an 'open' run directly after another gesture arms the system (M9 behaviour)
    im = InteractionManager(cfg())
    feed(im, (("pinch", 6), ("open", 12)))
    assert im.state == "ARMED"
    im = InteractionManager(cfg(activation_requires_quiet_s=0.5))
    feed(im, (("pinch", 6), ("open", 12)))                                  # no quiet period -> not armed
    assert im.state == "DISARMED"
    feed(im, (("rest", 4), ("open", 12)))                                   # 0.2 s quiet -> still not armed
    assert im.state == "DISARMED"
    out, _ = feed(im, (("reject", 12), ("open", 12)))                       # 0.6 s of rejected windows counts as quiet
    assert im.state == "ARMED" and any(c.kind == "state" and c.name == "ARMED" for c in out)
    # one-shot: one deliberate activation per discrete command
    im = InteractionManager(cfg(auto_disarm_after_actions=1))
    out, _ = feed(im, (("rest", 10), ("open", 12), ("rest", 8), ("pinch", 5), ("rest", 8), ("tap", 5)))
    acts = [c for c in out if c.kind == "action"]
    assert [a.name for a in acts] == ["next_slide"] and im.state == "DISARMED"


def test_reject_is_quiet_and_releases_clutch():
    im = InteractionManager(cfg())
    out, t = feed(im, (("rest", 10), ("open", 12), ("rest", 8), ("fist", 4)))
    assert im.state == "ENGAGED"
    out, _ = feed(im, (("reject", 1),), t)
    assert [c.kind for c in out][:1] == ["stop"] and im.state == "ARMED"
    out, _ = feed(im, (("reject", 20),), t + 1)
    assert not [c for c in out if c.kind == "action"]


def test_safeguarded_decoder_in_pipeline_rejects_unseen_activity():
    names = {0: "rest", 1: "open", 2: "pinch"}
    def stream(seq, seed):
        lab = np.concatenate([np.full(int(s * FS), g) for g, s in seq]); return synthetic_emg(lab, FS, 12, seed=seed), lab
    xtr, ltr = stream([(g, 3.0) for g in (0, 1, 2)] * 3, 7)
    by, feats = {}, []
    w, f = Windower(400, 100, 12), StreamingFilter(FS, 12)
    for win, t_end in w.push(f.process(xtr), np.arange(len(xtr))):
        by.setdefault(names[int(ltr[t_end])], []).append(win)
    base = EmgDecoder.train(by)
    from gesture_os.sensing.emg_baseline import td_features
    X = np.concatenate([td_features(np.stack(v)) for v in by.values()]); y = np.concatenate([[k] * len(v) for k, v in by.items()])
    osm = OpenSetModel().fit(X, y)
    sd = SafeguardedDecoder(base, RejectionConfig(min_posterior=0.9, open_set_quantile=0.99), osm)
    rng = np.random.default_rng(5)
    unseen = rng.normal(0, 1, (int(4 * FS), 12)) * np.r_[np.full(6, 400.0), np.full(6, 2.0)]   # strong activity on unseen channels
    pipe = Pipeline(FS, 12, Montage("mono", [list(range(12))]), sd)
    labs = [d.label for b in ReplaySource(unseen, FS, 10.0).blocks() for d in pipe.process(b)]
    assert np.mean(np.array(labs) == "reject") > 0.9 and sd.rejections.get("open_set", 0) > 0
    xte, lte = stream([(0, 1.0), (1, 2.0), (0, 1.0), (2, 2.0)], 7)            # same class set + seed -> same gains, new noise
    pipe = Pipeline(FS, 12, Montage("mono", [list(range(12))]), SafeguardedDecoder(base, RejectionConfig(min_posterior=0.9, open_set_quantile=0.99), osm))
    labs = np.array([d.label for b in ReplaySource(xte, FS, 10.0).blocks() for d in pipe.process(b)])
    assert np.mean(labs != "reject") > 0.7                                  # known gestures mostly accepted


def test_dispatcher_shadow_counts_and_e1b_gate():
    d = ActionDispatcher()
    for k in ("action", "start_continuous", "stop"):
        d.dispatch(Command(k, "next_slide", 0, 0))
    assert d.counts() == {"mode": "disabled", "interaction_config_id": None, "executed_external_actions": 0, "shadow_actions": 2}
    with pytest.raises(PermissionError):
        ActionDispatcher("enabled")
    with pytest.raises(PermissionError):
        ActionDispatcher("enabled", e1b_gate=e1b_fixture("other-cfg"), interaction_config_id="cfg-test", today="2027-01-01")
    bad = e1b_fixture(); bad["signed_by_human"] = False; bad["checks"]["E1B-2"] = {"status": "fail"}
    ok, why = e1b_permitted(bad, "cfg-test", "2027-01-01")
    assert not ok and any("human" in r for r in why) and any("E1B-2" in r for r in why)
    assert not e1b_permitted(e1b_fixture(), "cfg-test", "2028-06-01")[0]          # expired
    calls = []
    d2 = ActionDispatcher("enabled", e1b_gate=e1b_fixture(), interaction_config_id="cfg-test", today="2027-01-01")
    d2.register("next_slide", lambda c: calls.append(c))
    d2.dispatch(Command("action", "next_slide", 0, 0)); d2.dispatch(Command("action", "volume_up", 0, 0))
    assert d2.counts()["executed_external_actions"] == 1 and d2.counts()["shadow_actions"] == 1 and len(calls) == 1
