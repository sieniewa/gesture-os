"""Runtime supervision independent of incoming decisions (M14a, audit finding B: watchdog and disarm independence).

`C1Guard.tick` and the manager's arm timeout run only when a caller passes a new decision; if decisions stop arriving they
never fire. `Supervisor` closes that gap. It is the single entry point to the interaction target (an `InteractionManager` or a
`C1Guard`) and checks deadlines on the HOST MONOTONIC clock (`streams.now_ns`), either from its own background thread
(`start()`) or from explicit `check(now)` calls (deterministic tests). Every call into the target holds one lock, so the
thread and the decision path never interleave.

Faults and what they do (deadlines are PROVISIONAL engineering settings, approved as such; not measured safe-stop guarantees):
  acquisition freeze      no block noted for > acquisition_timeout_s (250 ms)     transient fault -> force disarm
  decoder freeze          no VALID decision for > decision_timeout_s (250 ms)     transient fault -> force disarm
                          (missing and invalid decisions count the same)
  receiver timeout        a sent action not confirmed by the receiver in 100 ms   LATCHED -> force disarm, dispatcher kill
  stop unconfirmed        a sent STOP not confirmed ("stopped") in 100 ms, or a   LATCHED, as above. A missing STOP
                          STOP that could not be dispatched or was rejected       acknowledgement is NEVER proof of stopping
  dispatch failure        the dispatch call raised or the handler failed          LATCHED, as above
  protocol fault          acknowledgement from the wrong receiver, or not         LATCHED, as above
                          matching the command
  non-live decision       a decision not produced under the live acquisition      LATCHED (configuration error)
                          policy (`WindowDecision.acquisition != "live"`)
  interaction error       the target raised while handling a decision            LATCHED
  supervisor error        the supervision thread raised                           LATCHED; the thread stops; this
                                                                                  Supervisor cannot be reset
  kill switch             `kill(why)`                                             LATCHED
Polling period 10 ms (`period_s`).

While a transient fault lasts, decisions are not forwarded (a stale decoder backlog cannot arm anything). The fault clears at
the first valid decision received while blocks are flowing again, but the target stays DISARMED: force_disarm restarts
every timing run, so a NEW deliberate activation (with its preceding quiet period) is required. Decisions decided before the
last fault, or before the last forwarded one, are dropped as stale (host decision time; device time may restart). While LATCHED, decisions are
not forwarded at all, so nothing can arm until a person calls `operator_reset(by)`. No fault ever re-arms anything.

M14a review: single controlled send pathway and receiver acknowledgements.
  - Every command the target or a disarm produces leaves through `_send`, the only call to `dispatch`. With `receiver_id`
    set (a real receiver), every action, continuous start and STOP is registered automatically BEFORE dispatch with a
    unique token "<nonce>:<epoch>:<n>" (never reused) carried on `Command.ack_token`; the handler sends it to the receiver.
  - Two stages are distinguished: the dispatch returning "executed" (or None from a plain callable) means the TRANSPORT
    accepted the command; only `acknowledge(token, receiver_id, outcome)` from the receiver clears the deadline. Outcome
    "stopped" for a STOP; "executed" or "rejected" for an action. Outcomes that mean nothing left the host ("suppressed",
    "would_execute", "refused_*", "state") need no acknowledgement.
  - An acknowledgement for an unknown, already used, expired or previous-epoch token is rejected and clears nothing; one from
    the wrong receiver or not matching the command latches a protocol fault.
  - `stop_status`: PENDING / CONFIRMED / UNCONFIRMED for the most recent STOP; `unconfirmed` keeps every unconfirmed command.
  - `operator_reset` starts a new token epoch: acknowledgements for commands sent before it can never satisfy later ones.
  - `event_sink` (e.g. `SessionRecorder.event`) receives every supervisor event, so faults reach the session event log.

The supervisor proves software behaviour only. It does not demonstrate physical safe-stop timing: receiver-side stop latency
(A6) must still be measured on real hardware. Continuous control (C0) is not enabled; it would need a receiver-enforced
command lease or an independent safe-stop path (docs/m14a/runtime-safety.md).
"""
from __future__ import annotations

import dataclasses
import secrets
import threading
from dataclasses import dataclass
from typing import Callable

from .decision import WindowDecision
from .interaction import Command
from .streams import now_ns

ACK_KINDS = ("action", "start_continuous", "stop")          # commands a real receiver must confirm
NOT_SENT = ("state", "suppressed", "would_execute", "refused_boundary", "refused_unbounded")   # nothing left the host
SEND_FAILED = ("handler_error",)


@dataclass(frozen=True)
class SupervisorConfig:
    acquisition_timeout_s: float = 0.25        # PROVISIONAL: no block received (5 x 50 ms hops)
    decision_timeout_s: float = 0.25           # PROVISIONAL: no valid decision while anything is active
    ack_timeout_s: float = 0.1                 # PROVISIONAL: receiver confirmation deadline (the A6 stop deadline is 100 ms)
    period_s: float = 0.01                     # supervision thread period (10 ms polling)

    def __post_init__(self):
        if min(self.acquisition_timeout_s, self.decision_timeout_s, self.ack_timeout_s, self.period_s) <= 0:
            raise ValueError("supervisor deadlines and period must be positive")


class Supervisor:
    def __init__(self, target, cfg: SupervisorConfig = SupervisorConfig(), dispatch: Callable[[Command], object] | None = None,
                 dispatcher=None, clock: Callable[[], int] = now_ns, receiver_id: str | None = None,
                 event_sink: Callable[..., None] | None = None):
        self.target, self.cfg, self.clock = target, cfg, clock
        self.dispatch = dispatch if dispatch is not None else (dispatcher.dispatch if dispatcher is not None else None)
        self.dispatcher, self.receiver_id, self.event_sink = dispatcher, receiver_id, event_sink
        self.lock = threading.RLock()
        self.state = "OK"                      # OK | FAULT (transient) | LATCHED
        self.fault: str | None = None
        self.log: list[dict] = []
        self.dropped_while_latched = 0
        self.dropped_during_fault = 0
        self.dropped_stale = 0
        self.stop_status: str | None = None    # PENDING | CONFIRMED | UNCONFIRMED (most recent STOP sent to the receiver)
        self.unconfirmed: list[dict] = []      # every command the receiver never confirmed
        t = clock()
        self._last_block = t                   # host ns; supervision starts "fresh" at construction
        self._last_valid = t
        self._last_dev = 0                     # last device time forwarded (device-time estimate for disarm commands)
        self._last_dev_host = t
        self._fault_host = None                # host time of the last fault or reset (older decisions are stale)
        self._last_decided = 0                 # host decision time of the last forwarded decision
        self._acks: dict[str, dict] = {}
        self._nonce, self._epoch, self._n = secrets.token_hex(4), 0, 0
        self._in_enter = False
        self._thread: threading.Thread | None = None
        self._thread_error: str | None = None
        self._stop = threading.Event()

    # ------------------------------------------------------------------ helpers
    @property
    def _manager(self):
        return getattr(self.target, "manager", self.target)

    @property
    def healthy(self) -> bool:
        """False after a supervision-thread error or if a started thread is no longer running."""
        return self._thread_error is None and (self._thread is None or self._thread.is_alive())

    def _active(self) -> bool:
        m = self._manager
        return m.state != "DISARMED" or getattr(m, "_pending", None) is not None

    def _dev_estimate(self, now: int) -> int:
        return int(self._last_dev + max(0, now - self._last_dev_host))

    def _ev(self, now: int, event: str, **kw) -> None:
        e = {"t_host_ns": int(now), "event": event, **kw}
        self.log.append(e)
        if self.event_sink is not None:
            try:
                self.event_sink("supervisor", **e)
            except Exception as err:          # noqa: BLE001 - the in-memory log keeps the evidence
                self.log.append({"t_host_ns": int(now), "event": "event_sink_failed", "error": type(err).__name__})

    def _disarm(self, now: int, why: str) -> list[Command]:
        t = self._dev_estimate(now)
        out = self.target.cancel(t, why) if hasattr(self.target, "cancel") else self.target.force_disarm(t, why)
        self._emit(now, out)
        return out

    def _emit(self, now: int, cmds: list[Command]) -> None:
        for c in cmds:
            self._send(now, c)

    def _send(self, now: int, cmd: Command) -> None:
        """The single controlled send pathway (the only call to `dispatch`)."""
        if self.dispatch is None:
            return
        track = self.receiver_id is not None and cmd.kind in ACK_KINDS
        tok = None
        if track:
            self._n += 1
            tok = f"{self._nonce}:{self._epoch}:{self._n}"
            cmd = dataclasses.replace(cmd, ack_token=tok)
            self._acks[tok] = {"receiver_id": self.receiver_id, "kind": cmd.kind, "name": cmd.name, "t_sent": int(now),
                               "transport": None}
            if cmd.kind == "stop":
                self.stop_status = "PENDING"
        try:
            outcome = self.dispatch(cmd)
        except Exception as e:                 # noqa: BLE001 - a failing dispatch is a latched fault, never ignored
            if tok is not None:
                self._acks.pop(tok, None)
            self._ev(now, "dispatch_failed", kind=cmd.kind, name=cmd.name, error=type(e).__name__)
            self._unconfirmed(now, cmd.kind, cmd.name, "dispatch failed")
            self._enter(now, "LATCHED", (f"stop unconfirmed: dispatch failed ({type(e).__name__})" if cmd.kind == "stop"
                                         else f"dispatch failed ({cmd.kind} {cmd.name}: {type(e).__name__})"))
            return
        if tok is None or tok not in self._acks:   # untracked, or already confirmed synchronously inside the handler
            return
        if outcome in NOT_SENT:
            del self._acks[tok]                # nothing left the host: no acknowledgement expected
            if cmd.kind == "stop":
                self.stop_status = None
            return
        if outcome in SEND_FAILED or (outcome == "no_handler" and cmd.kind == "stop"):
            del self._acks[tok]
            self._unconfirmed(now, cmd.kind, cmd.name, f"not delivered ({outcome})")
            self._enter(now, "LATCHED", (f"stop unconfirmed: not delivered ({outcome})" if cmd.kind == "stop"
                                         else f"dispatch failed ({cmd.kind} {cmd.name}: {outcome})"))
            return
        if outcome == "no_handler":            # an action with no route: nothing was sent
            del self._acks[tok]
            return
        self._acks[tok]["transport"] = "accepted"
        self._ev(now, "transport_accepted", kind=cmd.kind, name=cmd.name, token=tok)

    def _unconfirmed(self, now: int, kind: str, name: str, why: str) -> None:
        self.unconfirmed.append({"t_host_ns": int(now), "kind": kind, "name": name, "why": why})
        if kind == "stop":
            self.stop_status = "UNCONFIRMED"

    def _enter(self, now: int, state: str, why: str) -> list[Command]:
        """Enter FAULT or LATCHED: log once per episode and force a disarm in every state (restarts all timing runs)."""
        if self.state == "LATCHED" or (self.state == state and self.fault == why):
            return []
        self.state, self.fault, self._fault_host = state, why, int(now)
        self._ev(now, "fault" if state == "FAULT" else "latched", why=why)
        out: list[Command] = []
        if not self._in_enter:                 # a failure while already disarming must not recurse into another disarm
            self._in_enter = True
            try:
                out = self._disarm(now, why)
            finally:
                self._in_enter = False
        if self.state == "LATCHED" and self.dispatcher is not None and hasattr(self.dispatcher, "kill"):
            self.dispatcher.kill(self.fault)
        return out

    # ------------------------------------------------------------------ inputs
    def note_block(self, host_ns: int | None = None) -> None:
        """Acquisition heartbeat: call for every block received (from the acquisition thread)."""
        with self.lock:
            self._last_block = self.clock() if host_ns is None else int(host_ns)

    def update(self, d: WindowDecision) -> list[Command]:
        """Forward one decision to the target. Returns the target's commands (also sent through the send pathway)."""
        with self.lock:
            now = self.clock()
            if self.state == "LATCHED" or self._thread_error is not None:
                self.dropped_while_latched += 1
                return []
            if getattr(d, "acquisition", None) != "live":
                self._enter(now, "LATCHED", f"decision not produced under the live acquisition policy "
                                            f"(acquisition={getattr(d, 'acquisition', None)!r})")
                self.dropped_while_latched += 1
                return []
            t_dec = int(d.t_decided_host_ns)
            if (self._fault_host is not None and t_dec < self._fault_host) or t_dec < self._last_decided:
                self.dropped_stale += 1               # decided before the last fault, or before one already forwarded (host
                return []                             # clock: device time may restart after a device reconnect)
            self._last_decided = t_dec
            self._last_dev, self._last_dev_host = int(d.t_window_end_device_ns), now
            valid = getattr(d, "valid", True) is not False
            if valid:
                self._last_valid = now
            if self.state == "FAULT":
                if not (valid and now - self._last_block <= self.cfg.acquisition_timeout_s * 1e9):
                    self.dropped_during_fault += 1         # e.g. a stale decoder backlog while acquisition is still frozen
                    return []
                self._ev(now, "recovered", after=self.fault)
                self.state, self.fault = "OK", None
            try:
                out = self.target.update(d)
            except Exception as e:                 # noqa: BLE001 - fail closed
                self._ev(now, "interaction_error", error=type(e).__name__)
                self._enter(now, "LATCHED", f"interaction error ({type(e).__name__})")
                return []
            self._emit(now, out)
            return out

    def acknowledge(self, token: str, receiver_id: str, outcome: str, host_ns: int | None = None) -> bool:
        """Receiver confirmation of a command sent through the send pathway. Returns True only when it confirms an
        outstanding command of this epoch. A late, repeated, unknown or previous-epoch acknowledgement clears nothing."""
        with self.lock:
            now = self.clock() if host_ns is None else int(host_ns)
            a = self._acks.get(token)
            if a is None:
                self._ev(now, "ack_rejected", token=str(token), receiver_id=str(receiver_id), outcome=str(outcome),
                         why="unknown, expired, already acknowledged or from a previous epoch")
                return False
            del self._acks[token]
            if receiver_id != a["receiver_id"]:
                self._unconfirmed(now, a["kind"], a["name"], f"acknowledged by wrong receiver {receiver_id!r}")
                self._enter(now, "LATCHED", f"acknowledgement from the wrong receiver ({receiver_id!r}, expected {a['receiver_id']!r})")
                return False
            expected = ("stopped",) if a["kind"] == "stop" else ("executed", "rejected")
            if outcome not in expected:
                self._unconfirmed(now, a["kind"], a["name"], f"acknowledgement {outcome!r}")
                why = (f"stop unconfirmed: receiver answered {outcome!r}" if a["kind"] == "stop"
                       else f"acknowledgement does not match the command ({a['kind']} {a['name']}: {outcome!r})")
                self._enter(now, "LATCHED", why)
                return False
            self._ev(now, "receiver_ack", kind=a["kind"], name=a["name"], outcome=outcome, token=token,
                     latency_s=(now - a["t_sent"]) / 1e9, transport=a["transport"])
            if a["kind"] == "stop":
                self.stop_status = "CONFIRMED"
            return True

    def kill(self, why: str = "kill switch") -> list[Command]:
        with self.lock:
            return self._enter(self.clock(), "LATCHED", why)

    def operator_reset(self, by: str) -> None:
        """Clear a LATCHED fault. A person must call this; the target stays DISARMED and needs a new deliberate activation.
        Outstanding acknowledgements are recorded as unconfirmed and a new token epoch starts."""
        if not by:
            raise ValueError("operator_reset needs the name of the person resetting")
        with self.lock:
            if self._thread_error is not None:
                raise RuntimeError(f"the supervision thread failed ({self._thread_error}); build a new Supervisor")
            now = self.clock()
            for a in self._acks.values():
                self._unconfirmed(now, a["kind"], a["name"], "outstanding at operator reset")
            self._ev(now, "operator_reset", by=by, cleared=self.fault, stop_status=self.stop_status)
            self._acks.clear()
            self._epoch += 1
            self.state, self.fault = "OK", None
            self._last_block = self._last_valid = now
            self._fault_host = now

    # ------------------------------------------------------------------ supervision
    def check(self, now: int | None = None) -> list[Command]:
        """Evaluate all deadlines at host time `now`. Safe to call from any thread."""
        with self.lock:
            now = self.clock() if now is None else int(now)
            out: list[Command] = []
            for tok, a in list(self._acks.items()):
                if now - a["t_sent"] > self.cfg.ack_timeout_s * 1e9:
                    del self._acks[tok]
                    ms = self.cfg.ack_timeout_s * 1e3
                    if a["kind"] == "stop":
                        why = f"stop unconfirmed: no receiver acknowledgement within {ms:g} ms (stop {a['name']})"
                    else:
                        why = f"receiver timeout: no acknowledgement within {ms:g} ms ({a['kind']} {a['name']})"
                    self._unconfirmed(now, a["kind"], a["name"], why)
                    self._ev(now, "unconfirmed", kind=a["kind"], name=a["name"], token=tok, transport=a["transport"])
                    out += self._enter(now, "LATCHED", why)
            if self.state == "LATCHED":
                return out
            if now - self._last_block > self.cfg.acquisition_timeout_s * 1e9:
                return self._enter(now, "FAULT", "acquisition freeze")
            if self._active() and now - self._last_valid > self.cfg.decision_timeout_s * 1e9:
                return self._enter(now, "FAULT", "decoder freeze or no valid decisions")
            return out

    def start(self) -> None:
        """Run `check()` every period_s on a daemon thread (host monotonic clock). If `check` raises, the supervisor latches,
        records the error and the thread stops: a new Supervisor is needed (no silent continuation, no automatic restart)."""
        if self._thread is not None:
            return
        self._stop.clear()

        def run():
            while not self._stop.wait(self.cfg.period_s):
                try:
                    self.check()
                except Exception as e:         # noqa: BLE001
                    self._thread_error = f"{type(e).__name__}: {e}"
                    try:
                        self.kill(f"supervisor error ({type(e).__name__})")
                    except Exception:          # noqa: BLE001 - update() refuses decisions after a thread error anyway
                        pass
                    return
        self._thread = threading.Thread(target=run, name="gesture-os-supervisor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
