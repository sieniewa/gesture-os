"""C1 bounded discrete steps: the default E1b research interaction strategy (architect directive M13 §1, APPROVED).

C1 replaces hold-to-move continuous control in the first prototype with single bounded steps (a scroll increment, a bounded
cursor movement). It is a TEMPORARY strategy: it does not replace the Full requirement for continuous interaction, and it
enables nothing. External actions still need a separately reviewed E1b gate (`safeguards.e1b_permitted`); a bounded step is not
a reason to enable them.

Requirements (directive) and where each is enforced:
  R1 at most one bounded action per confirmed activation    InteractionConfig.auto_disarm_after_actions = 1, plus C1Guard
                                                            refuses a second action before a new deliberate activation
  R2 explicit command allowlist                             C1_ALLOWED (action -> unit, hard cap); C1Policy validates every
                                                            step; the dispatcher (require_bounded) re-checks name, unit, cap
  R3 rate limits and automatic disarm                       C1Guard: minimum interval + maximum per rolling minute; a
                                                            violation is refused and disarms; arm timeout and one-shot
                                                            disarm in the manager
  R4 no uncontrolled repeated command generation            one-shot + quiet period before re-activation
                                                            (activation_requires_quiet_s) + rate limit; no clutch
                                                            (clutch_label None), so no continuous start exists
  R5 cancellation before execution where possible           release confirmation (the command stays pending until a quiet
                                                            window; cancelled if held too long or another gesture follows)
                                                            and C1Guard.cancel() for the operator
  R6 default-deny after uncertainty, signal loss, timeout   pending_cancel_on_reject (a rejected window cancels), signal-loss
                                                            watchdog (gap > signal_timeout_s -> force_disarm), arm timeout
  R7 transparent logging                                    C1Guard.log: activation, pending, rejection, cancellation,
                                                            refusal, default_deny, signal_loss, step, disarm (with reason);
                                                            audit() counts them
  C3 (fast resume)                                          not implemented: every step needs a new deliberate activation;
                                                            nothing resumes automatically after an uncertain release

The caps in C1_ALLOWED and the C1Policy rate defaults are PROPOSED engineering defaults for E1b shadow research, not approved
product values.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .interaction import Command, InteractionConfig, InteractionManager
from .decision import WindowDecision

# action -> (unit, hard cap per step). Destructive or open-ended actions are absent by construction.
C1_ALLOWED = {
    "scroll_up": ("lines", 5.0),
    "scroll_down": ("lines", 5.0),
    "next_slide": ("slides", 1.0),
    "previous_slide": ("slides", 1.0),
    "volume_up": ("steps", 1.0),
    "volume_down": ("steps", 1.0),
    "pointer_step": ("px", 50.0),           # bounded cursor movement in one direction; params carry the direction
}
POINTER_DIRECTIONS = ("left", "right", "up", "down")


@dataclass(frozen=True)
class BoundedStep:
    action: str
    magnitude: float
    direction: str | None = None            # pointer_step only


@dataclass
class C1Policy:
    steps: dict                             # gesture label -> BoundedStep (the explicit allowlist of this configuration)
    activation_label: object = "hand_open"
    min_interval_s: float = 1.0             # PROPOSED: between two issued steps
    max_per_minute: int = 12                # PROPOSED: rolling 60 s
    signal_timeout_s: float = 0.25          # PROPOSED: no decision for > 0.25 s (5 hops of 50 ms) = signal loss
    arm_timeout_s: float = 8.0
    activation_requires_quiet_s: float = 0.5
    command_max_hold_s: float = 1.5

    def __post_init__(self):
        errs = []
        if not self.steps:
            errs.append("no steps configured")
        for lab, st in self.steps.items():
            if st.action not in C1_ALLOWED:
                errs.append(f"{lab}: {st.action!r} is not on the C1 allowlist")
                continue
            unit, cap = C1_ALLOWED[st.action]
            if not (0 < st.magnitude <= cap):
                errs.append(f"{lab}: magnitude {st.magnitude} {unit} outside (0, {cap}]")
            if st.action == "pointer_step" and st.direction not in POINTER_DIRECTIONS:
                errs.append(f"{lab}: pointer_step needs a direction in {POINTER_DIRECTIONS}")
            if st.action != "pointer_step" and st.direction is not None:
                errs.append(f"{lab}: only pointer_step takes a direction")
        if self.activation_label in self.steps:
            errs.append("the activation gesture cannot also be a step")
        if self.min_interval_s <= 0 or self.max_per_minute < 1 or self.signal_timeout_s <= 0:
            errs.append("rate limits and signal timeout must be positive")
        if self.activation_requires_quiet_s <= 0:
            errs.append("C1 requires a quiet period before every activation")
        if errs:
            raise ValueError("; ".join(errs))

    def interaction_config(self, **overrides) -> InteractionConfig:
        cfg = dict(activation_label=self.activation_label, clutch_label=None,
                   gesture_actions={k: v.action for k, v in self.steps.items()},
                   auto_disarm_after_actions=1, command_confirmation="release", post_activation_quiet=True,
                   pending_cancel_on_reject=True, require_release_detector=True, arm_timeout_s=self.arm_timeout_s,
                   activation_requires_quiet_s=self.activation_requires_quiet_s, command_max_hold_s=self.command_max_hold_s)
        cfg.update(overrides)
        return InteractionConfig(**cfg)


def _canon(x):
    """Canonical JSON-able form: dataclasses -> dicts, dict keys -> repr (so label 1 and "1" differ), tuples -> lists."""
    import dataclasses
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: _canon(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, dict):
        return {repr(k): _canon(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set, frozenset)):
        vals = [_canon(v) for v in x]
        return sorted(vals, key=repr) if isinstance(x, (set, frozenset)) else vals
    return x if isinstance(x, (str, int, float, bool, type(None))) else repr(x)


def c1_config_fingerprint(policy: "C1Policy", cfg: InteractionConfig | None = None) -> str:
    """M14a: SHA-256 of the C1 configuration that actually runs (policy incl. steps and rates, the InteractionConfig, and the
    C1_ALLOWED caps compiled into this code). An E1b gate binds to it via scope.interaction_config_sha256, so any change to
    the policy, the interaction configuration or the caps invalidates the review."""
    import hashlib
    import json
    doc = {"schema": "gesture-os/c1-config@1", "policy": _canon(policy),
           "interaction_config": _canon(cfg if cfg is not None else policy.interaction_config()),
           "c1_allowed": _canon(C1_ALLOWED), "pointer_directions": list(POINTER_DIRECTIONS)}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_c1_config(c: InteractionConfig) -> list[str]:
    """Reasons an InteractionConfig is not a C1 configuration (empty list = C1)."""
    why = []
    if c.clutch_label is not None:
        why.append("a clutch (continuous control) is configured")
    if c.auto_disarm_after_actions != 1:
        why.append("auto_disarm_after_actions must be 1 (one action per activation)")
    if not c.pending_cancel_on_reject:
        why.append("pending_cancel_on_reject must be True (default-deny after uncertainty)")
    if c.command_confirmation == "none":
        why.append("command confirmation is required (cancellation before execution)")
    if not c.post_activation_quiet:
        why.append("post_activation_quiet must be True")
    if c.activation_requires_quiet_s <= 0:
        why.append("activation_requires_quiet_s must be > 0")
    return why


_EVENT_MAP = {"pending": "pending", "cancelled": "cancellation", "clutch_refused": "refusal", "force_disarm": "default_deny",
              "invalid": "invalid_acquisition", "valid_again": "valid_again"}


@dataclass
class C1Guard:
    """Wraps the InteractionManager for C1: converts issued actions into bounded steps and enforces R1, R3, R6, R7."""
    policy: C1Policy
    manager: InteractionManager | None = None
    log: list = field(default_factory=list)

    def __post_init__(self):
        if self.manager is None:
            self.manager = InteractionManager(self.policy.interaction_config())
        why = check_c1_config(self.manager.cfg)
        if why:
            raise ValueError("not a C1 configuration: " + "; ".join(why))
        self._last_t = None
        self._issued = deque()               # device times of issued steps (rolling minute)
        self._since_activation = 0
        self._n_events = self._n_log = 0

    def _ev(self, t, kind, **kw):
        self.log.append({"t_device_ns": int(t), "event": kind, **kw})

    def _drain(self):
        """Copy the manager's events and state transitions into the audit log (events first at equal times)."""
        new = []
        for t, e in self.manager.events[self._n_events:]:
            kind = e.split(":", 1)[0]
            if kind in _EVENT_MAP:
                new.append((t, 0, _EVENT_MAP[kind], {"detail": e.split(":", 1)[1] if ":" in e else ""}))
        for tr in self.manager.log[self._n_log:]:
            if tr["to"] == "ARMED":
                new.append((tr["t_device_ns"], 1, "activation", {}))
            elif tr["to"] == "DISARMED":
                new.append((tr["t_device_ns"], 1, "disarm", {"why": tr["why"]}))
        for t, _, kind, kw in sorted(new, key=lambda x: (x[0], x[1])):
            self._ev(t, kind, **kw)
        self._n_events, self._n_log = len(self.manager.events), len(self.manager.log)

    def tick(self, t_device_ns: int) -> list[Command]:
        """Watchdog: call periodically (also called on every update). No decision for longer than signal_timeout_s while armed
        or pending = signal loss -> default-deny (pending command cancelled, DISARMED)."""
        if self._last_t is None or self.manager.state == "DISARMED":
            return []
        gap = (t_device_ns - self._last_t) / 1e9
        if gap <= self.policy.signal_timeout_s:
            return []
        self._ev(t_device_ns, "signal_loss", gap_s=gap)
        out = self.manager.force_disarm(t_device_ns, "signal loss")
        self._drain()
        return out

    def cancel(self, t_device_ns: int, why: str = "operator cancel") -> list[Command]:
        """Operator cancel: a pending step is cancelled before execution and the session disarms."""
        out = self.manager.force_disarm(t_device_ns, why)
        self._drain()
        return out

    def update(self, d: WindowDecision) -> list[Command]:
        t = d.t_window_end_device_ns
        out = self.tick(t)
        self._last_t = t
        if self.manager.state != "DISARMED" and d.label == self.manager.cfg.reject_label:
            self._ev(t, "rejection", state=self.manager.state, pending=self.manager._pending is not None)
        result = []
        for c in out + self.manager.update(d):
            if c.kind == "state":
                if c.name == "ARMED":
                    self._since_activation = 0
                result.append(c)
            elif c.kind == "action":
                result += self._bound(c, t)
            elif c.kind == "start_continuous":                    # impossible without a clutch; refuse defensively
                self._ev(t, "refusal", detail="continuous start in C1")
                result += self.manager.force_disarm(t, "continuous start refused in C1")
            else:
                result.append(c)
        self._drain()
        return result

    def _bound(self, c: Command, t: int) -> list[Command]:
        st = self.policy.steps.get(c.label)
        while self._issued and (t - self._issued[0]) / 1e9 >= 60.0:
            self._issued.popleft()
        why = None
        if st is None or st.action != c.name:
            why = "not on the configuration allowlist"
        elif self._since_activation >= 1:
            why = "second action within one activation"
        elif self._issued and (t - self._issued[-1]) / 1e9 < self.policy.min_interval_s:
            why = "rate limit (minimum interval)"
        elif len(self._issued) >= self.policy.max_per_minute:
            why = "rate limit (per minute)"
        if why:
            self._ev(t, "refusal", detail=why, label=str(c.label), action=c.name)
            return self.manager.force_disarm(t, f"refused: {why}")
        unit, _ = C1_ALLOWED[st.action]
        params = {"bounded": True, "magnitude": float(st.magnitude), "unit": unit}
        if st.direction:
            params["direction"] = st.direction
        self._issued.append(t)
        self._since_activation += 1
        self._ev(t, "step", action=st.action, label=str(c.label), magnitude=params["magnitude"], unit=unit,
                 **({"direction": st.direction} if st.direction else {}))
        return [Command(c.kind, c.name, c.t_decided_host_ns, c.t_window_end_device_ns, c.label, c.confidence, params)]

    def audit(self) -> dict:
        n: dict = {}
        for e in self.log:
            n[e["event"]] = n.get(e["event"], 0) + 1
        return {"counts": n, "steps": n.get("step", 0), "refusals": n.get("refusal", 0),
                "cancellations": n.get("cancellation", 0), "activations": n.get("activation", 0)}
