"""M14a audit finding C: the final action boundary in ActionDispatcher cannot be bypassed by a future enabled C1 mode.

R0 software tests. The E1b gate records below are TEST FIXTURES ONLY: no review exists and nothing here enables external
actions in any real session."""
import pytest

from gesture_os.rt.actions import ActionDispatcher
from gesture_os.rt.bounded import BoundedStep, C1Guard, C1Policy, c1_config_fingerprint
from gesture_os.rt.decision import WindowDecision
from gesture_os.rt.e1b_gate import E1B_CHECKS
from gesture_os.rt.interaction import Command

HOP = 50_000_000


def policy(**kw):
    return C1Policy(steps={"fist": BoundedStep("scroll_down", 3), "pinch": BoundedStep("pointer_step", 20, "right")}, **kw)


def gate(sha, cfg_id="cfg-c1"):
    """TEST FIXTURE ONLY - not a real review."""
    return {"schema": "gesture-os/e1b-gate@1", "signed_by_human": True, "reviewer": {"name": "fixture", "role": "fixture"},
            "report_ref": {"file": "fixture.pdf", "sha256": "00" * 32},
            "scope": {"interaction_config_id": cfg_id, "interaction_config_sha256": sha},
            "valid_until": "2027-12-31", "checks": {cid: {"status": "pass"} for cid, _ in E1B_CHECKS}}


class Clock:
    def __init__(self):
        self.t = 10**12

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += int(s * 1e9)


def step(label="fist", name="scroll_down", **p):
    params = {"bounded": True, "magnitude": 3.0, "unit": "lines", **p}
    return Command("action", name, 0, 0, label, 0.95, params)


ARMED, DISARMED = Command("state", "ARMED", 0, 0), Command("state", "DISARMED", 0, 0)


def dry(pol=None, **kw):
    clk = Clock()
    return ActionDispatcher("dry_run", c1_policy=pol or policy(), clock=clk, **kw), clk


def outcomes(d):
    return [(e["outcome"], e.get("why")) for e in d.log if e["kind"] == "action"]


def test_fingerprint_binds_policy_configuration_and_caps():
    p = policy()
    fp = c1_config_fingerprint(p)
    assert fp == c1_config_fingerprint(policy()) and len(fp) == 64
    assert fp != c1_config_fingerprint(policy(min_interval_s=2.0))
    assert fp != c1_config_fingerprint(p, p.interaction_config(arm_timeout_s=5.0))
    assert fp != c1_config_fingerprint(C1Policy(steps={"fist": BoundedStep("scroll_down", 2), "pinch": BoundedStep("pointer_step", 20, "right")}))


def test_enabled_requires_boundary_and_matching_configuration_hash():
    p = policy()
    cfg = p.interaction_config()
    fp = c1_config_fingerprint(p, cfg)
    with pytest.raises(PermissionError, match="C1 boundary"):
        ActionDispatcher("enabled", e1b_gate=gate(fp), interaction_config_id="cfg-c1", today="2027-01-01")
    with pytest.raises(PermissionError, match="interaction_config_sha256"):
        ActionDispatcher("enabled", e1b_gate=gate("ab" * 32), interaction_config_id="cfg-c1", today="2027-01-01",
                         c1_policy=p, interaction_config=cfg)
    with pytest.raises(PermissionError, match="interaction_config_sha256"):     # reviewed config, but a different one runs
        ActionDispatcher("enabled", e1b_gate=gate(fp), interaction_config_id="cfg-c1", today="2027-01-01",
                         c1_policy=p, interaction_config=p.interaction_config(arm_timeout_s=20.0))
    with pytest.raises(ValueError, match="not a C1 configuration"):
        ActionDispatcher("dry_run", c1_policy=p, interaction_config=p.interaction_config(clutch_label="grip"))
    d = ActionDispatcher("enabled", e1b_gate=gate(fp), interaction_config_id="cfg-c1", today="2027-01-01", c1_policy=p,
                         interaction_config=cfg)
    assert d.config_sha256 == fp and d.counts()["config_sha256"] == fp


def test_enabled_needs_session_and_handler_and_executes_one_bounded_step():
    p, clk = policy(), Clock()
    cfg = p.interaction_config()
    d = ActionDispatcher("enabled", e1b_gate=gate(c1_config_fingerprint(p, cfg)), interaction_config_id="cfg-c1",
                         today="2027-01-01", c1_policy=p, interaction_config=cfg, clock=clk)
    calls = []
    d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1] == ("refused_boundary", "no open target session") and not calls
    d.open_session("laptop-1", {"scroll_down"}, duration_s=60)
    d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1] == ("refused_boundary", "no reviewed handler registered for this action")
    d.register("scroll_down", calls.append)
    clk.advance(2); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][0] == "executed" and len(calls) == 1 and d.external_actions == 1
    with pytest.raises(ValueError, match="not in the C1 policy"):
        d.open_session("laptop-1", {"volume_up"}, 60)


def test_allowlist_bounds_units_and_directions():
    d, clk = dry()
    cases = [
        (Command("action", "volume_up", 0, 0, "fist", 0.9, {"bounded": True, "magnitude": 1.0, "unit": "steps"}), "not on the configuration allowlist"),
        (step(label="unknown"), "not on the configuration allowlist"),
        (step(magnitude=5.0), "magnitude differs from the configured bounded step"),
        (step(magnitude=6.0), "magnitude differs from the configured bounded step"),
        (step(unit="px"), "missing or wrong bounded-step parameters"),
        (step(bounded=False), "missing or wrong bounded-step parameters"),
        (Command("action", "scroll_down", 0, 0, "fist", 0.9, None), "missing or wrong bounded-step parameters"),
        (step(direction="up"), "direction given for an action without one"),
        (Command("action", "pointer_step", 0, 0, "pinch", 0.9, {"bounded": True, "magnitude": 20.0, "unit": "px", "direction": "left"}),
         "invalid or unconfigured direction"),
        (Command("action", "pointer_step", 0, 0, "pinch", 0.9, {"bounded": True, "magnitude": 20.0, "unit": "px", "direction": "diagonal"}),
         "invalid or unconfigured direction"),
    ]
    for cmd, why in cases:
        clk.advance(5); d.dispatch(ARMED); d.dispatch(cmd)
        assert outcomes(d)[-1] == ("refused_boundary", why), (cmd, outcomes(d)[-1])
    clk.advance(5); d.dispatch(ARMED)
    d.dispatch(Command("action", "pointer_step", 0, 0, "pinch", 0.9, {"bounded": True, "magnitude": 20.0, "unit": "px", "direction": "right"}))
    assert outcomes(d)[-1] == ("would_execute", None) and d.shadow_actions == 1


def test_one_action_per_activation_independent_of_the_guard():
    d, clk = dry()
    d.dispatch(step())
    assert outcomes(d)[-1] == ("refused_boundary", "no deliberate activation precedes this action")
    d.dispatch(ARMED); d.dispatch(step()); clk.advance(5); d.dispatch(step())
    assert [o for o, _ in outcomes(d)[-2:]] == ["would_execute", "refused_boundary"]
    assert outcomes(d)[-1][1] == "second action within one activation"
    clk.advance(5); d.dispatch(ARMED); d.dispatch(DISARMED); d.dispatch(step())
    assert outcomes(d)[-1][1] == "no deliberate activation precedes this action"
    # a refusal drops the activation: the next valid step needs a new ARMED state
    clk.advance(5); d.dispatch(ARMED); d.dispatch(step(magnitude=4.0)); d.dispatch(step())
    assert outcomes(d)[-1][1] == "no deliberate activation precedes this action"


def test_rate_limits_on_the_dispatcher_clock():
    d, clk = dry(policy(min_interval_s=1.0, max_per_minute=2))
    d.dispatch(ARMED); d.dispatch(step())
    clk.advance(0.5); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][1] == "rate limit (minimum interval)"
    clk.advance(1.0); d.dispatch(ARMED); d.dispatch(step())
    clk.advance(1.5); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][1] == "rate limit (per minute)"
    clk.advance(60); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1] == ("would_execute", None)


def test_session_permission_and_expiry():
    d, clk = dry()
    d.open_session("tablet", {"pointer_step"}, duration_s=10)
    d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][1] == "action not permitted for target tablet"
    d.open_session("tablet", {"scroll_down"}, duration_s=10)
    clk.advance(11); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][1] == "target session expired (tablet)"
    d.close_session(); clk.advance(2); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1] == ("would_execute", None)                     # dry_run without a session: shadow only


def test_kill_switch_and_continuous_refusal_but_stops_always_pass():
    d, clk = dry()
    d.dispatch(Command("start_continuous", "pointer_move", 0, 0))
    assert d.log[-1]["why"] == "continuous start not permitted in C1"
    d.kill("experimenter")
    d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][1] == "kill switch latched (experimenter)"
    d.dispatch(Command("stop", "pointer_move", 0, 0))
    assert d.log[-1]["kind"] == "stop" and d.log[-1]["outcome"] == "would_execute"
    with pytest.raises(ValueError):
        d.clear_kill("")
    d.clear_kill("experimenter A"); clk.advance(5); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1] == ("would_execute", None)


def test_failing_handler_latches_the_kill_switch():
    p, clk = policy(), Clock()
    cfg = p.interaction_config()
    d = ActionDispatcher("enabled", e1b_gate=gate(c1_config_fingerprint(p, cfg)), interaction_config_id="cfg-c1",
                         today="2027-01-01", c1_policy=p, interaction_config=cfg, clock=clk)
    d.open_session("laptop", {"scroll_down"}, 600)
    d.register("scroll_down", lambda c: 1 / 0)
    d.dispatch(ARMED); d.dispatch(step())
    assert d.killed and d.log[-1]["outcome"] == "handler_error" and d.external_actions == 0
    clk.advance(5); d.dispatch(ARMED); d.dispatch(step())
    assert outcomes(d)[-1][1].startswith("kill switch latched")


def test_guard_and_boundary_together_in_dry_run_and_legacy_paths_unchanged():
    p = policy()
    g, (d, clk) = C1Guard(p), dry(p)
    t = 0
    for lab, n in (("rest", 12), ("hand_open", 10), ("rest", 16), ("fist", 4), ("rest", 2)):
        for _ in range(n):
            t += HOP
            for c in g.update(WindowDecision(lab, 0.95, t, 0, {})):
                d.dispatch(c)
    assert d.shadow_actions == 1 and d.refused == 0 and d.external_actions == 0
    legacy = ActionDispatcher("dry_run", require_bounded=True)            # M13 behaviour without a policy is unchanged
    legacy.dispatch(step(magnitude=5.0))
    assert legacy.log[-1]["outcome"] == "would_execute"
    assert ActionDispatcher().counts() == {"mode": "disabled", "interaction_config_id": None, "executed_external_actions": 0,
                                           "shadow_actions": 0}
