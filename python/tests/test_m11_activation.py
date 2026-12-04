"""M11 activation strategies A/B/C (D = built-in control) and the activation-study metrics (synthetic decision streams, R0)."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from gesture_os.rt.activation import SustainedConfirmActivation, TwoStageActivation, ImuConfirmedActivation
from gesture_os.rt.interaction import InteractionManager, InteractionConfig
from gesture_os.rt.pipeline import WindowDecision

HOP = 0.05
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))


def seq(*parts):
    """parts: (label, seconds[, conf]) -> list of labels per 50 ms window."""
    out = []
    for p in parts:
        out += [(p[0], p[2] if len(p) > 2 else 0.95)] * int(round(p[1] / HOP))
    return out


def run(strategy, labels, imu=None):
    arms = []
    for k, (lab, conf) in enumerate(labels):
        d = WindowDecision(lab, conf, int(round((k + 1) * HOP * 1e9)), 0, {})
        if strategy.update(d, lab in ("rest", "reject"), bool(imu and k in imu)):
            arms.append(k)
    return arms


# ------------------------------------------------------------------ A
def A():
    return SustainedConfirmActivation("hand_open", hold_s=0.6, confirm_s=0.4, confirm_frac=0.8, release_within_s=1.0)


def test_a_arms_after_hold_confirm_and_release():
    st = A()
    arms = run(st, seq(("rest", 1), ("hand_open", 1.3), ("rest", 1)))
    assert len(arms) == 1
    whats = [w for _, w in st.events]
    assert whats == ["pending", "confirmed", "armed"]
    assert arms[0] >= int(round(2.3 / HOP)) + 2        # armed only after 3 consecutive quiet windows following the hold


def test_a_short_hold_does_not_arm_and_gives_no_feedback():
    st = A()
    assert run(st, seq(("rest", 1), ("hand_open", 0.5), ("rest", 2))) == []
    assert st.events == []


def test_a_prolonged_posture_cancels():
    st = A()
    assert run(st, seq(("rest", 1), ("hand_open", 5.0), ("rest", 2))) == []
    assert any(w == "cancelled:held too long" for _, w in st.events)


def test_a_single_rejected_window_is_not_a_release():
    st = A()
    labels = seq(("rest", 1), ("hand_open", 1.2), ("reject", 0.05), ("hand_open", 3.0), ("rest", 1))
    assert run(st, labels) == []                      # the reject does not arm; the posture then runs too long


def test_a_other_gesture_before_release_cancels():
    st = A()
    assert run(st, seq(("rest", 1), ("hand_open", 1.2), ("wrist_flexion", 1.0), ("rest", 1))) == []
    assert any(w.startswith("cancelled:other gesture") for _, w in st.events)


def test_a_lockout_until_released():
    st = A()
    # cancelled posture, then a valid activation only after a release
    arms = run(st, seq(("rest", 1), ("hand_open", 5.0), ("rest", 0.5), ("hand_open", 1.2), ("rest", 1)))
    assert len(arms) == 1


# ------------------------------------------------------------------ B
def B(second="hand_open", window_s=2.0):
    return TwoStageActivation("hand_open", second, hold1_s=0.4, hold2_s=0.4, gap_min_s=0.15, window_s=window_s)


def test_b_double_arms():
    assert len(run(B(), seq(("rest", 1), ("hand_open", 0.8), ("rest", 0.6), ("hand_open", 0.8), ("rest", 1)))) == 1


def test_b_single_stage_or_continuous_hold_does_not_arm():
    st = B()
    assert run(st, seq(("rest", 1), ("hand_open", 0.8), ("rest", 3.0))) == []
    assert any(w == "cancelled:second stage not started" for _, w in st.events)
    assert run(B(), seq(("rest", 1), ("hand_open", 5.0), ("rest", 2))) == []


def test_b_rest_flicker_inside_first_hold_is_not_a_gap():
    labels = seq(("rest", 1), ("hand_open", 0.8), ("rest", 0.05), ("hand_open", 0.8), ("rest", 2))
    assert run(B(), labels) == []


def test_b_second_stage_too_late():
    assert run(B(window_s=1.0), seq(("rest", 1), ("hand_open", 0.8), ("rest", 1.5), ("hand_open", 0.8), ("rest", 1))) == []


def test_b_close_needs_a_rest_gap():
    assert len(run(B("hand_close"), seq(("rest", 1), ("hand_open", 0.8), ("rest", 0.6), ("hand_close", 0.8), ("rest", 1)))) == 1
    st = B("hand_close")
    assert run(st, seq(("rest", 1), ("hand_open", 0.8), ("hand_close", 0.8), ("rest", 1))) == []


# ------------------------------------------------------------------ C
def test_c_needs_imu_confirmation_within_window():
    labels = seq(("rest", 1), ("hand_open", 0.8), ("rest", 1))
    hold_done = int(round(1.0 / HOP)) + int(round(0.4 / HOP))
    assert run(ImuConfirmedActivation("hand_open", hold_s=0.4, window_s=0.5), labels) == []
    assert len(run(ImuConfirmedActivation("hand_open", hold_s=0.4, window_s=0.5), labels, imu={hold_done - 4})) == 1   # 0.2 s before
    assert len(run(ImuConfirmedActivation("hand_open", hold_s=0.4, window_s=0.5), labels, imu={hold_done + 6})) == 1   # 0.3 s after
    assert run(ImuConfirmedActivation("hand_open", hold_s=0.4, window_s=0.5), labels, imu={hold_done - 20}) == []      # 1 s before
    st = ImuConfirmedActivation("hand_open", hold_s=0.4, window_s=0.5)
    run(st, labels)
    assert [w for _, w in st.events] == ["candidate", "cancelled:no IMU confirmation"]


# ------------------------------------------------------------------ InteractionManager integration
def cfg(post_quiet=True):
    return InteractionConfig(activation_label="hand_open", clutch_label="hand_close", gesture_actions={"index_extension": "scroll_down"},
                             confirm_windows=3, auto_disarm_after_actions=1, post_activation_quiet=post_quiet)


def drive(im, labels, k0=0):
    out = []
    for k, (lab, conf) in enumerate(labels, start=k0):
        out += [(k, c) for c in im.update(WindowDecision(lab, conf, int(round((k + 1) * HOP * 1e9)), 0, {}))]
    return out


def test_strategy_arms_manager_and_post_activation_quiet_blocks_the_completing_gesture():
    im = InteractionManager(cfg(), activation=B("hand_close"))
    first = seq(("rest", 1), ("hand_open", 0.8), ("rest", 0.6), ("hand_close", 2.0))
    cmds = drive(im, first)
    assert im.state == "ARMED"
    assert not any(c.kind == "start_continuous" for _, c in cmds)     # the second-stage hand_close does not engage the clutch
    cmds = drive(im, seq(("rest", 1.0), ("index_extension", 0.5)), k0=len(first))    # after the 0.8 s post-activation refractory
    assert [c.name for _, c in cmds if c.kind == "action"] == ["scroll_down"]
    assert im.state == "DISARMED"                                      # one-shot


def test_without_post_activation_quiet_the_completing_gesture_would_engage():
    im = InteractionManager(cfg(post_quiet=False), activation=B("hand_close"))
    cmds = drive(im, seq(("rest", 1), ("hand_open", 0.8), ("rest", 0.6), ("hand_close", 2.0)))
    assert any(c.kind == "start_continuous" for _, c in cmds)


def test_builtin_rule_unchanged_without_strategy():
    im = InteractionManager(cfg(post_quiet=False))
    drive(im, seq(("rest", 1), ("hand_open", 0.6)))
    assert im.state == "ARMED"


# ------------------------------------------------------------------ study metrics on a synthetic stream
def test_study_metrics_and_dispatcher_disabled():
    import m11_activation_study as M
    classes = np.array(sorted(["hand_close", "hand_open", "index_extension", "lateral_prehension", "rest", "thumb_index_opposition",
                               "wrist_extension", "wrist_flexion"]), dtype=object)
    fs = M.FS
    labels = seq(("rest", 1.5), ("hand_open", 0.8), ("rest", 1.0), ("index_extension", 5.0), ("rest", 2.0))
    P = np.full((len(labels), 8), 0.001, np.float32)
    for k, (lab, _) in enumerate(labels):
        P[k, list(classes).index(lab)] = 1.0
    P /= P.sum(1, keepdims=True)
    ends = np.round((np.arange(len(labels)) + 1) * HOP * fs).astype(int) + int(0.15 * fs)   # windows lag the segments by 150 ms
    a0, a1 = int(1.5 * fs), int(2.3 * fs)
    g0, g1 = int(3.3 * fs), int(8.3 * fs)
    S = {"P": P, "ends": ends, "n_samples": int(10.3 * fs), "seg": [("activation", "index_extension", a0, a1),
         ("gesture", "index_extension", g0, g1), ("episode", "index_extension", a0, int(10.3 * fs))]}
    R = M.replay(S, classes, "D", {})
    e = M.episode_metrics(S, R)
    assert (e["success"], e["activated"], e["attempts"], e["unintended_commands"]) == (1, 1, 1, 0)
    assert R["counts"]["executed_external_actions"] == 0 and R["counts"]["shadow_actions"] >= 1


def test_imu_sensitivity_first_order_formula():
    import m11_activation_study as M
    agg = {"background_hours": 2.0, "c_candidates": 30, "c_candidates_by_category": {"arm_movement:forearm_supination": 10, "rest": 20},
           "c_commands_per_activation_worst_case": 0.5, "success_fraction": 0.8}
    r = next(x for x in M.imu_sensitivity(agg) if x["window_s"] == 0.5 and x["false_imu_per_h_background"] == 60.0
             and x["false_imu_per_h_arm_movement"] == 3600.0)
    exp = (20 * (1 - math.exp(-60 * 1.0 / 3600)) + 10 * (1 - math.exp(-3600 * 1.0 / 3600))) / 2.0
    assert r["expected_unintended_activations_per_h_upper"] == pytest.approx(exp)
    assert r["expected_unintended_commands_per_h_upper"] == pytest.approx(exp * 0.5)
    assert r["success_fraction_by_p_detect"]["0.95"] == pytest.approx(0.76)
