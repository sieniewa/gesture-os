"""M14a review corrections (architect review of PR #20): targeted fault-injection tests, R0.

B  malformed acquisition input fails closed (never an exception, never a valid decision); the live entry point cannot use
   the permissive replay policy; detected faults reach the session event log with evidence source, references, timestamps.
A  the Supervisor's single send pathway: automatic acknowledgement registration, transport accepted vs receiver confirmed,
   receiver/token matching, stale acknowledgements, dispatch failure, supervision-thread failure, STOP unconfirmed.
These are software tests only. They do not demonstrate physical safe-stop timing (receiver-side A6 needs real hardware)."""
import time

import numpy as np
import pytest

from test_m10_layout_safety import G12, meta
from test_m14a_fail_closed import C, FS, Clock, ScheduleDecoder, SupFeed, blocks, c1_policy, copy, live, run

from gesture_os.rt import layout as L
from gesture_os.rt.actions import ActionDispatcher
from gesture_os.rt.bounded import C1Guard
from gesture_os.rt.continuity import LIVE_POLICY, REPLAY_POLICY, ContinuityPolicy
from gesture_os.rt.decision import WindowDecision
from gesture_os.rt.interaction import Command, InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import Montage, Pipeline
from gesture_os.rt.recorder import SessionRecorder, read_session
from gesture_os.rt.streams import Block, StreamInfo
from gesture_os.rt.supervisor import Supervisor, SupervisorConfig

MONO = Montage("mono", [list(range(C))])


def replay_pipe():
    dec = ScheduleDecoder()
    return Pipeline(FS, C, MONO, dec), dec


# ---------------------------------------------------------------------------------------------------- B: malformed input

def _malformed(b):
    t = b.times_device_ns()
    return [
        ("quality not a dict", dict(quality="ok"), "bad_quality:malformed", "adapter_quality"),
        ("quality without valid", dict(quality={"reason": "lead_off"}), "bad_quality:lead_off", "adapter_quality"),
        ("quality valid not True", dict(quality={"valid": "yes"}), "bad_quality", "adapter_quality"),
        ("rate zero", dict(rate_hz=0.0), "rate_invalid", "block_rate"),
        ("rate negative", dict(rate_hz=-FS), "rate_invalid", "block_rate"),
        ("rate NaN", dict(rate_hz=float("nan")), "rate_invalid", "block_rate"),
        ("rate changed", dict(rate_hz=1000.0), "rate_mismatch:1000", "block_rate"),
        ("empty block", dict(samples=np.zeros((0, C))), "empty_block", "samples"),
        ("1-D samples", dict(samples=np.zeros(20)), "shape_mismatch", "samples"),
        ("3-D samples", dict(samples=np.zeros((20, C, 1))), "shape_mismatch", "samples"),
        ("channel count", dict(samples=np.zeros((20, C + 1))), "shape_mismatch", "samples"),
        ("non-numeric samples", dict(samples=np.full((20, C), "x", dtype=object)), "non_numeric", "samples"),
        ("sample_seq too short", dict(sample_seq=np.arange(19)), "sample_seq_malformed", "sample_seq"),
        ("sample_seq 2-D", dict(sample_seq=np.zeros((20, 1), np.int64)), "sample_seq_malformed", "sample_seq"),
        ("sample_seq fractional", dict(sample_seq=np.arange(20) + 0.5), "sample_seq_malformed", "sample_seq"),
        ("timestamps too short", dict(t_device_ns=t[:-1]), "timestamps_malformed", "device_timestamps"),
        ("timestamps NaN", dict(t_device_ns=np.full(20, np.nan)), "timestamps_malformed", "device_timestamps"),
        ("timestamps disagree with t0", dict(t_device_ns=t + 1_000_000), "timestamps_malformed", "device_timestamps"),
        ("t0 not an integer", dict(t0_device_ns="soon"), "timestamps_malformed", "device_timestamps"),
        ("block seq not an integer", dict(seq=None), "block_seq_malformed", "block_seq"),
    ]


@pytest.mark.parametrize("case", range(20))
def test_malformed_block_fails_closed_without_exception_or_valid_decision(case):
    bl = blocks()
    name, kw, fault, source = _malformed(bl[40])[case]
    p, dec = replay_pipe()
    out = run(p, bl[:40] + [copy(bl[40], **kw)] + bl[41:])            # never raises
    entry = [e for e in p.faults if fault in e["faults"]]
    assert entry, (name, p.faults)
    e = entry[0]
    assert e["action"] == "invalid" and {"fault": fault, "source": source} in e["evidence"], name
    # no valid decision until the recovery interval after the next clean block; the decoder never saw the bad block
    first_valid = min(d.t_window_end_device_ns for d in out if d.valid and d.t_window_end_device_ns >= bl[40].t0_device_ns)
    assert first_valid >= bl[41].t0_device_ns + p.recovery_s * 1e9 - 1e9 / FS, name
    assert all(not (bl[40].t0_device_ns <= t < bl[41].t0_device_ns + p.recovery_s * 1e9 - 1e9 / FS) for t in dec.calls), name
    assert all(d.acquisition == "replay" for d in out)


def test_unreliable_block_counter_never_yields_a_valid_decision_and_true_duplicates_are_still_dropped():
    bl = [copy(b, seq=0) for b in blocks(1.0)]                            # an adapter that never sets Block.seq
    p, dec = replay_pipe()
    out = run(p, bl)
    assert not [d for d in out if d.valid and d.t_window_end_device_ns >= bl[1].t0_device_ns]
    stalled = [e for e in p.faults if "block_seq_stalled" in e["faults"]]
    assert len(stalled) == len(bl) - 1 and all(e["action"] == "invalid" for e in stalled)
    assert all(t < bl[1].t0_device_ns for t in dec.calls)               # only the first block could ever be analysed
    p2, _ = replay_pipe()
    good = blocks(1.0)
    run(p2, good[:10] + [good[9]] + good[10:])                          # same seq, same timestamps = duplicate
    assert [e["faults"] for e in p2.faults] == [["duplicate_block"]]


def test_live_entry_point_cannot_use_the_replay_policy():
    sink = []
    with pytest.raises(ValueError, match="event sink"):
        Pipeline(FS, C, MONO, ScheduleDecoder(), live=True)
    for weak in (REPLAY_POLICY, ContinuityPolicy(require_quality=True), ContinuityPolicy(settle_on_start=True)):
        with pytest.raises(ValueError, match="LIVE_POLICY"):
            Pipeline(FS, C, MONO, ScheduleDecoder(), live=True, continuity=weak, events=lambda k, **f: sink.append(f))
    for bad_rate in (0, -1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            Pipeline(bad_rate, C, MONO, ScheduleDecoder())
    p = Pipeline(FS, C, MONO, ScheduleDecoder(), live=True, events=lambda k, **f: sink.append((k, f)))
    assert p.monitor.policy == LIVE_POLICY and p.acquisition == "live"
    out = run(p, blocks(0.5))                                            # replay blocks carry no quality record
    assert out and all(not d.valid for d in out) and all(d.acquisition == "live" for d in out)
    assert sink and all(k == "acquisition_fault" and "unknown_quality" in f["faults"] for k, f in sink)
    ok = [copy(b, quality={"valid": True}) for b in blocks(1.0)]
    out = Pipeline(FS, C, MONO, ScheduleDecoder(), live=True, events=lambda k, **f: None).process
    decs = [d for b in ok for d in out(b)]
    assert [d for d in decs if d.valid] and all(d.acquisition == "live" for d in decs)
    # the live interaction entry point refuses decisions produced under the replay policy (configuration error)
    clk = Clock()
    sup = Supervisor(C1Guard(c1_policy()), clock=clk)
    rp, _ = replay_pipe()
    replay_dec = next(d for b in blocks(0.5) for d in rp.process(b))
    assert sup.update(replay_dec) == [] and sup.state == "LATCHED" and "live acquisition policy" in sup.fault
    assert Supervisor(C1Guard(c1_policy()), clock=clk).update(WindowDecision("rest", 0.9, 1, 1, {})) == []


def test_recovery_interval_is_recomputed_for_each_configuration():
    p2k = Pipeline(2000.0, C, MONO, None)
    assert p2k.filter.settle_samples == 207 and abs(p2k.recovery_s - (207 + 400) / 2000.0) < 1e-12   # 0.3035 s ~ 304 ms
    p1k = Pipeline(1000.0, C, MONO, None)
    p_short = Pipeline(2000.0, C, MONO, None, win_s=0.1)
    assert abs(p1k.recovery_s - (p1k.filter.settle_samples + 200) / 1000.0) < 1e-12 and p1k.recovery_s != p2k.recovery_s
    assert abs(p_short.recovery_s - (207 + 200) / 2000.0) < 1e-12


def test_faults_reach_the_session_event_log_with_evidence_and_unrecordable_blocks_are_logged(tmp_path):
    names = L.electrodes(G12)
    info = [StreamInfo("emg", "emg", 12, 2000.0, "uV", tuple(names), dtype="int32", scale_to_units=0.02235)]
    rec = SessionRecorder(tmp_path / "s", meta(), info)
    p = Pipeline(2000.0, 12, Montage("mono", [list(range(12))]), ScheduleDecoder(), live=True, events=rec.event)
    sup = Supervisor(C1Guard(c1_policy()), clock=Clock(), event_sink=rec.event)
    raw = np.random.default_rng(3).integers(-2**20, 2**20, size=(2000, 12))
    bl = [Block("emg", raw[i:i + 20], i * 500_000, 2000.0, 10 + k, seq=k, sample_seq=np.arange(i, i + 20), quality={"valid": True})
          for k, i in enumerate(range(0, 2000, 20))]
    bl[30] = copy(bl[30], quality={"valid": False, "reason": "lead_off", "channel": "E3"})
    bad = copy(bl[61], sample_seq=np.arange(5))                          # malformed counters: cannot be stored
    stream = bl[:50] + bl[51:61] + [bad] + bl[62:]                       # block 50 lost upstream
    written = [rec.write_or_log(b) for b in stream]
    decs = [d for b in stream for d in p.process(b)]
    sup.kill("experimenter kill switch")
    rec.close()
    s = read_session(tmp_path / "s")
    ev = s["events"]
    faults = [e for e in ev if e["kind"] == "acquisition_fault"]
    by_seq = {e["seq"]: e for e in faults}
    assert by_seq[30]["evidence"] == [{"fault": "bad_quality:lead_off", "source": "adapter_quality"}]
    assert by_seq[30]["quality"] == {"valid": False, "reason": "lead_off", "channel": "E3"}       # the adapter's own record
    assert by_seq[51]["faults"] == ["sample_gap:20", "missing_blocks:1", "timestamp_jump:+10.000ms"]   # three independent sources
    assert [x["source"] for x in by_seq[51]["evidence"]] == ["sample_seq", "block_seq", "device_timestamps"]
    assert by_seq[51]["expected_seq"] == 50                             # block 50 was the one lost
    assert by_seq[51]["expected_sample_seq"] == 1000 and by_seq[51]["sample_seq_first"] == 1020
    assert by_seq[51]["t_first_device_ns"] == 1020 * 500_000 and by_seq[51]["host_rx_ns"] == 10 + 51
    assert "sample_seq_malformed" in by_seq[61]["faults"]
    unrec = [e for e in ev if e["kind"] == "unrecordable_block"]
    assert written.count(False) == 1 and unrec[0]["seq"] == "61" and "sample_seq" in unrec[0]["reason"]
    assert [e["event"] for e in ev if e["kind"] == "supervisor"] == ["latched"]
    # raw evidence: every storable block is recorded exactly, including the bad-quality one
    assert len(s["streams"]["emg"]["x"]) == 20 * (len(stream) - 1) and np.array_equal(s["streams"]["emg"]["x"][600:620], raw[600:620])
    assert not [d for d in decs if d.valid and bl[30].t0_device_ns <= d.t_window_end_device_ns < bl[31].t0_device_ns + 0.3e9]


# ------------------------------------------------------------------------------------- A: send pathway and acknowledgements

class Rx:
    """A scripted transport: records what leaves the host and returns a dispatch outcome."""

    def __init__(self, outcome="executed", raise_for=()):
        self.cmds, self.outcome, self.raise_for = [], outcome, raise_for

    def __call__(self, c):
        if c.kind in self.raise_for:
            raise RuntimeError("transport down")
        self.cmds.append(c)
        return self.outcome if c.kind != "state" else "state"


def engaged(rx, receiver_id="rx-1"):
    m = InteractionManager(InteractionConfig(activation_label="open", clutch_label="grip"))
    clk = Clock()
    sup = Supervisor(m, SupervisorConfig(), dispatch=rx, clock=clk, receiver_id=receiver_id)
    s = SupFeed(sup, clk).feed("rest", 2).feed("open", 10).feed("rest", 20).feed("grip", 4)
    return sup, clk, s, m


def test_every_receiver_command_is_registered_by_the_single_send_pathway():
    assert not hasattr(Supervisor, "sent")                               # no manual registration path any more
    rx = Rx()
    sup, clk, s, m = engaged(rx)
    start = [c for c in rx.cmds if c.kind == "start_continuous"][0]
    assert start.ack_token and start.ack_token.count(":") == 2
    assert any(e["event"] == "transport_accepted" and e["token"] == start.ack_token for e in sup.log)
    assert sup.acknowledge(start.ack_token, "rx-1", "executed")
    s.feed("rest", 1)
    stop = [c for c in rx.cmds if c.kind == "stop"][0]
    assert stop.ack_token != start.ack_token and sup.stop_status == "PENDING"
    assert sup.acknowledge(stop.ack_token, "rx-1", "stopped") and sup.stop_status == "CONFIRMED"
    clk.advance(0.5); sup.note_block(); sup.check()
    assert sup.state != "LATCHED"


def test_transport_acceptance_alone_never_counts_as_receiver_confirmation():
    rx = Rx()
    sup, clk, s, m = engaged(rx)
    start = [c for c in rx.cmds if c.kind == "start_continuous"][0]
    assert sup.acknowledge(start.ack_token, "rx-1", "executed")
    s.feed("rest", 1)                                                    # STOP accepted by the transport, never confirmed
    clk.advance(0.11); sup.note_block(); sup.check()
    assert sup.state == "LATCHED" and sup.fault.startswith("stop unconfirmed: no receiver acknowledgement")
    assert sup.stop_status == "UNCONFIRMED" and sup.unconfirmed[-1]["kind"] == "stop"


def test_nothing_sent_means_no_acknowledgement_expected():
    pol = c1_policy()
    disp = ActionDispatcher("dry_run", feedback=None, c1_policy=pol, interaction_config=pol.interaction_config())
    clk = Clock()
    sup = Supervisor(C1Guard(pol), dispatcher=disp, clock=clk, receiver_id="rx-1")
    s = SupFeed(sup, clk).activate().feed("fist", 4).feed("rest", 2)
    assert [e for e in disp.log if e.get("outcome") == "would_execute"]
    clk.advance(0.2); sup.note_block(); sup.check()
    assert sup.state == "OK" and not sup._acks and not sup.unconfirmed


def test_wrong_receiver_mismatched_repeated_unknown_and_previous_epoch_acknowledgements():
    rx = Rx()
    sup, clk, s, m = engaged(rx)
    start = [c for c in rx.cmds if c.kind == "start_continuous"][0]
    assert sup.acknowledge(start.ack_token, "rx-2", "executed") is False
    assert sup.state == "LATCHED" and "wrong receiver" in sup.fault
    rx2 = Rx()
    sup2, _, _, _ = engaged(rx2)
    start2 = [c for c in rx2.cmds if c.kind == "start_continuous"][0]
    assert sup2.acknowledge(start2.ack_token, "rx-1", "stopped") is False and "does not match" in sup2.fault
    # repeated and unknown tokens are rejected and clear nothing
    clk3, sent3 = Clock(), Rx()
    sup3 = Supervisor(C1Guard(c1_policy()), dispatch=sent3, clock=clk3, receiver_id="rx-1")
    f3 = SupFeed(sup3, clk3).activate().feed("fist", 4).feed("rest", 2)
    a1 = [c for c in sent3.cmds if c.kind == "action"][0]
    assert sup3.acknowledge(a1.ack_token, "rx-1", "executed") and not sup3.acknowledge(a1.ack_token, "rx-1", "executed")
    assert not sup3.acknowledge("forged:0:1", "rx-1", "executed") and sup3.state == "OK"
    assert [e["event"] for e in sup3.log].count("ack_rejected") == 2
    # an acknowledgement from before an operator reset can never satisfy a later command
    f3.activate().feed("fist", 4).feed("rest", 2)
    a2 = [c for c in sent3.cmds if c.kind == "action"][1]
    clk3.advance(0.2); sup3.note_block(); sup3.check()
    assert sup3.state == "LATCHED" and sup3.fault.startswith("receiver timeout")
    sup3.operator_reset("experimenter A")
    f3.activate().feed("fist", 4).feed("rest", 2)
    a3 = [c for c in sent3.cmds if c.kind == "action"][2]
    assert a2.ack_token.split(":")[1] != a3.ack_token.split(":")[1]     # new epoch
    assert sup3.acknowledge(a2.ack_token, "rx-1", "executed") is False
    clk3.advance(0.2); sup3.note_block(); sup3.check()
    assert sup3.state == "LATCHED"                                       # a3 was never confirmed


def test_dispatch_failure_and_undeliverable_stop_latch_as_stop_unconfirmed():
    rx = Rx(raise_for=("stop",))
    sup, clk, s, m = engaged(rx)
    start = [c for c in rx.cmds if c.kind == "start_continuous"][0]
    assert sup.acknowledge(start.ack_token, "rx-1", "executed")
    s.feed("rest", 1)                                                    # the STOP cannot be handed to the transport
    assert sup.state == "LATCHED" and sup.fault == "stop unconfirmed: dispatch failed (RuntimeError)"
    assert sup.stop_status == "UNCONFIRMED" and m.state == "DISARMED"
    sup2, _, s2, _ = engaged(Rx(outcome="handler_error"))
    assert sup2.state == "LATCHED" and sup2.fault.startswith("dispatch failed (start_continuous")
    rx3 = Rx()
    sup3, _, s3, _ = engaged(rx3)
    assert sup3.acknowledge([c for c in rx3.cmds if c.kind == "start_continuous"][0].ack_token, "rx-1", "executed")
    rx3.outcome = "no_handler"
    s3.feed("rest", 1)
    assert sup3.state == "LATCHED" and sup3.fault == "stop unconfirmed: not delivered (no_handler)"


def test_supervision_thread_error_latches_and_cannot_be_reset():
    sup = Supervisor(C1Guard(c1_policy()), SupervisorConfig(period_s=0.002))

    def boom(now=None):
        raise ZeroDivisionError("bug")
    sup.check = boom
    sup.start()
    deadline = time.monotonic() + 5.0
    while sup.healthy and time.monotonic() < deadline:
        time.sleep(0.002)
    sup.stop()
    assert not sup.healthy and sup.state == "LATCHED" and sup.fault == "supervisor error (ZeroDivisionError)"
    with pytest.raises(RuntimeError, match="new Supervisor"):
        sup.operator_reset("experimenter A")
    assert sup.update(live("hand_open", 10**9, time.perf_counter_ns())) == []


def test_interaction_error_latches_and_stale_or_reordered_decisions_are_dropped():
    class Broken:
        state, _pending = "DISARMED", None

        def update(self, d):
            raise KeyError("bug")

        def force_disarm(self, t, why):
            return []
    clk = Clock()
    sup = Supervisor(Broken(), clock=clk)
    assert sup.update(live("rest", 1, clk())) == [] and sup.state == "LATCHED" and sup.fault == "interaction error (KeyError)"
    clk2 = Clock()
    sup2 = Supervisor(C1Guard(c1_policy()), clock=clk2)
    SupFeed(sup2, clk2).activate()
    old = live("hand_open", 10**10, clk2() - 1)                          # decided before one already forwarded
    sup2.update(old)
    assert sup2.dropped_stale == 1
    clk2.advance(0.5); sup2.check()                                     # acquisition fault at host time T
    backlog = live("hand_open", 10**10, clk2() - 10)                     # decided before T, delivered after it
    clk2.advance(0.05); sup2.note_block()
    sup2.update(backlog)
    assert sup2.dropped_stale == 2 and sup2.state == "FAULT"


def test_dispatcher_reports_outcomes_for_the_send_pathway():
    cmd = Command("action", "scroll_down", 0, 0, "fist", 0.9, {"bounded": True, "magnitude": 3, "unit": "lines"})
    assert ActionDispatcher("disabled", feedback=None).dispatch(cmd) == "suppressed"
    assert ActionDispatcher("dry_run", feedback=None).dispatch(cmd) == "would_execute"
    assert ActionDispatcher("dry_run", feedback=None).dispatch(Command("state", "ARMED", 0, 0)) == "state"
    unb = Command("action", "volume_up", 0, 0, "x", 0.9)
    assert ActionDispatcher("dry_run", feedback=None, require_bounded=True).dispatch(unb) == "refused_unbounded"
