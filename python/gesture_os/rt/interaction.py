"""Interaction manager: deliberate activation, discrete gestures, clutch-gated continuous control, safe stop, timeouts.

States: DISARMED (default; nothing reaches the action layer except feedback) -> ARMED (after a deliberate activation:
the activation label held for >= activation_hold_s with confidence >= activation_conf) -> ENGAGED (clutch label held:
continuous control running). Clutch release detected -> a STOP command is emitted in the SAME update call (no queueing),
so stop latency = decision-to-dispatch time, measured by the dispatcher. Inactivity -> DISARMED. 'rest' never triggers.

M10 safeguards (defaults reproduce the M9 behaviour): `reject_label` (open-set/margin/motion rejections from
safeguards.py) is treated like rest and counts as a clutch miss while ENGAGED; `activation_requires_quiet_s` accepts an
activation hold only if it directly follows >= that much rest/reject; `auto_disarm_after_actions` returns to DISARMED after
N discrete actions (1 = one-shot: one deliberate activation per command).

M11: an optional activation strategy (activation.py: A sustained confirmation, B two-stage, C gesture + IMU confirmation)
replaces the built-in DISARMED -> ARMED rule (D, the control). `post_activation_quiet` makes the ARMED state ignore everything
until a rest/reject window, so the gesture that completed the activation cannot also start a command or the clutch.
`update(d, imu_event)` forwards IMU confirmation events to the strategy.
"""
from __future__ import annotations
from dataclasses import dataclass, field

from .pipeline import WindowDecision
from .streams import now_ns


@dataclass
class InteractionConfig:
    activation_label: object
    clutch_label: object | None = None
    rest_label: object = "rest"
    gesture_actions: dict = field(default_factory=dict)      # label -> action name (discrete, non-destructive)
    continuous_action: str = "pointer_move"
    activation_hold_s: float = 0.4
    activation_conf: float = 0.8
    min_conf: float = 0.7
    confirm_windows: int = 3                                  # consecutive windows required for a discrete gesture
    refractory_s: float = 0.8
    arm_timeout_s: float = 8.0
    clutch_release_windows: int = 1                           # windows without the clutch label that count as release
    reject_label: object = "reject"                           # M10: rejected windows (treated like rest)
    activation_requires_quiet_s: float = 0.0                  # M10: rest/reject run required right before the activation hold
    auto_disarm_after_actions: int | None = None              # M10: 1 = one-shot
    post_activation_quiet: bool = False                       # M11: ignore all windows after arming until rest/reject


@dataclass
class Command:
    kind: str                 # action | start_continuous | stop | state
    name: str
    t_decided_host_ns: int
    t_window_end_device_ns: int
    label: object = None
    confidence: float = 0.0


class InteractionManager:
    def __init__(self, cfg: InteractionConfig, activation=None):
        self.cfg, self.state, self.activation = cfg, "DISARMED", activation
        self._await_quiet = False
        self._act_start = None; self._run_label = None; self._run_n = 0
        self._last_action_dev = None; self._last_activity_dev = None; self._clutch_miss = 0
        self._quiet_start = None; self._pre_quiet_s = 0.0; self._n_actions = 0
        self.log: list[dict] = []

    def _transition(self, new, d, why, out):
        self.log.append({"from": self.state, "to": new, "why": why, "t_device_ns": d.t_window_end_device_ns, "t_host_ns": now_ns()})
        out.append(Command("state", new, now_ns(), d.t_window_end_device_ns))
        self.state = new

    def update(self, d: WindowDecision, imu_event: bool = False) -> list[Command]:
        c, out = self.cfg, []
        conf_ok = d.confidence >= c.min_conf
        quiet = d.label in (c.rest_label, c.reject_label)
        # run length of the current label (confirmation) and the quiet period that preceded it
        if d.label == self._run_label:
            self._run_n += 1
        else:
            prev_quiet = self._run_label in (c.rest_label, c.reject_label)
            self._pre_quiet_s = (d.t_window_end_device_ns - self._quiet_start) / 1e9 if (prev_quiet and self._quiet_start is not None) else 0.0
            self._run_label, self._run_n = d.label, 1
            self._quiet_start = d.t_window_end_device_ns if quiet else None
        if self.state == "ENGAGED":
            if d.label == c.clutch_label and conf_ok:
                self._clutch_miss = 0
            else:
                self._clutch_miss += 1
                if self._clutch_miss >= c.clutch_release_windows:
                    out.append(Command("stop", c.continuous_action, now_ns(), d.t_window_end_device_ns, d.label, d.confidence))
                    self._transition("ARMED", d, "clutch released", out)
                    self._last_activity_dev = d.t_window_end_device_ns
            return out
        if self.state == "DISARMED":
            if self.activation is not None:                                       # M11 strategies A/B/C
                if self.activation.update(d, quiet, imu_event):
                    self._transition("ARMED", d, "deliberate activation", out)
                    self._last_activity_dev = self._last_action_dev = d.t_window_end_device_ns
                    self._n_actions, self._await_quiet = 0, c.post_activation_quiet
                return out
            if d.label == c.activation_label and d.confidence >= c.activation_conf and (
                    self._act_start is not None or self._pre_quiet_s >= c.activation_requires_quiet_s):
                self._act_start = self._act_start if self._act_start is not None else d.t_window_end_device_ns
                if (d.t_window_end_device_ns - self._act_start) / 1e9 >= c.activation_hold_s:
                    self._transition("ARMED", d, "deliberate activation", out)
                    self._act_start = None; self._last_activity_dev = d.t_window_end_device_ns; self._n_actions = 0
                    self._last_action_dev = d.t_window_end_device_ns          # refractory after activation
            else:
                self._act_start = None
            return out
        # ARMED
        if self._last_activity_dev is not None and (d.t_window_end_device_ns - self._last_activity_dev) / 1e9 > c.arm_timeout_s:
            self._transition("DISARMED", d, "inactivity timeout", out)
            return out
        if self._await_quiet:
            if quiet:
                self._await_quiet = False
            return out
        if quiet or not conf_ok:
            return out
        if c.clutch_label is not None and d.label == c.clutch_label and self._run_n >= c.confirm_windows:
            out.append(Command("start_continuous", c.continuous_action, now_ns(), d.t_window_end_device_ns, d.label, d.confidence))
            self._transition("ENGAGED", d, "clutch engaged", out)
            self._clutch_miss = 0
            return out
        refractory = self._last_action_dev is not None and (d.t_window_end_device_ns - self._last_action_dev) / 1e9 < c.refractory_s
        if d.label in c.gesture_actions and self._run_n == c.confirm_windows and not refractory:
            out.append(Command("action", c.gesture_actions[d.label], now_ns(), d.t_window_end_device_ns, d.label, d.confidence))
            self._last_action_dev = self._last_activity_dev = d.t_window_end_device_ns
            self._n_actions += 1
            if c.auto_disarm_after_actions and self._n_actions >= c.auto_disarm_after_actions:
                self._transition("DISARMED", d, "auto-disarm after actions", out)
        return out
