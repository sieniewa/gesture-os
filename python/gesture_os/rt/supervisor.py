"""Runtime supervision independent of incoming decisions (M14a, audit finding B: watchdog and disarm independence).

`C1Guard.tick` and the manager's arm timeout run only when a caller passes a new decision; if decisions stop arriving they
never fire. `Supervisor` closes that gap. It is the single entry point to the interaction target (an `InteractionManager` or a
`C1Guard`) and checks deadlines on the HOST MONOTONIC clock (`streams.now_ns`), either from its own background thread
(`start()`) or from explicit `check(now)` calls (deterministic tests). Every call into the target holds one lock, so the
thread and the decision path never interleave.

Faults and what they do (deadlines are PROPOSED engineering defaults, not approved values):
  acquisition freeze      no block noted for > acquisition_timeout_s              transient fault -> force disarm
  decoder freeze          no VALID decision for > decision_timeout_s              transient fault -> force disarm
                          (missing and invalid decisions count the same)
  receiver timeout /      a command registered with `sent()` (a STOP, an action) LATCHED fault -> force disarm, dispatcher
  lost STOP ack           is not acknowledged within ack_timeout_s                kill switch; cleared only by operator_reset
  kill switch             `kill(why)`                                             LATCHED, as above

While a transient fault lasts, decisions are not forwarded (a stale decoder backlog cannot arm anything). The fault clears at
the first valid decision received while blocks are flowing again, but the target stays DISARMED: force_disarm restarts
every timing run, so a NEW deliberate activation (with its preceding quiet period) is required. While LATCHED, decisions are
not forwarded at all, so nothing can arm until a person calls `operator_reset(by)`. No fault ever re-arms anything.

The supervisor proves software behaviour only. It does not demonstrate physical safe-stop timing: receiver-side stop latency
(A6) must still be measured on real hardware.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable

from .decision import WindowDecision
from .interaction import Command
from .streams import now_ns


@dataclass(frozen=True)
class SupervisorConfig:
    acquisition_timeout_s: float = 0.25        # PROPOSED: no block received (5 x 50 ms hops)
    decision_timeout_s: float = 0.25           # PROPOSED: no valid decision while anything is active
    ack_timeout_s: float = 0.1                 # PROPOSED: receiver acknowledgement deadline (the A6 stop deadline is 100 ms)
    period_s: float = 0.01                     # supervision thread period

    def __post_init__(self):
        if min(self.acquisition_timeout_s, self.decision_timeout_s, self.ack_timeout_s, self.period_s) <= 0:
            raise ValueError("supervisor deadlines and period must be positive")


class Supervisor:
    def __init__(self, target, cfg: SupervisorConfig = SupervisorConfig(), dispatch: Callable[[Command], None] | None = None,
                 dispatcher=None, clock: Callable[[], int] = now_ns):
        self.target, self.cfg, self.clock = target, cfg, clock
        self.dispatch = dispatch if dispatch is not None else (dispatcher.dispatch if dispatcher is not None else None)
        self.dispatcher = dispatcher
        self.lock = threading.RLock()
        self.state = "OK"                      # OK | FAULT (transient) | LATCHED
        self.fault: str | None = None
        self.log: list[dict] = []
        self.dropped_while_latched = 0
        self.dropped_during_fault = 0
        t = clock()
        self._last_block = t                   # host ns; supervision starts "fresh" at construction
        self._last_valid = t
        self._last_dev = 0                     # last device time seen (for the device-time estimate in logs/commands)
        self._last_dev_host = t
        self._acks: dict[int, dict] = {}
        self._next_token = 1
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # ------------------------------------------------------------------ helpers
    @property
    def _manager(self):
        return getattr(self.target, "manager", self.target)

    def _active(self) -> bool:
        m = self._manager
        return m.state != "DISARMED" or getattr(m, "_pending", None) is not None

    def _dev_estimate(self, now: int) -> int:
        return int(self._last_dev + max(0, now - self._last_dev_host))

    def _ev(self, now: int, event: str, **kw) -> None:
        self.log.append({"t_host_ns": int(now), "event": event, **kw})

    def _disarm(self, now: int, why: str) -> list[Command]:
        t = self._dev_estimate(now)
        out = self.target.cancel(t, why) if hasattr(self.target, "cancel") else self.target.force_disarm(t, why)
        self._emit(out)
        return out

    def _emit(self, cmds: list[Command]) -> None:
        if self.dispatch is not None:
            for c in cmds:
                self.dispatch(c)

    def _enter(self, now: int, state: str, why: str) -> list[Command]:
        """Enter FAULT or LATCHED: log once per episode and force a disarm in every state (restarts all timing runs)."""
        if self.state == "LATCHED" or (self.state == state and self.fault == why):
            return []
        self.state, self.fault = state, why
        self._ev(now, "fault" if state == "FAULT" else "latched", why=why)
        out = self._disarm(now, why)
        if state == "LATCHED" and self.dispatcher is not None and hasattr(self.dispatcher, "kill"):
            self.dispatcher.kill(why)
        return out

    # ------------------------------------------------------------------ inputs
    def note_block(self, host_ns: int | None = None) -> None:
        """Acquisition heartbeat: call for every block received (from the acquisition thread)."""
        with self.lock:
            self._last_block = self.clock() if host_ns is None else int(host_ns)

    def update(self, d: WindowDecision) -> list[Command]:
        """Forward one decision to the target. Returns the target's commands (also passed to `dispatch` when configured)."""
        with self.lock:
            now = self.clock()
            self._last_dev, self._last_dev_host = int(d.t_window_end_device_ns), now
            if self.state == "LATCHED":
                self.dropped_while_latched += 1
                return []
            valid = getattr(d, "valid", True) is not False
            if valid:
                self._last_valid = now
            if self.state == "FAULT":
                if not (valid and now - self._last_block <= self.cfg.acquisition_timeout_s * 1e9):
                    self.dropped_during_fault += 1         # e.g. a stale decoder backlog while acquisition is still frozen
                    return []
                self._ev(now, "recovered", after=self.fault)
                self.state, self.fault = "OK", None
            out = self.target.update(d)
            self._emit(out)
            return out

    def sent(self, cmd: Command, host_ns: int | None = None) -> int:
        """Register a command sent to a receiver that must acknowledge it within ack_timeout_s. Returns its token."""
        with self.lock:
            tok = self._next_token
            self._next_token += 1
            self._acks[tok] = {"kind": cmd.kind, "name": cmd.name, "t_sent": self.clock() if host_ns is None else int(host_ns)}
            return tok

    def acknowledge(self, token: int, host_ns: int | None = None) -> bool:
        """Receiver acknowledgement. A late acknowledgement (after the fault latched) does not clear the fault."""
        with self.lock:
            a = self._acks.pop(token, None)
            if a is not None:
                self._ev(self.clock() if host_ns is None else int(host_ns), "ack", kind=a["kind"], name=a["name"])
            return a is not None

    def kill(self, why: str = "kill switch") -> list[Command]:
        with self.lock:
            return self._enter(self.clock(), "LATCHED", why)

    def operator_reset(self, by: str) -> None:
        """Clear a LATCHED fault. A person must call this; the target stays DISARMED and needs a new deliberate activation."""
        if not by:
            raise ValueError("operator_reset needs the name of the person resetting")
        with self.lock:
            now = self.clock()
            self._ev(now, "operator_reset", by=by, cleared=self.fault)
            self._acks.clear()
            self.state, self.fault = "OK", None
            self._last_block = self._last_valid = now

    # ------------------------------------------------------------------ supervision
    def check(self, now: int | None = None) -> list[Command]:
        """Evaluate all deadlines at host time `now`. Safe to call from any thread."""
        with self.lock:
            now = self.clock() if now is None else int(now)
            for tok, a in list(self._acks.items()):
                if now - a["t_sent"] > self.cfg.ack_timeout_s * 1e9:
                    del self._acks[tok]
                    kind = "lost STOP acknowledgement" if a["kind"] == "stop" else "receiver timeout"
                    return self._enter(now, "LATCHED", f"{kind} ({a['kind']} {a['name']})")
            if self.state == "LATCHED":
                return []
            if now - self._last_block > self.cfg.acquisition_timeout_s * 1e9:
                return self._enter(now, "FAULT", "acquisition freeze")
            if self._active() and now - self._last_valid > self.cfg.decision_timeout_s * 1e9:
                return self._enter(now, "FAULT", "decoder freeze or no valid decisions")
            return []

    def start(self) -> None:
        """Run `check()` every period_s on a daemon thread (host monotonic clock)."""
        if self._thread is not None:
            return
        self._stop.clear()

        def run():
            while not self._stop.wait(self.cfg.period_s):
                self.check()
        self._thread = threading.Thread(target=run, name="gesture-os-supervisor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
