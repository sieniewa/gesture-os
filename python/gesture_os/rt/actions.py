"""Action layer with a hard safety default: external actions are DISABLED unless explicitly enabled.

Modes: 'disabled' (E1a default: commands are logged as suppressed), 'dry_run' (logged as 'would execute'), 'enabled'
(only handlers registered in the allow-list run; there is no built-in OS input injection). Feedback (experimenter/user
display) is invoked in every mode. M10: 'enabled' is refused unless a human-signed, reviewed E1b gate record covers the frozen
interaction configuration (safeguards.e1b_permitted); actions that would have executed in 'disabled'/'dry_run' are counted
as shadow actions, separately from executed external actions. Latencies (host monotonic clock):
  action_s     = handler returned  - command decision time  (A4: local post-recognition action latency)
  feedback_s   = feedback rendered - command decision time  (A5)
  safe_stop_s  = stop executed     - clutch-release decision time (A6)
M13: `require_bounded=True` (C1 bounded discrete steps) refuses every action that is not on the C1 allowlist with
bounded-step parameters within its hard cap (`Command.params`: bounded, magnitude, unit) and every continuous start; refusals are logged ("refused_unbounded") and never counted as actions.

M14a (audit finding C, final action boundary). Passing `c1_policy` (and the `interaction_config` that actually runs) makes
the dispatcher re-check, independently of the guard and manager, before ANY action reaches a handler or the shadow count:
  allowlist            the command label maps to a configured step of the policy and the action name matches it
  bounds               bounded=True, unit of C1_ALLOWED, magnitude equal to the configured step (<= hard cap), direction
                       equal to the configured direction (pointer_step only, one of POINTER_DIRECTIONS)
  one per activation   an action needs a preceding "ARMED" state command and is the first since it
  rate limits          min_interval_s and max_per_minute of the policy on the dispatcher's host monotonic clock
  target session       `open_session(target, actions, duration_s)`: required in 'enabled' (and whenever one was opened);
                       the action must be permitted for the target and the session unexpired
  kill switch          `kill(why)` latches: every later action or continuous start is refused until `clear_kill(by)`
  fail closed          a refusal also drops the activation epoch (a new deliberate activation is needed); a handler that
                       raises latches the kill switch; continuous starts are always refused
Stop commands always pass (a stop must never be blocked). 'enabled' now REQUIRES this boundary: `c1_policy` and
`interaction_config` must be given, the configuration must be a C1 configuration, and the E1b gate record must carry
`scope.interaction_config_sha256` equal to `c1_config_fingerprint(policy, interaction_config)`, so the enabled configuration
is bound to the reviewed one (any change to policy, interaction configuration or caps voids the gate). The unbounded
'enabled' path of M10-M13 was never used (no reviewed gate exists) and is refused from M14a on. 'disabled' and 'dry_run'
without `c1_policy` behave exactly as before.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass
from typing import Callable

from .interaction import Command, InteractionConfig
from .e1b_gate import e1b_permitted
from .bounded import C1_ALLOWED, POINTER_DIRECTIONS, C1Policy, c1_config_fingerprint, check_c1_config
from .streams import now_ns

NON_DESTRUCTIVE_EXAMPLES = ("next_slide", "previous_slide", "media_play_pause", "volume_up", "volume_down", "scroll_up", "scroll_down",
                            "pointer_move", "show_notification", "pointer_step")


def _bounded_ok(cmd: Command) -> bool:
    """M13 C1: the action is on the C1 allowlist and carries bounded parameters within the hard cap."""
    p = cmd.params or {}
    if p.get("bounded") is not True or cmd.name not in C1_ALLOWED:
        return False
    unit, cap = C1_ALLOWED[cmd.name]
    m = p.get("magnitude")
    return p.get("unit") == unit and isinstance(m, (int, float)) and 0 < m <= cap


@dataclass(frozen=True)
class TargetSession:
    """M14a: the receiver (target) this session may act on, the actions it permits and when the permission expires."""
    target_id: str
    allowed_actions: frozenset
    expires_host_ns: int


class ActionDispatcher:
    def __init__(self, mode: str = "disabled", feedback: Callable[[Command], None] | None = None,
                 e1b_gate: dict | None = None, interaction_config_id: str | None = None, today: str | None = None,
                 require_bounded: bool = False, c1_policy: C1Policy | None = None,
                 interaction_config: InteractionConfig | None = None, clock: Callable[[], int] = now_ns):
        if mode not in ("disabled", "dry_run", "enabled"):
            raise ValueError(mode)
        self.c1_policy, self.config_sha256, self.interaction_config = c1_policy, None, None
        if c1_policy is not None:
            cfg = interaction_config if interaction_config is not None else c1_policy.interaction_config()
            why = check_c1_config(cfg)
            if cfg.gesture_actions != {k: v.action for k, v in c1_policy.steps.items()}:
                why.append("interaction_config.gesture_actions differ from the C1 policy steps")
            if why:
                raise ValueError("not a C1 configuration: " + "; ".join(why))
            self.interaction_config, self.config_sha256 = cfg, c1_config_fingerprint(c1_policy, cfg)
        if mode == "enabled":
            if c1_policy is None or interaction_config is None:
                raise PermissionError("external actions not permitted: 'enabled' requires the C1 boundary (c1_policy and the "
                                      "interaction_config actually running, M14a)")
            ok, why = e1b_permitted(e1b_gate, interaction_config_id, today)
            if ((e1b_gate or {}).get("scope") or {}).get("interaction_config_sha256") != self.config_sha256:
                ok, why = False, why + ["E1b gate scope.interaction_config_sha256 does not match the C1 configuration actually running"]
            if not ok:
                raise PermissionError("external actions not permitted: " + "; ".join(why))
        self.interaction_config_id = interaction_config_id
        self.mode, self.feedback, self.clock = mode, feedback, clock
        self.handlers: dict[str, Callable[[Command], None]] = {}
        self.log: list[dict] = []
        self.latency = {"action_s": [], "feedback_s": [], "safe_stop_s": []}
        self.external_actions = 0
        self.shadow_actions = 0
        self.require_bounded = require_bounded or c1_policy is not None
        self.refused = 0
        self.killed, self.kill_reason = False, None
        self.session: TargetSession | None = None
        self._armed, self._epoch_actions = False, 0
        self._permitted: deque = deque()           # host times of actions that passed the boundary (rolling minute)

    # ------------------------------------------------------------------ M14a controls
    def register(self, name: str, handler: Callable[[Command], None]) -> None:
        if name not in NON_DESTRUCTIVE_EXAMPLES:
            raise ValueError(f"{name!r} is not on the non-destructive allow-list")
        self.handlers[name] = handler

    def open_session(self, target_id: str, allowed_actions, duration_s: float) -> TargetSession:
        acts = frozenset(allowed_actions)
        if self.c1_policy is not None:
            bad = acts - {st.action for st in self.c1_policy.steps.values()}
            if bad:
                raise ValueError(f"actions not in the C1 policy: {sorted(bad)}")
        if not target_id or duration_s <= 0:
            raise ValueError("a target session needs a target id and a positive duration")
        self.session = TargetSession(target_id, acts, self.clock() + int(duration_s * 1e9))
        self.log.append({"kind": "session", "outcome": "opened", "target": target_id, "actions": sorted(acts), "t_host_ns": self.clock()})
        return self.session

    def close_session(self) -> None:
        if self.session is not None:
            self.log.append({"kind": "session", "outcome": "closed", "target": self.session.target_id, "t_host_ns": self.clock()})
        self.session = None

    def kill(self, why: str = "kill switch") -> None:
        """Latch the kill switch: every later action and continuous start is refused (stops still pass)."""
        if not self.killed:
            self.log.append({"kind": "kill", "outcome": "killed", "why": why, "t_host_ns": self.clock()})
        self.killed, self.kill_reason, self._armed = True, why, False

    def clear_kill(self, by: str) -> None:
        if not by:
            raise ValueError("clear_kill needs the name of the person clearing it")
        self.log.append({"kind": "kill", "outcome": "cleared", "by": by, "was": self.kill_reason, "t_host_ns": self.clock()})
        self.killed, self.kill_reason = False, None

    def _boundary(self, cmd: Command) -> str | None:
        """Reason the final boundary refuses `cmd`, or None. Stops are never refused."""
        if cmd.kind == "stop":
            return None
        if self.killed:
            return f"kill switch latched ({self.kill_reason})"
        if cmd.kind == "start_continuous":
            return "continuous start not permitted in C1"
        if cmd.kind != "action":
            return f"unknown command kind {cmd.kind!r}"
        st = self.c1_policy.steps.get(cmd.label)
        if st is None or st.action != cmd.name or cmd.name not in C1_ALLOWED:
            return "not on the configuration allowlist"
        p, (unit, cap) = cmd.params or {}, C1_ALLOWED[cmd.name]
        m = p.get("magnitude")
        if p.get("bounded") is not True or p.get("unit") != unit or not isinstance(m, (int, float)) or isinstance(m, bool):
            return "missing or wrong bounded-step parameters"
        if not (0 < m <= cap) or abs(float(m) - float(st.magnitude)) > 1e-12:
            return "magnitude differs from the configured bounded step"
        if cmd.name == "pointer_step":
            if p.get("direction") not in POINTER_DIRECTIONS or p.get("direction") != st.direction:
                return "invalid or unconfigured direction"
        elif "direction" in p:
            return "direction given for an action without one"
        if not self._armed:
            return "no deliberate activation precedes this action"
        if self._epoch_actions >= 1:
            return "second action within one activation"
        now = self.clock()
        while self._permitted and now - self._permitted[0] >= 60e9:
            self._permitted.popleft()
        if self._permitted and now - self._permitted[-1] < self.c1_policy.min_interval_s * 1e9:
            return "rate limit (minimum interval)"
        if len(self._permitted) >= self.c1_policy.max_per_minute:
            return "rate limit (per minute)"
        if self.mode == "enabled" or self.session is not None:
            if self.session is None:
                return "no open target session"
            if now >= self.session.expires_host_ns:
                return f"target session expired ({self.session.target_id})"
            if cmd.name not in self.session.allowed_actions:
                return f"action not permitted for target {self.session.target_id}"
        if self.mode == "enabled" and cmd.name not in self.handlers:
            return "no reviewed handler registered for this action"
        return None

    def _refuse(self, cmd: Command, outcome: str, why: str | None = None) -> None:
        self.refused += 1
        self.log.append({"kind": cmd.kind, "name": cmd.name, "outcome": outcome, "label": str(cmd.label),
                         **({"why": why} if why else {}),
                         "t_decided_host_ns": cmd.t_decided_host_ns, "t_window_end_device_ns": cmd.t_window_end_device_ns})

    # ------------------------------------------------------------------ dispatch
    def dispatch(self, cmd: Command) -> str:
        """Returns the outcome (M14a review, for the Supervisor's send pathway): "state", "refused_boundary",
        "refused_unbounded", "suppressed", "would_execute", "no_handler", "handler_error" or "executed" (the handler returned:
        the transport accepted the command; the receiver's own confirmation is a separate step)."""
        if cmd.kind == "state":
            if cmd.name == "ARMED":
                self._armed, self._epoch_actions = not self.killed, 0
            elif cmd.name == "DISARMED":
                self._armed = False
            self.log.append({"kind": "state", "name": cmd.name, "t_host_ns": now_ns()})
            if self.feedback:
                self.feedback(cmd)
            return "state"
        if self.c1_policy is not None:
            why = self._boundary(cmd)
            if why:
                self._refuse(cmd, "refused_boundary", why)
                self._armed = False                       # fail closed: a new deliberate activation is needed
                return "refused_boundary"
            if cmd.kind == "action":
                self._epoch_actions += 1
                self._permitted.append(self.clock())
        elif self.require_bounded and (cmd.kind == "start_continuous" or (cmd.kind == "action" and not _bounded_ok(cmd))):
            self._refuse(cmd, "refused_unbounded")
            return "refused_unbounded"
        outcome = "suppressed" if self.mode == "disabled" else "would_execute" if self.mode == "dry_run" else "no_handler"
        if self.mode == "enabled" and cmd.name in self.handlers:
            try:
                self.handlers[cmd.name](cmd)
            except Exception as e:                        # fail closed: a failing handler latches the kill switch
                self.kill(f"handler error in {cmd.name}: {type(e).__name__}")
                self.log.append({"kind": cmd.kind, "name": cmd.name, "outcome": "handler_error", "error": type(e).__name__,
                                 "t_decided_host_ns": cmd.t_decided_host_ns, "t_window_end_device_ns": cmd.t_window_end_device_ns})
                return "handler_error"
            outcome = "executed"
            if cmd.kind in ("action", "start_continuous"):
                self.external_actions += 1
        elif cmd.kind in ("action", "start_continuous"):
            self.shadow_actions += 1
        t_done = now_ns()
        if cmd.kind == "stop":
            self.latency["safe_stop_s"].append((t_done - cmd.t_decided_host_ns) / 1e9)
        elif cmd.kind in ("action", "start_continuous"):
            self.latency["action_s"].append((t_done - cmd.t_decided_host_ns) / 1e9)
        if self.feedback:
            self.feedback(cmd)
            self.latency["feedback_s"].append((now_ns() - cmd.t_decided_host_ns) / 1e9)
        self.log.append({"kind": cmd.kind, "name": cmd.name, "outcome": outcome, "label": str(cmd.label), "confidence": cmd.confidence,
                         "t_decided_host_ns": cmd.t_decided_host_ns, "t_done_host_ns": t_done, "t_window_end_device_ns": cmd.t_window_end_device_ns,
                         **({"ack_token": cmd.ack_token} if cmd.ack_token else {})})
        return outcome

    def counts(self) -> dict:
        out = {"mode": self.mode, "interaction_config_id": self.interaction_config_id, "executed_external_actions": self.external_actions,
               "shadow_actions": self.shadow_actions, **({"refused_unbounded": self.refused} if self.require_bounded else {})}
        if self.c1_policy is not None:
            out.update(config_sha256=self.config_sha256, killed=self.killed,
                       refusals={r: sum(1 for e in self.log if e.get("why") == r) for r in sorted({e["why"] for e in self.log if "why" in e})})
        return out
