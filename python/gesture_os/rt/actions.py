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
"""
from __future__ import annotations
from typing import Callable

from .interaction import Command
from .safeguards import e1b_permitted
from .streams import now_ns

NON_DESTRUCTIVE_EXAMPLES = ("next_slide", "previous_slide", "media_play_pause", "volume_up", "volume_down", "scroll_up", "scroll_down",
                            "pointer_move", "show_notification", "pointer_step")


def _bounded_ok(cmd: Command) -> bool:
    """M13 C1: the action is on the C1 allowlist and carries bounded parameters within the hard cap."""
    from .bounded import C1_ALLOWED
    p = cmd.params or {}
    if p.get("bounded") is not True or cmd.name not in C1_ALLOWED:
        return False
    unit, cap = C1_ALLOWED[cmd.name]
    m = p.get("magnitude")
    return p.get("unit") == unit and isinstance(m, (int, float)) and 0 < m <= cap


class ActionDispatcher:
    def __init__(self, mode: str = "disabled", feedback: Callable[[Command], None] | None = None,
                 e1b_gate: dict | None = None, interaction_config_id: str | None = None, today: str | None = None,
                 require_bounded: bool = False):
        if mode not in ("disabled", "dry_run", "enabled"):
            raise ValueError(mode)
        if mode == "enabled":
            ok, why = e1b_permitted(e1b_gate, interaction_config_id, today)
            if not ok:
                raise PermissionError("external actions not permitted: " + "; ".join(why))
        self.interaction_config_id = interaction_config_id
        self.mode, self.feedback = mode, feedback
        self.handlers: dict[str, Callable[[Command], None]] = {}
        self.log: list[dict] = []
        self.latency = {"action_s": [], "feedback_s": [], "safe_stop_s": []}
        self.external_actions = 0
        self.shadow_actions = 0
        self.require_bounded = require_bounded
        self.refused = 0

    def register(self, name: str, handler: Callable[[Command], None]) -> None:
        if name not in NON_DESTRUCTIVE_EXAMPLES:
            raise ValueError(f"{name!r} is not on the non-destructive allow-list")
        self.handlers[name] = handler

    def dispatch(self, cmd: Command) -> None:
        if cmd.kind == "state":
            self.log.append({"kind": "state", "name": cmd.name, "t_host_ns": now_ns()})
            if self.feedback:
                self.feedback(cmd)
            return
        if self.require_bounded and (cmd.kind == "start_continuous" or (cmd.kind == "action" and not _bounded_ok(cmd))):
            self.refused += 1
            self.log.append({"kind": cmd.kind, "name": cmd.name, "outcome": "refused_unbounded", "label": str(cmd.label),
                             "t_decided_host_ns": cmd.t_decided_host_ns, "t_window_end_device_ns": cmd.t_window_end_device_ns})
            return
        outcome = "suppressed" if self.mode == "disabled" else "would_execute" if self.mode == "dry_run" else "no_handler"
        if self.mode == "enabled" and cmd.name in self.handlers:
            self.handlers[cmd.name](cmd)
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
                         "t_decided_host_ns": cmd.t_decided_host_ns, "t_done_host_ns": t_done, "t_window_end_device_ns": cmd.t_window_end_device_ns})

    def counts(self) -> dict:
        return {"mode": self.mode, "interaction_config_id": self.interaction_config_id, "executed_external_actions": self.external_actions,
                "shadow_actions": self.shadow_actions, **({"refused_unbounded": self.refused} if self.require_bounded else {})}
