"""M13 C1 bounded discrete steps (directive §1): one bounded action per activation, allowlist, rate limits, default-deny after
uncertainty / signal loss / timeout, cancellation before execution, transparent logging, dispatcher refusal of unbounded commands.
R0 software tests only (synthetic decision streams); they say nothing about recognition accuracy or physical safety."""
import pytest

from gesture_os.rt.actions import NON_DESTRUCTIVE_EXAMPLES, ActionDispatcher
from gesture_os.rt.bounded import C1_ALLOWED, BoundedStep, C1Guard, C1Policy, check_c1_config
from gesture_os.rt.interaction import Command, InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import WindowDecision

HOP = 50_000_000  # 50 ms


def policy(**kw):
    return C1Policy(steps={"fist": BoundedStep("scroll_down", 3), "pinch": BoundedStep("pointer_step", 20, "right")}, **kw)


class Stream:
    def __init__(self, guard):
        self.g, self.t, self.out = guard, 0, []

    def feed(self, label, n, conf=0.95):
        for _ in range(n):
            self.t += HOP
            self.out += self.g.update(WindowDecision(label, conf, self.t, 0, {}))
        return self

    def gap(self, s):
        self.t += int(s * 1e9)
        return self

    def activate(self):
        return self.feed("rest", 12).feed("hand_open", 10).feed("rest", 16)      # quiet 0.6 s, hold 0.5 s, release past refractory

    def gesture(self, label="fist"):
        return self.feed(label, 4).feed("rest", 2)                                # confirm 3 windows, release confirms

    def actions(self):
        return [c for c in self.out if c.kind == "action"]


def test_c1_allowlist_is_non_destructive_and_policy_validates():
    assert set(C1_ALLOWED) <= set(NON_DESTRUCTIVE_EXAMPLES)
    assert "media_play_pause" not in C1_ALLOWED and "pointer_move" not in C1_ALLOWED      # toggles / continuous excluded
    with pytest.raises(ValueError, match="not on the C1 allowlist"):
        C1Policy(steps={"fist": BoundedStep("show_notification", 1)})
    with pytest.raises(ValueError, match="outside"):
        C1Policy(steps={"fist": BoundedStep("scroll_down", 6)})
    with pytest.raises(ValueError, match="direction"):
        C1Policy(steps={"fist": BoundedStep("pointer_step", 10)})
    with pytest.raises(ValueError, match="activation gesture"):
        C1Policy(steps={"hand_open": BoundedStep("scroll_down", 1)})
    with pytest.raises(ValueError, match="quiet period"):
        policy(activation_requires_quiet_s=0)


def test_c1_config_rejects_clutch_and_multi_action_configs():
    cfg = policy().interaction_config()
    assert check_c1_config(cfg) == [] and cfg.clutch_label is None and cfg.auto_disarm_after_actions == 1
    for bad in (dict(clutch_label="fist2"), dict(auto_disarm_after_actions=None), dict(pending_cancel_on_reject=False),
                dict(command_confirmation="none")):
        with pytest.raises(ValueError, match="not a C1 configuration"):
            C1Guard(policy(), manager=InteractionManager(policy().interaction_config(**bad)))


def test_one_bounded_step_per_activation_then_disarmed():
    s = Stream(C1Guard(policy())).activate().gesture("fist")
    (a,) = s.actions()
    assert a.name == "scroll_down" and a.params == {"bounded": True, "magnitude": 3.0, "unit": "lines"}
    assert s.g.manager.state == "DISARMED"
    s.feed("rest", 30).gesture("fist").gesture("pinch")            # no new activation -> nothing
    assert len(s.actions()) == 1
    s.activate().gesture("pinch")
    assert s.actions()[-1].params == {"bounded": True, "magnitude": 20.0, "unit": "px", "direction": "right"}
    a = s.g.audit()
    assert a["steps"] == 2 and a["activations"] == 2 and a["counts"]["disarm"] == 2


def test_holding_a_gesture_never_repeats():
    s = Stream(C1Guard(policy())).activate().feed("fist", 200)      # 10 s hold: held too long -> cancelled, never repeated
    assert s.actions() == []
    assert any(e["event"] == "cancellation" and "held too long" in e["detail"] for e in s.g.log)


def test_rejected_window_cancels_pending_step():
    s = Stream(C1Guard(policy())).activate().feed("fist", 4).feed("reject", 1).feed("rest", 3)
    assert s.actions() == []
    ev = [e["event"] for e in s.g.log]
    assert "rejection" in ev and "cancellation" in ev
    assert ev.index("rejection") < ev.index("cancellation")


def test_signal_loss_cancels_pending_and_disarms():
    g = C1Guard(policy())
    s = Stream(g).activate().feed("fist", 4).gap(0.5).feed("rest", 3)
    assert s.actions() == [] and g.manager.state == "DISARMED"
    kinds = [e["event"] for e in g.log]
    assert "signal_loss" in kinds and "cancellation" in kinds and "default_deny" in kinds
    # tick() alone (no decisions arriving at all) also disarms
    g2 = C1Guard(policy())
    s2 = Stream(g2).activate()
    assert g2.manager.state == "ARMED"
    g2.tick(s2.t + int(0.3e9))
    assert g2.manager.state == "DISARMED"


def test_arm_timeout_disarms():
    s = Stream(C1Guard(policy(arm_timeout_s=2.0))).activate().feed("rest", 50)
    assert s.g.manager.state == "DISARMED"
    assert any(e["event"] == "disarm" and e["why"] == "inactivity timeout" for e in s.g.log)


def test_operator_cancel_before_execution():
    g = C1Guard(policy())
    s = Stream(g).activate().feed("fist", 4)
    assert g.manager._pending is not None
    g.cancel(s.t + HOP)
    s.feed("rest", 3)
    assert s.actions() == [] and g.manager.state == "DISARMED"
    assert any(e["event"] == "cancellation" and e["detail"] == "operator cancel" for e in g.log)


def test_rate_limits_refuse_and_disarm():
    # per-minute cap of 2: the third step inside a minute is refused and the session disarms
    s = Stream(C1Guard(policy(max_per_minute=2))).activate().gesture().activate().gesture().activate().gesture()
    assert len(s.actions()) == 2
    assert any(e["event"] == "refusal" and e["detail"] == "rate limit (per minute)" for e in s.g.log)
    assert s.g.manager.state == "DISARMED"
    s.gap(61).activate().gesture()                                  # the rolling minute has passed
    assert len(s.actions()) == 3
    # minimum interval: 5 s between steps is longer than one activation cycle
    s2 = Stream(C1Guard(policy(min_interval_s=5.0))).activate().gesture().activate().gesture()
    assert len(s2.actions()) == 1
    assert any(e["detail"] == "rate limit (minimum interval)" for e in s2.g.log if e["event"] == "refusal")


def test_second_action_in_one_activation_refused_even_if_manager_misconfigured():
    g = C1Guard(policy())
    g.manager.cfg.auto_disarm_after_actions = 2                     # simulate a configuration error after construction
    s = Stream(g).activate().gesture("fist").feed("rest", 30).gesture("pinch")
    assert len(s.actions()) == 1
    assert any(e["event"] == "refusal" and e["detail"] == "second action within one activation" for e in g.log)
    assert g.manager.state == "DISARMED"


def test_dispatcher_require_bounded_refuses_unbounded_and_continuous():
    d = ActionDispatcher("dry_run", require_bounded=True)
    t = 0
    d.dispatch(Command("action", "scroll_down", t, t, "fist", 0.9))                                     # no params
    d.dispatch(Command("action", "scroll_down", t, t, "fist", 0.9, {"bounded": True, "magnitude": 50, "unit": "lines"}))  # over cap
    d.dispatch(Command("action", "scroll_down", t, t, "fist", 0.9, {"bounded": True, "magnitude": 3, "unit": "px"}))      # wrong unit
    d.dispatch(Command("action", "media_play_pause", t, t, "x", 0.9, {"bounded": True, "magnitude": 1, "unit": "steps"}))
    d.dispatch(Command("start_continuous", "pointer_move", t, t, "x", 0.9))
    d.dispatch(Command("action", "scroll_down", t, t, "fist", 0.9, {"bounded": True, "magnitude": 3, "unit": "lines"}))
    c = d.counts()
    assert c["refused_unbounded"] == 5 and c["shadow_actions"] == 1 and c["executed_external_actions"] == 0
    assert "refused_unbounded" not in ActionDispatcher("dry_run").counts()


def test_c1_end_to_end_shadow_only_no_external_actions():
    g = C1Guard(policy())
    disp = ActionDispatcher("disabled", require_bounded=True)
    s = Stream(g).activate().gesture("fist").activate().gesture("pinch").activate().feed("fist", 4).feed("reject", 2)
    for c in s.out:
        disp.dispatch(c)
    c = disp.counts()
    assert c["executed_external_actions"] == 0 and c["refused_unbounded"] == 0 and c["shadow_actions"] == 2
    with pytest.raises(PermissionError):                            # bounded steps do not open the E1b gate
        ActionDispatcher("enabled", require_bounded=True)


def test_audit_log_is_complete_and_ordered():
    g = C1Guard(policy())
    Stream(g).activate().gesture("fist").activate().feed("fist", 4).feed("reject", 1).feed("rest", 3)
    ts = [e["t_device_ns"] for e in g.log]
    assert ts == sorted(ts)
    kinds = {e["event"] for e in g.log}
    assert {"activation", "pending", "step", "disarm", "rejection", "cancellation"} <= kinds
    assert all("t_device_ns" in e for e in g.log)


def test_activation_hold_cannot_run_straight_into_a_step():
    # hand_open hold -> fist without an intervening rest window: post_activation_quiet ignores the fist entirely
    s = Stream(C1Guard(policy())).feed("rest", 12).feed("hand_open", 10).feed("fist", 30).feed("rest", 3)
    assert s.actions() == [] and not any(e["event"] == "pending" for e in s.g.log)
    # no quiet period before the hold -> no activation at all
    s2 = Stream(C1Guard(policy())).feed("fist", 5).feed("hand_open", 10).feed("rest", 16).gesture("fist")
    assert s2.actions() == [] and s2.g.audit()["activations"] == 0
