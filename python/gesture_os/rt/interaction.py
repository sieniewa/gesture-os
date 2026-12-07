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

M11b: `command_confirmation="release"` turns a confirmed discrete gesture into a PENDING command (event "pending:<label>")
that is issued only when the user releases to rest/reject: the command fires on the first quiet window after confirmation,
if the gesture was not held longer than `command_max_hold_s` after confirmation and no more than
`command_transition_windows` windows of another label came before the quiet window. Otherwise it is cancelled
("cancelled:<why>") and nothing is accepted until a quiet window. This blocks commands from prolonged or wandering
movements (e.g. unknown gestures misread as a command), at the cost of brief commands and added latency (hold + release).
`command_confirmation="gesture"` additionally requires an explicit confirmation gesture after the release:
`command_confirm_label` (default hand_open, which has no meaning while ARMED) held for `command_confirm_windows` windows within
`command_confirm_within_s` of the release. The command is issued at the confirmation. One more movement per command.
The clutch is never confirmed: continuous control starts and stops as before. Events are logged in `events`.
`external_release(t)` lets an independent fast release detector stop continuous control at its own time (M11b §5).

M12 session-separability gate (architect directive M12 §6, APPROVED): with `require_release_detector=True`, continuous
control is available only while a SEPARABLE stop-only release detector is installed for the session
(`set_release_detector(calibration)`, the dict from `EnvelopeReleaseDetector.calibrate`). Without one, the clutch is refused
(event "clutch_refused:...") and the session runs without continuous control: the slower classifier release path is never a
substitute. If the detector is withdrawn or becomes non-separable while ENGAGED, control is stopped at once and the clutch
needs a quiet window and a separable detector before it can engage again. Discrete gestures and every stop path are
unaffected. The default (False) reproduces M11b.

M13 (C1 bounded discrete steps, rt/bounded.py): `pending_cancel_on_reject` makes an uncertain (rejected) window cancel a pending
command instead of confirming it, so only a clean rest window confirms (default-deny after uncertainty). `force_disarm(t, why)`
cancels any pending command, stops continuous control if running and returns to DISARMED (signal loss, operator cancel).
`Command.params` carries the bound of a bounded step (None for every earlier command). `post_activation_quiet` now also applies
to the built-in activation rule (D): no historical tool combined the two (they set it False for D), so earlier results are
unchanged; C1 uses it so that the activation hold cannot run straight into a command.

M14a (audit finding A): a decision with `valid=False` (acquisition fault, recovery interval, bad or unknown signal quality;
pipeline.py) is signal loss. If anything is armed, pending or engaged, the manager calls `force_disarm` (pending command
cancelled, continuous control stopped, DISARMED). In every state it restarts all timing runs (activation hold, confirmation
run, the quiet period required before an activation, the activation strategy), so nothing observed before the fault can count
afterwards: after a fault the user must make a NEW deliberate activation, preceded by a new quiet period. Invalid decisions
never confirm, start or complete anything. Events: "invalid:<fault>" at the start of an invalid episode, "valid_again" at its
end. Valid decisions behave exactly as before.
"""
from __future__ import annotations
from dataclasses import dataclass, field

from .decision import WindowDecision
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
    command_confirmation: str = "none"                        # M11b: "none" | "release" | "gesture"
    command_confirm_label: object = "hand_open"               # M11b: confirmation gesture ("gesture" mode)
    command_confirm_windows: int = 3                          # M11b
    command_confirm_within_s: float = 2.0                     # M11b: from the release to the completed confirmation
    command_max_hold_s: float = 1.5                           # M11b: max hold after confirmation (release mode)
    command_transition_windows: int = 3                       # M11b: other-label windows tolerated before the release
    require_release_detector: bool = False                    # M12: continuous control only with a separable release detector
    pending_cancel_on_reject: bool = False                    # M13: a rejected (uncertain) window cancels a pending command


@dataclass
class Command:
    kind: str                 # action | start_continuous | stop | state
    name: str
    t_decided_host_ns: int
    t_window_end_device_ns: int
    label: object = None
    confidence: float = 0.0
    params: dict | None = None    # M13: bounded-step parameters (magnitude, unit, bounded=True); None otherwise
    ack_token: str | None = None  # M14a review: receiver acknowledgement token set by the Supervisor's send pathway


class InteractionManager:
    def __init__(self, cfg: InteractionConfig, activation=None):
        self.cfg, self.state, self.activation = cfg, "DISARMED", activation
        self._await_quiet = False
        self._act_start = None; self._run_label = None; self._run_n = 0
        self._last_action_dev = None; self._last_activity_dev = None; self._clutch_miss = 0
        self._quiet_start = None; self._pre_quiet_s = 0.0; self._n_actions = 0
        self._pending = None
        self._release_cal = None
        self._invalid_active = False
        self.log: list[dict] = []
        self.events: list[tuple[int, str]] = []
        if cfg.command_confirmation not in ("none", "release", "gesture"):
            raise ValueError(f"unknown command_confirmation {cfg.command_confirmation!r}")

    def _transition(self, new, d, why, out):
        self.log.append({"from": self.state, "to": new, "why": why, "t_device_ns": d.t_window_end_device_ns, "t_host_ns": now_ns()})
        out.append(Command("state", new, now_ns(), d.t_window_end_device_ns))
        self.state = new

    def update(self, d: WindowDecision, imu_event: bool = False) -> list[Command]:
        if getattr(d, "valid", True) is False:
            return self._invalid_decision(d)
        if self._invalid_active:
            self._invalid_active = False
            self.events.append((d.t_window_end_device_ns, "valid_again"))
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
                    self._await_quiet = c.post_activation_quiet                # M13: also for the built-in rule (C1)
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
        if self._pending is not None:                                          # M11b command confirmation
            self._pending_update(d, quiet, out)
            return out
        if quiet or not conf_ok:
            return out
        if c.clutch_label is not None and d.label == c.clutch_label and self._run_n >= c.confirm_windows:
            if not self.continuous_control_available:                          # M12 session-separability gate
                if self._run_n == c.confirm_windows:
                    self.events.append((d.t_window_end_device_ns, "clutch_refused:no separable release detector"))
                return out
            out.append(Command("start_continuous", c.continuous_action, now_ns(), d.t_window_end_device_ns, d.label, d.confidence))
            self._transition("ENGAGED", d, "clutch engaged", out)
            self._clutch_miss = 0
            return out
        refractory = self._last_action_dev is not None and (d.t_window_end_device_ns - self._last_action_dev) / 1e9 < c.refractory_s
        if d.label in c.gesture_actions and self._run_n == c.confirm_windows and not refractory:
            if c.command_confirmation in ("release", "gesture"):
                self._pending = {"label": d.label, "t0": d.t_window_end_device_ns, "n_other": 0, "phase": "hold",
                                 "t_release": None, "n_confirm": 0}
                self._last_activity_dev = d.t_window_end_device_ns
                self.events.append((d.t_window_end_device_ns, f"pending:{d.label}"))
                return out
            self._issue(d.label, d, out)
        return out

    def _issue(self, label, d: WindowDecision, out: list) -> None:
        c = self.cfg
        out.append(Command("action", c.gesture_actions[label], now_ns(), d.t_window_end_device_ns, label, d.confidence))
        self._last_action_dev = self._last_activity_dev = d.t_window_end_device_ns
        self._n_actions += 1
        if c.auto_disarm_after_actions and self._n_actions >= c.auto_disarm_after_actions:
            self._transition("DISARMED", d, "auto-disarm after actions", out)

    def _pending_update(self, d: WindowDecision, quiet: bool, out: list) -> None:
        c, P, t = self.cfg, self._pending, d.t_window_end_device_ns
        if c.pending_cancel_on_reject and d.label == c.reject_label:
            self._cancel_pending(t, "uncertain window (rejected)")
            return
        if P["phase"] == "hold":
            if quiet:
                if c.command_confirmation == "release":
                    self._pending = None
                    self._issue(P["label"], d, out)
                else:
                    P.update(phase="confirm", t_release=t, n_other=0)
                    self.events.append((t, f"awaiting_confirmation:{P['label']}"))
            elif d.label == P["label"]:
                if (t - P["t0"]) / 1e9 > c.command_max_hold_s:
                    self._cancel_pending(t, "held too long")
            else:
                P["n_other"] += 1
                if P["n_other"] > c.command_transition_windows:
                    self._cancel_pending(t, "other gesture before release")
            return
        # phase "confirm" (gesture mode): the confirmation gesture must complete within the window after the release
        if (t - P["t_release"]) / 1e9 > c.command_confirm_within_s:
            self._cancel_pending(t, "no confirmation")
            return
        if d.label == c.command_confirm_label:
            P["n_confirm"] += 1
            if P["n_confirm"] >= c.command_confirm_windows:
                self._pending = None
                self._issue(P["label"], d, out)
                self._await_quiet = True                    # the confirmation gesture cannot start anything else
        elif quiet:
            P["n_confirm"] = 0
        else:
            P["n_other"] += 1
            if P["n_other"] > c.command_transition_windows:
                self._cancel_pending(t, "other gesture instead of confirmation")

    def external_release(self, t_device_ns: int, why: str = "fast release detector") -> list[Command]:
        """M11b: an independent release detector (rt/release.py) stops continuous control IMMEDIATELY, at its own time, without
        waiting for the next classifier window. It can only stop. Afterwards the clutch re-engages only after a quiet window
        (the user must release and re-grip), so a still-misread clutch cannot restart control at once."""
        out: list[Command] = []
        if self.state != "ENGAGED":
            return out
        d = WindowDecision(None, 0.0, t_device_ns, 0, {})
        out.append(Command("stop", self.cfg.continuous_action, now_ns(), t_device_ns, None, 0.0))
        self._transition("ARMED", d, f"clutch released ({why})", out)
        self._last_activity_dev = t_device_ns
        self._clutch_miss, self._await_quiet = 0, True
        return out

    @property
    def release_detector_separable(self) -> bool:
        return bool(self._release_cal) and self._release_cal.get("separable") is True

    @property
    def continuous_control_available(self) -> bool:
        """False when the M12 session-separability gate is on and no separable release detector is installed."""
        return self.cfg.clutch_label is not None and (not self.cfg.require_release_detector or self.release_detector_separable)

    def set_release_detector(self, calibration: dict | None, t_device_ns: int | None = None) -> list[Command]:
        """M12: install (or withdraw, with None) the session's release-detector calibration. If the gate is on and the
        detector is not separable while ENGAGED, continuous control stops immediately; re-engaging needs a quiet window."""
        self._release_cal = dict(calibration) if calibration else None
        t = 0 if t_device_ns is None else t_device_ns
        self.events.append((t, "release_detector:" + ("separable" if self.release_detector_separable else "not separable")))
        out: list[Command] = []
        if self.state == "ENGAGED" and not self.continuous_control_available:
            d = WindowDecision(None, 0.0, t, 0, {})
            out.append(Command("stop", self.cfg.continuous_action, now_ns(), t, None, 0.0))
            self._transition("ARMED", d, "release detector not separable (session-separability gate)", out)
            self._last_activity_dev = t
            self._clutch_miss, self._await_quiet = 0, True
        return out

    def force_disarm(self, t_device_ns: int, why: str) -> list[Command]:
        """M13: default-deny. Cancel a pending command, stop continuous control if running, return to DISARMED."""
        out: list[Command] = []
        d = WindowDecision(None, 0.0, t_device_ns, 0, {})
        if self._pending is not None:
            self._cancel_pending(t_device_ns, why)
        if self.state == "ENGAGED":
            out.append(Command("stop", self.cfg.continuous_action, now_ns(), t_device_ns, None, 0.0))
        if self.state != "DISARMED":
            self._transition("DISARMED", d, why, out)
        self._act_start, self._clutch_miss, self._await_quiet = None, 0, False
        self.events.append((t_device_ns, f"force_disarm:{why}"))
        return out

    def _invalid_decision(self, d: WindowDecision) -> list[Command]:
        """M14a: an invalid decision is signal loss. Disarm if anything is active; restart every timing run in all states."""
        t, why = d.t_window_end_device_ns, f"invalid acquisition ({d.fault or 'unspecified'})"
        out: list[Command] = []
        if not self._invalid_active:
            self.events.append((t, f"invalid:{d.fault or 'unspecified'}"))
        if self.state != "DISARMED" or self._pending is not None:
            out = self.force_disarm(t, why)
        self._invalid_active = True
        self._act_start, self._run_label, self._run_n, self._quiet_start, self._pre_quiet_s = None, None, 0, None, 0.0
        if self.activation is not None and hasattr(self.activation, "reset"):
            self.activation.reset()
        return out

    def _cancel_pending(self, t_ns: int, why: str) -> None:
        self.events.append((t_ns, f"cancelled:{why}"))
        self._pending, self._await_quiet = None, True
