"""M14a audit findings A and B: invalid acquisition fails closed; supervision works without incoming decisions.

R0 software fault-injection tests on synthetic block streams and scripted decision streams. They show software behaviour
only: nothing here measures sensing quality or physical safe-stop timing (receiver-side A6 must be measured on hardware)."""
import threading
import time

import numpy as np
import pytest

from gesture_os.rt.bounded import BoundedStep, C1Guard, C1Policy
from gesture_os.rt.continuity import LIVE_POLICY, ContinuityMonitor, ContinuityPolicy
from gesture_os.rt.decision import WindowDecision
from gesture_os.rt.interaction import InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import Montage, Pipeline
from gesture_os.rt.sources import ReplaySource
from gesture_os.rt.streams import Block
from gesture_os.rt.supervisor import Supervisor, SupervisorConfig

FS, C = 2000.0, 4
HOP = 50_000_000


class ScheduleDecoder:
    """Deterministic stand-in decoder: label by window end time; records every window it is asked to classify."""

    def __init__(self, schedule=lambda t_s: "rest"):
        self.schedule, self.calls = schedule, []

    def decide(self, w, t_end_ns):
        assert np.all(np.isfinite(w)), "a non-finite window reached the decoder"
        self.calls.append(t_end_ns)
        return WindowDecision(self.schedule(t_end_ns / 1e9), 0.95, t_end_ns, 0, {})


def blocks(seconds=2.0, seed=0):
    x = np.random.default_rng(seed).normal(size=(int(seconds * FS), C))
    return list(ReplaySource(x, FS, block_ms=10.0).blocks())


def pipe(policy=None, schedule=lambda t: "rest"):
    dec = ScheduleDecoder(schedule)
    return Pipeline(FS, C, Montage("mono", [list(range(C))]), dec, continuity=policy), dec


def run(p, bl):
    return [d for b in bl for d in p.process(b)]


def copy(b, **kw):
    f = dict(stream=b.stream, samples=b.samples, t0_device_ns=b.t0_device_ns, rate_hz=b.rate_hz, host_rx_ns=b.host_rx_ns,
             t_device_ns=b.t_device_ns, seq=b.seq, sample_seq=b.sample_seq, quality=b.quality)
    f.update(kw)
    return Block(**f)


def valid_after(decs, t_ns):
    return [d for d in decs if d.valid and d.t_window_end_device_ns > t_ns]


# ---------------------------------------------------------------------------------------------------------------- A


def test_clean_stream_is_unchanged_and_recovery_interval_documented():
    p, dec = pipe()
    out = run(p, blocks())
    assert out and all(d.valid for d in out) and not p.faults
    assert len(dec.calls) == len(out)                     # every window reached the decoder exactly as before M14a
    assert abs(p.recovery_s - 0.3035) < 1e-9              # 207 settle samples + 400 window samples at 2 kHz
    assert p.filter.settle_samples == 207


def test_missing_block_resets_state_and_invalidates_windows_spanning_the_gap():
    bl = blocks()
    gap_t = bl[50].t0_device_ns
    p, dec = pipe()
    out = run(p, bl[:50] + bl[51:])
    # block counter and timestamps both show the gap (independent evidence, both reported)
    assert p.faults[0]["action"] == "discontinuity" and p.faults[0]["faults"] == ["missing_blocks:1", "timestamp_jump:+10.000ms"]
    first_after = bl[51].t0_device_ns
    inv = [d for d in out if not d.valid]
    assert inv and inv[0].fault.startswith("missing_blocks:1") and inv[0].label is None and inv[0].confidence == 0.0
    ok = valid_after(out, gap_t)
    # the first valid window after the gap starts only after the filter settled: it ends >= recovery_s after the gap
    assert ok and ok[0].t_window_end_device_ns - first_after >= p.recovery_s * 1e9 - 1e9 / FS
    assert all(d.fault.startswith("recovering after missing_blocks") for d in inv[1:])
    assert all(t < gap_t or t - first_after >= 0.2e9 for t in dec.calls)   # no decoded window contains samples from both sides


def test_sample_counter_gap_between_blocks_and_inside_a_block():
    bl = blocks(1.0)
    n = len(bl[0].samples)
    with_seq = [copy(b, sample_seq=np.arange(i * n, (i + 1) * n)) for i, b in enumerate(bl)]
    # (1) frames lost between two blocks although the block counter is contiguous
    shifted = with_seq[:30] + [copy(b, sample_seq=b.sample_seq + 7) for b in with_seq[30:]]
    p, _ = pipe()
    run(p, shifted)
    assert p.faults[0]["faults"] == ["sample_gap:7"] and p.faults[0]["action"] == "discontinuity"   # timestamps alone would miss it
    # (2) frames dropped inside one block: the block is invalid and never analysed
    bad = copy(with_seq[30], sample_seq=np.r_[with_seq[30].sample_seq[:5], with_seq[30].sample_seq[5:] + 1])   # one counter skipped
    p2, dec2 = pipe()
    out2 = run(p2, with_seq[:30] + [bad] + with_seq[31:])
    assert p2.faults[0]["action"] == "invalid" and "sample_gap_in_block" in p2.faults[0]["faults"]
    assert any(not d.valid for d in out2)


def test_timestamp_jump_with_contiguous_counters_is_a_discontinuity():
    bl = blocks()
    jumped = bl[:40] + [copy(b, t0_device_ns=b.t0_device_ns + 30_000_000) for b in bl[40:]]
    p, _ = pipe()
    out = run(p, jumped)
    assert p.faults[0]["action"] == "discontinuity" and p.faults[0]["faults"][0].startswith("timestamp_jump:+30.000ms")
    assert any(not d.valid for d in out)


def test_duplicate_block_is_dropped_without_changing_the_output():
    bl = blocks()
    p0, _ = pipe()
    ref = [(d.label, d.t_window_end_device_ns) for d in run(p0, bl)]
    p, _ = pipe()
    out = run(p, bl[:60] + [bl[59]] + bl[60:])
    assert len(p.faults) == 1 and {k: p.faults[0][k] for k in ("seq", "t0_device_ns", "action", "faults")} == \
        {"seq": 59, "t0_device_ns": bl[59].t0_device_ns, "action": "drop", "faults": ["duplicate_block"]}
    assert p.faults[0]["evidence"] == [{"fault": "duplicate_block", "source": "block_seq"}] and p.faults[0]["expected_seq"] == 60
    assert [(d.label, d.t_window_end_device_ns) for d in out] == ref and all(d.valid for d in out)


def test_out_of_order_block_is_dropped_after_the_gap_was_already_handled():
    bl = blocks()
    p, _ = pipe()
    run(p, bl[:50] + [bl[51], bl[50]] + bl[52:])            # block 50 arrives late
    acts = [f["action"] for f in p.faults]
    assert acts[:2] == ["discontinuity", "drop"] and p.faults[1]["faults"] == ["out_of_order"]


def test_reconnect_and_sequence_restart_start_a_new_segment():
    bl = blocks()
    p, _ = pipe()
    out = run(p, bl[:50])
    p.reconnect("adapter reconnected")
    out += run(p, bl[60:])
    assert p.faults[0]["faults"] == ["reconnect:adapter reconnected"]
    assert any(d.fault and d.fault.startswith("reconnect") for d in out)
    # device restarted its block counter while time moved on
    restarted = bl[:50] + [copy(b, seq=i) for i, b in enumerate(bl[70:])]
    p2, _ = pipe()
    run(p2, restarted)
    assert "sequence_restart" in p2.faults[0]["faults"]


def test_bad_unknown_and_non_finite_quality_fail_closed():
    bl = blocks()
    # adapter marks a block bad (lead-off): invalid, decoder never sees it
    p, dec = pipe()
    out = run(p, bl[:40] + [copy(bl[40], quality={"valid": False, "reason": "lead_off"})] + bl[41:])
    assert p.faults[0]["faults"] == ["bad_quality:lead_off"] and p.faults[0]["action"] == "invalid"
    # unknown quality: accepted by the replay default, invalid under the live policy
    p_live, dec_live = pipe(LIVE_POLICY)
    out_live = run(p_live, bl[:20])
    assert out_live and not any(d.valid for d in out_live) and not dec_live.calls
    assert p_live.faults[0]["faults"] == ["unknown_quality"]
    good = [copy(b, quality={"valid": True}) for b in bl]
    p_ok, _ = pipe(LIVE_POLICY)
    out_ok = run(p_ok, good)
    assert any(d.valid for d in out_ok)                     # valid quality + settling -> valid windows
    assert out_ok[0].valid is False and out_ok[0].fault.startswith("recovering after stream start")
    # NaN samples
    nan = bl[30].samples.copy(); nan[3, 1] = np.nan
    p3, _ = pipe()
    out3 = run(p3, bl[:30] + [copy(bl[30], samples=nan)] + bl[31:])   # ScheduleDecoder asserts finite windows
    assert p3.faults[0]["faults"] == ["non_finite"] and any(not d.valid for d in out3)


def test_monitor_accepts_irregular_free_regular_stream_and_flags_irregular_timestamps():
    m = ContinuityMonitor(1, ContinuityPolicy())
    x = np.zeros((4, 1))
    assert m.check(Block("emg", x, 0, FS, 0, t_device_ns=np.arange(4) * 500_000, seq=0)).action == "process"
    chk = m.check(Block("emg", x, 2_000_000, FS, 0, t_device_ns=np.array([2_000_000, 2_500_000, 4_000_000, 4_500_000]), seq=1))
    assert chk.action == "invalid" and "timestamp_irregular_in_block" in chk.faults


# ------------------------------------------------------------------------------------- A -> interaction propagation


def c1_policy(**kw):
    return C1Policy(steps={"fist": BoundedStep("scroll_down", 3)}, **kw)


class Feed:
    def __init__(self, target):
        self.g, self.t, self.out = target, 0, []

    def decision(self, label, conf, valid):
        return WindowDecision(label, conf, self.t, 0, {}) if valid else WindowDecision(None, 0.0, self.t, 0, {}, valid=False, fault="missing_blocks:3")

    def feed(self, label, n, valid=True, conf=0.95):
        for _ in range(n):
            self.t += HOP
            self.out += self.g.update(self.decision(label, conf, valid))
        return self

    def activate(self):
        return self.feed("rest", 12).feed("hand_open", 10).feed("rest", 16)

    def actions(self):
        return [c for c in self.out if c.kind == "action"]


def test_pending_command_is_cancelled_by_an_invalid_window_and_never_completes_after_recovery():
    s = Feed(C1Guard(c1_policy())).activate().feed("fist", 4)          # confirmed -> pending (waits for the release)
    assert s.g.manager._pending is not None
    s.feed(None, 1, valid=False).feed("rest", 20)                      # fault, then a clean release-like rest
    assert not s.actions() and s.g.manager.state == "DISARMED" and s.g.manager._pending is None
    kinds = [e["event"] for e in s.g.log]
    assert "invalid_acquisition" in kinds and "default_deny" in kinds
    s.feed("fist", 4).feed("rest", 2)                                  # no new activation -> nothing
    assert not s.actions()
    s.activate().feed("fist", 4).feed("rest", 2)                       # a NEW deliberate activation works again
    assert len(s.actions()) == 1


def test_activation_hold_and_quiet_period_restart_after_a_fault():
    m = InteractionManager(InteractionConfig(activation_label="open", activation_requires_quiet_s=0.5))
    s = Feed(m).feed("rest", 12).feed("open", 6).feed(None, 1, valid=False).feed("open", 6)
    assert m.state == "DISARMED"                                        # 0.3 s + 0.3 s never adds up across the fault
    s.feed("rest", 12).feed("open", 10)
    assert m.state == "ARMED"
    assert any(e.startswith("invalid:") for _, e in m.events) and any(e == "valid_again" for _, e in m.events)


def test_invalid_window_stops_continuous_control():
    m = InteractionManager(InteractionConfig(activation_label="open", clutch_label="grip"))
    s = Feed(m).feed("rest", 2).feed("open", 10).feed("rest", 20).feed("grip", 4)
    assert m.state == "ENGAGED"
    s.feed(None, 1, valid=False)
    assert m.state == "DISARMED" and [c for c in s.out if c.kind == "stop"]


def test_end_to_end_gap_during_pending_command_through_the_pipeline():
    sched = lambda t: ("hand_open" if 0.7 <= t < 1.25 else "fist" if 2.05 <= t < 2.25 else "rest")
    x = np.random.default_rng(1).normal(size=(int(4.0 * FS), C))
    bl = list(ReplaySource(x, FS, block_ms=10.0).blocks())
    gap = [b for b in bl if not (2.27e9 <= b.t0_device_ns < 2.32e9)]          # blocks lost right after the gesture
    for blocks_in, expect in ((bl, 1), (gap, 0)):
        p, _ = pipe(schedule=sched)
        g = C1Guard(c1_policy())
        acts = [c for b in blocks_in for d in p.process(b) for c in g.update(d) if c.kind == "action"]
        assert len(acts) == expect


# ---------------------------------------------------------------------------------------------------------------- B


class Clock:
    def __init__(self):
        self.t = 0

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += int(s * 1e9)


def supervised(target=None, receiver_id=None, **cfg):
    clk = Clock()
    sent = []
    sup = Supervisor(target or C1Guard(c1_policy()), SupervisorConfig(**cfg), dispatch=sent.append, clock=clk, receiver_id=receiver_id)
    return sup, clk, sent


def live(label, t_dev, t_host, conf=0.95, valid=True):
    """A decision as a live pipeline produces it (acquisition="live", decided on the host clock)."""
    if not valid:
        return WindowDecision(None, 0.0, t_dev, t_host, {}, valid=False, fault="missing_blocks:3", acquisition="live")
    return WindowDecision(label, conf, t_dev, t_host, {}, acquisition="live")


class SupFeed(Feed):
    def __init__(self, sup, clk):
        super().__init__(sup)
        self.clk = clk

    def decision(self, label, conf, valid):
        return live(label, self.t, self.clk(), conf, valid)

    def feed(self, label, n, valid=True, conf=0.95, blocks_alive=True):
        for _ in range(n):
            self.clk.advance(0.05)
            if blocks_alive:
                self.g.note_block()
            super().feed(label, 1, valid, conf)
        return self


def test_acquisition_freeze_disarms_without_any_new_decision():
    sup, clk, sent = supervised()
    s = SupFeed(sup, clk).activate().feed("fist", 4)                   # pending command
    assert sup.target.manager._pending is not None
    clk.advance(0.2); assert sup.check() == []                          # within the deadline: nothing
    clk.advance(0.1); sup.check()                                       # 0.30 s without blocks or decisions
    assert sup.state == "FAULT" and sup.fault == "acquisition freeze"
    assert sup.target.manager.state == "DISARMED" and sup.target.manager._pending is None
    s.feed("rest", 20)                                                  # data resumes: recovered but not re-armed
    assert sup.state == "OK" and not s.actions() and sup.target.manager.state == "DISARMED"
    assert [e["event"] for e in sup.log][:2] == ["fault", "recovered"]


def test_decoder_freeze_and_invalid_decisions_disarm():
    sup, clk, _ = supervised()
    s = SupFeed(sup, clk).activate()
    assert sup.target.manager.state == "ARMED"
    for _ in range(6):                                                  # blocks keep arriving, decisions do not
        clk.advance(0.05); sup.note_block(); sup.check()
    assert sup.fault == "decoder freeze or no valid decisions" and sup.target.manager.state == "DISARMED"
    # only invalid decisions while armed count the same as none
    sup2, clk2, _ = supervised()
    s2 = SupFeed(sup2, clk2).activate()
    s2.feed(None, 1, valid=False)
    assert sup2.target.manager.state == "DISARMED"                    # the manager already disarmed on the first one


def test_stale_backlog_during_acquisition_fault_is_not_forwarded():
    sup, clk, _ = supervised()
    SupFeed(sup, clk).activate()
    clk.advance(0.5); sup.check()
    assert sup.state == "FAULT"
    for _ in range(30):                                                 # decoder flushes a backlog, still no blocks
        clk.advance(0.01)
        sup.update(live("hand_open", 10**10, clk(), 0.99))
    assert sup.dropped_during_fault == 30 and sup.target.manager.state == "DISARMED"


def test_lost_stop_ack_latches_until_operator_reset_and_kills_the_dispatcher():
    class Disp:
        def __init__(self):
            self.cmds, self.killed = [], None

        def dispatch(self, c):
            self.cmds.append(c)

        def kill(self, why):
            self.killed = why
    m = InteractionManager(InteractionConfig(activation_label="open", clutch_label="grip"))
    clk, disp = Clock(), Disp()
    sup = Supervisor(m, SupervisorConfig(), dispatcher=disp, clock=clk, receiver_id="rx-1")
    s = SupFeed(sup, clk).feed("rest", 2).feed("open", 10).feed("rest", 20).feed("grip", 4)
    start = [c for c in disp.cmds if c.kind == "start_continuous"][0]
    assert sup.acknowledge(start.ack_token, "rx-1", "executed")        # the receiver confirms the continuous start
    s.feed("rest", 1)                                                   # clutch released -> STOP, registered automatically
    stop = [c for c in disp.cmds if c.kind == "stop"][0]
    assert stop.ack_token and sup.stop_status == "PENDING"
    clk.advance(0.15); sup.check()
    assert sup.state == "LATCHED" and sup.fault.startswith("stop unconfirmed") and disp.killed
    assert sup.stop_status == "UNCONFIRMED" and sup.unconfirmed[-1]["kind"] == "stop"
    assert sup.acknowledge(stop.ack_token, "rx-1", "stopped") is False  # a late ack does not clear anything
    s.feed("rest", 12).feed("open", 12)                                 # a valid activation is NOT forwarded while latched
    assert m.state == "DISARMED" and sup.dropped_while_latched >= 24
    with pytest.raises(ValueError):
        sup.operator_reset("")
    sup.operator_reset("experimenter A")
    s.feed("rest", 12).feed("open", 10)                                 # after the reset, a new deliberate activation arms
    assert m.state == "ARMED"


def test_receiver_timeout_for_an_action_latches_and_acknowledged_commands_do_not():
    sup, clk, sent = supervised(receiver_id="rx-1")
    s = SupFeed(sup, clk).activate().feed("fist", 4).feed("rest", 2)
    act = [c for c in sent if c.kind == "action"][0]
    clk.advance(0.05)
    assert sup.acknowledge(act.ack_token, "rx-1", "executed") and sup.check() == [] and sup.state == "OK"
    s.activate().feed("fist", 4).feed("rest", 2)                        # a second action, never confirmed
    clk.advance(0.2); sup.check()
    assert sup.state == "LATCHED" and sup.fault.startswith("receiver timeout")


def test_supervisor_thread_disarms_on_the_host_clock_without_decisions():
    sup = Supervisor(C1Guard(c1_policy()), SupervisorConfig(acquisition_timeout_s=0.05, decision_timeout_s=0.05, period_s=0.005))
    t = 0
    def d(label):
        nonlocal t
        t += HOP
        sup.note_block()
        sup.update(WindowDecision(label, 0.95, t, time.perf_counter_ns(), {}, acquisition="live"))
    for lab, n in (("rest", 12), ("hand_open", 10), ("rest", 16), ("fist", 4)):
        for _ in range(n):
            d(lab)
    assert sup.target.manager._pending is not None
    sup.start()
    try:
        deadline = time.monotonic() + 5.0
        while sup.target.manager._pending is not None and time.monotonic() < deadline:
            time.sleep(0.005)
    finally:
        sup.stop()
    assert sup.target.manager._pending is None and sup.target.manager.state == "DISARMED" and sup.state == "FAULT"
    assert isinstance(sup.lock, type(threading.RLock()))


def test_kill_switch_latches_and_no_fault_ever_rearms():
    sup, clk, _ = supervised()
    s = SupFeed(sup, clk).activate()
    sup.kill("experimenter kill switch")
    assert sup.state == "LATCHED" and sup.target.manager.state == "DISARMED"
    s.activate().feed("fist", 4).feed("rest", 2)
    assert not s.actions()
    arms = [c for c in s.out if c.kind == "state" and c.name == "ARMED"]
    assert len(arms) == 1                                               # only the activation before the kill
