"""Interaction manager: deliberate activation, discrete gestures, clutch-gated continuous control, safe stop, timeouts.

States: DISARMED (default; nothing reaches the action layer except feedback) -> ARMED (after a deliberate activation:
the activation label held for >= activation_hold_s with confidence >= activation_conf) -> ENGAGED (clutch label held:
continuous control running). Clutch release detected -> a STOP command is emitted in the SAME update call (no queueing),
so stop latency = decision-to-dispatch time, measured by the dispatcher. Inactivity -> DISARMED. 'rest' never triggers.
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


@dataclass
class Command:
    kind: str                 # action | start_continuous | stop | state
    name: str
    t_decided_host_ns: int
    t_window_end_device_ns: int
    label: object = None
    confidence: float = 0.0


class InteractionManager:
    def __init__(self, cfg: InteractionConfig):
        self.cfg, self.state = cfg, "DISARMED"
        self._act_start = None; self._run_label = None; self._run_n = 0
        self._last_action_dev = None; self._last_activity_dev = None; self._clutch_miss = 0
        self.log: list[dict] = []

    def _transition(self, new, d, why, out):
        self.log.append({"from": self.state, "to": new, "why": why, "t_device_ns": d.t_window_end_device_ns, "t_host_ns": now_ns()})
        out.append(Command("state", new, now_ns(), d.t_window_end_device_ns))
        self.state = new

    def update(self, d: WindowDecision) -> list[Command]:
        c, out = self.cfg, []
        conf_ok = d.confidence >= c.min_conf
        # run length of the current label (confirmation)
        if d.label == self._run_label:
            self._run_n += 1
        else:
            self._run_label, self._run_n = d.label, 1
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
            if d.label == c.activation_label and d.confidence >= c.activation_conf:
                self._act_start = self._act_start if self._act_start is not None else d.t_window_end_device_ns
                if (d.t_window_end_device_ns - self._act_start) / 1e9 >= c.activation_hold_s:
                    self._transition("ARMED", d, "deliberate activation", out)
                    self._act_start = None; self._last_activity_dev = d.t_window_end_device_ns
                    self._last_action_dev = d.t_window_end_device_ns          # refractory after activation
            else:
                self._act_start = None
            return out
        # ARMED
        if self._last_activity_dev is not None and (d.t_window_end_device_ns - self._last_activity_dev) / 1e9 > c.arm_timeout_s:
            self._transition("DISARMED", d, "inactivity timeout", out)
            return out
        if d.label == c.rest_label or not conf_ok:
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
        return out
