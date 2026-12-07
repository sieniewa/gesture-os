"""Acquisition continuity and validity checks (M14a, audit finding A: invalid acquisition must fail closed).

`ContinuityMonitor.check(block)` classifies every incoming block of ONE regular stream BEFORE it reaches the filter and
windower. Evidence is used in order of strength: per-sample device sequence counters (`Block.sample_seq`), then block
sequence numbers (`Block.seq`), then device timestamps. Nothing is inferred beyond that evidence and nothing is
interpolated: a missing sample stays missing.

Verdicts (`BlockCheck.action`):
  process        continuous with the previous block; samples may be analysed
  drop           duplicate or late (out-of-order) block: not analysed, continuity reference unchanged. The gap it belonged to
                 was already treated as a discontinuity when the later block arrived
  discontinuity  continuity before this block is broken (missing blocks or samples, timestamp jump, sequence restart,
                 explicit reconnect); the block itself is usable. The caller resets filter/window state and the block
                 starts a new segment
  invalid        the block itself is unusable (bad or unknown signal quality, non-finite samples, gaps or irregular
                 timestamps inside the block, channel-count change). The caller resets state and does not analyse it

`Block.quality` (optional dict, M14a): `{"valid": bool, ...}` set by the device adapter (lead-off, saturation, adapter
health). `valid` must be exactly True for the block to count as good. With `ContinuityPolicy(require_quality=True)` (the
policy for live sessions, `LIVE_POLICY`) a block WITHOUT a quality record is invalid (unknown quality fails closed). Replay of
recorded arrays has no quality record, so the default policy accepts it; this keeps every historical replay unchanged.

Raw evidence is never touched: the recorder (`recorder.py`) stores raw blocks independently of this check, and every fault
is returned to the caller for logging. Sequence counters are assumed not to wrap (the PiEEG capture uses 64-bit counters).

M14a review corrections (malformed input fails closed). `check` never raises on a malformed block and never lets one through:
  samples        not 2-D, zero channels, channel count different from the configured (or first) block  -> shape_mismatch
                 non-numeric dtype -> non_numeric; NaN/inf -> non_finite; no samples -> empty_block
  rate           block rate not a finite positive number -> rate_invalid; different from the stream rate -> rate_mismatch
  counters       block `seq` not an integer -> block_seq_malformed; `seq` not advancing while timestamps or sample
                 counters show new data (e.g. an adapter that never sets it) -> block_seq_stalled; `sample_seq` not one
                 integer per sample -> sample_seq_malformed
  timestamps     `t_device_ns` not one finite integer per sample, or inconsistent with `t0_device_ns`, or `t0_device_ns`
                 not an integer -> timestamps_malformed
  quality        `Block.quality` not a dict -> bad_quality:malformed; `valid` not exactly True -> bad_quality
All of these are `invalid`. Every logged fault carries its evidence source (sample_seq, block_seq, device_timestamps,
adapter_quality, samples, block_rate, adapter_reconnect, stream_name), the block and sample references, the observed and
expected timestamps and counters, and for quality faults the adapter's quality record itself (`BlockCheck.entry`), so the
pipeline can write it to the session event log without losing diagnostic evidence.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .streams import Block


@dataclass(frozen=True)
class ContinuityPolicy:
    timestamp_tolerance_samples: float = 0.5   # |first sample time - expected| beyond this many sample periods = jump
    require_quality: bool = False              # True: a block without Block.quality is invalid (unknown quality)
    check_finite: bool = True                  # NaN/inf samples make the block invalid
    settle_on_start: bool = False              # True: the stream start is treated like a recovery (filter transient excluded)

    @property
    def live_strength(self) -> bool:
        """True when the policy has every check a live session needs (unknown quality, non-finite samples, start transient)."""
        return self.require_quality and self.check_finite and self.settle_on_start


REPLAY_POLICY = ContinuityPolicy()             # historical replay of recorded arrays (no quality records); never for live use
LIVE_POLICY = ContinuityPolicy(require_quality=True, settle_on_start=True)


@dataclass
class BlockCheck:
    action: str                                # process | drop | discontinuity | invalid
    faults: list = field(default_factory=list)
    evidence: list = field(default_factory=list)       # evidence source per fault (same order)
    entry: dict | None = None                  # the logged fault record (None when there is no fault)
    t_ref_device_ns: int = 0                   # a trustworthy device time for a decision about this block

    @property
    def fault(self) -> str | None:
        return ",".join(self.faults) if self.faults else None


def _is_int(v) -> bool:
    return isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_))


def _ref(v):
    """JSON-safe reference value: integers stay integers, anything malformed is kept as a short repr (evidence, not data)."""
    if _is_int(v):
        return int(v)
    if v is None:
        return None
    return repr(v)[:120]


def _int_array(v, n: int):
    """One integer per sample (integer dtype, or finite integral floats), else None."""
    try:
        a = np.asarray(v)
    except Exception:                          # noqa: BLE001 - anything unparseable is malformed
        return None
    if a.ndim != 1 or len(a) != n:
        return None
    if a.dtype.kind in "iu":
        return a.astype(np.int64)
    if a.dtype.kind == "f" and np.all(np.isfinite(a)) and np.all(a == np.round(a)):
        return a.astype(np.int64)
    return None


class ContinuityMonitor:
    def __init__(self, n_channels: int | None = None, policy: ContinuityPolicy = REPLAY_POLICY, rate_hz: float | None = None):
        self.n_channels, self.policy, self.rate_hz = n_channels, policy, rate_hz
        self.stream: str | None = None
        self.log: list[dict] = []
        self.counts: dict[str, int] = {}
        self._last_seq = None
        self._reset_ref()
        self._pending_reconnect: str | None = None

    def _reset_ref(self) -> None:
        self._last_seq = None
        self._next_t = None                    # expected device time of the next sample
        self._next_sample_seq = None
        self._last_t_first = None

    def reconnect(self, why: str = "reconnect") -> None:
        """The adapter reconnected (or restarted acquisition): the next block starts a new segment whatever its counters say."""
        self._pending_reconnect = why

    def _finish(self, block, chk: BlockCheck, info: dict) -> BlockCheck:
        for f in chk.faults:
            self.counts[f.split(":", 1)[0]] = self.counts.get(f.split(":", 1)[0], 0) + 1
        if chk.faults:
            e = {"stream": _ref(getattr(block, "stream", None)) if not isinstance(getattr(block, "stream", None), str) else block.stream,
                 "seq": _ref(getattr(block, "seq", None)), "t0_device_ns": _ref(getattr(block, "t0_device_ns", None)),
                 "host_rx_ns": _ref(getattr(block, "host_rx_ns", None)), "action": chk.action, "faults": list(chk.faults),
                 "evidence": [{"fault": f, "source": s} for f, s in zip(chk.faults, chk.evidence)], **info}
            if any(s == "adapter_quality" for s in chk.evidence):
                q = getattr(block, "quality", None)
                e["quality"] = q if isinstance(q, dict) else _ref(q)
            chk.entry = e
            self.log.append(e)
        return chk

    def check(self, block: Block) -> BlockCheck:
        p = self.policy
        exp_seq, exp_t, exp_q = self._last_seq, self._next_t, self._next_sample_seq
        stream = getattr(block, "stream", None)
        if self.stream is None:
            self.stream = stream
        info = {"expected_seq": None if exp_seq is None else exp_seq + 1, "expected_t_device_ns": exp_t, "expected_sample_seq": exp_q}
        if stream != self.stream:
            return self._finish(block, BlockCheck("drop", [f"wrong_stream:{stream}"], ["stream_name"]), info)

        internal, ev_int = [], []

        def bad(f: str, src: str) -> None:
            internal.append(f)
            ev_int.append(src)

        # ---- samples (never raise on malformed input)
        try:
            x = np.asarray(block.samples)
        except Exception:                      # noqa: BLE001
            x = None
        n = 0
        shape_ok = x is not None and x.ndim == 2 and x.shape[1] > 0 and (self.n_channels is None or x.shape[1] == self.n_channels)
        if not shape_ok:
            bad("shape_mismatch", "samples")
            n = int(x.shape[0]) if x is not None and x.ndim >= 1 else 0
        else:
            n = int(x.shape[0])
            if self.n_channels is None:
                self.n_channels = int(x.shape[1])          # lock the channel count to the first block
            if x.dtype.kind not in "iuf":
                bad("non_numeric", "samples")
            elif p.check_finite and n and not np.all(np.isfinite(x)):
                bad("non_finite", "samples")
            if n == 0:
                bad("empty_block", "samples")

        # ---- rate
        rate = getattr(block, "rate_hz", None)
        rate_ok = isinstance(rate, (int, float, np.integer, np.floating)) and not isinstance(rate, (bool, np.bool_)) \
            and math.isfinite(float(rate)) and float(rate) > 0
        if not rate_ok:
            bad("rate_invalid", "block_rate")
        else:
            rate = float(rate)
            if self.rate_hz is None:
                self.rate_hz = rate
            elif abs(rate - self.rate_hz) > 1e-9 * self.rate_hz:
                bad(f"rate_mismatch:{rate:g}", "block_rate")
                rate_ok = False
        period = 1e9 / rate if rate_ok else None
        tol = p.timestamp_tolerance_samples * period if period else None

        # ---- counters and timestamps
        seq = getattr(block, "seq", None)
        seq_ok = _is_int(seq)
        if not seq_ok:
            bad("block_seq_malformed", "block_seq")
        t0 = getattr(block, "t0_device_ns", None)
        t = None
        if getattr(block, "t_device_ns", None) is not None:
            t = _int_array(block.t_device_ns, n) if shape_ok else None
            if t is None or (n and _is_int(t0) and int(t[0]) != int(t0)):
                bad("timestamps_malformed", "device_timestamps")
                t = None
        elif not _is_int(t0):
            bad("timestamps_malformed", "device_timestamps")
        elif period is not None and shape_ok:
            t = int(t0) + np.round(np.arange(n) * period).astype(np.int64)
        q = None
        if getattr(block, "sample_seq", None) is not None:
            q = _int_array(block.sample_seq, n) if shape_ok else None
            if q is None:
                bad("sample_seq_malformed", "sample_seq")

        # ---- quality
        quality = getattr(block, "quality", None)
        if quality is None:
            if p.require_quality:
                bad("unknown_quality", "adapter_quality")
        elif not isinstance(quality, dict):
            bad("bad_quality:malformed", "adapter_quality")
        elif quality.get("valid") is not True:
            bad("bad_quality" + (f":{quality.get('reason')}" if quality.get("reason") else ""), "adapter_quality")

        if q is not None and len(q) > 1 and np.any(np.diff(q) != 1):
            bad("sample_gap_in_block", "sample_seq")
        if getattr(block, "t_device_ns", None) is not None and t is not None and n > 1:
            dt = np.diff(t)
            if np.any(dt <= 0) or (tol is not None and np.any(np.abs(dt - period) > tol)):
                bad("timestamp_irregular_in_block", "device_timestamps")

        first_t = int(t[0]) if t is not None and len(t) else None
        info.update(n_samples=n, t_first_device_ns=first_t, t_last_device_ns=int(t[-1]) if t is not None and len(t) else None,
                    sample_seq_first=int(q[0]) if q is not None and len(q) else None,
                    sample_seq_last=int(q[-1]) if q is not None and len(q) else None)
        t_ref = int(t[-1]) if t is not None and len(t) else (exp_t if exp_t is not None else (int(t0) if _is_int(t0) else 0))

        # ---- relation to the previous block (duplicates and late blocks are dropped before anything else)
        relation, ev_rel = [], []
        if self._pending_reconnect is not None:
            relation.append(f"reconnect:{self._pending_reconnect}")
            ev_rel.append("adapter_reconnect")
            self._pending_reconnect = None
            self._reset_ref()
        elif seq_ok and self._last_seq is not None:
            if q is not None and len(q) and self._next_sample_seq is not None:
                if q[0] < self._next_sample_seq:
                    kind = "duplicate_block" if seq == self._last_seq else "out_of_order"
                    return self._finish(block, BlockCheck("drop", [kind], ["sample_seq"], t_ref_device_ns=t_ref), info)
                if q[0] > self._next_sample_seq:
                    relation.append(f"sample_gap:{int(q[0] - self._next_sample_seq)}")
                    ev_rel.append("sample_seq")
            if seq == self._last_seq:
                new_data = (q is not None and len(q) and self._next_sample_seq is not None) or \
                    (first_t is not None and self._last_t_first is not None and first_t != self._last_t_first)
                if not new_data:
                    return self._finish(block, BlockCheck("drop", ["duplicate_block"], ["block_seq"], t_ref_device_ns=t_ref), info)
                bad("block_seq_stalled", "block_seq")          # the block counter is unreliable: it did not advance
            elif seq < self._last_seq:
                if first_t is None or self._next_t is None or first_t < self._next_t - (tol or 0):
                    return self._finish(block, BlockCheck("drop", ["out_of_order"], ["block_seq"], t_ref_device_ns=t_ref), info)
                relation.append("sequence_restart")
                ev_rel.append("block_seq")
            elif seq > self._last_seq + 1:
                relation.append(f"missing_blocks:{int(seq - self._last_seq - 1)}")
                ev_rel.append("block_seq")
            if tol is not None and first_t is not None and self._next_t is not None and abs(first_t - self._next_t) > tol:
                relation.append(f"timestamp_jump:{(first_t - self._next_t) / 1e6:+.3f}ms")
                ev_rel.append("device_timestamps")

        # ---- advance the continuity reference past this block (also past an invalid one, so later gaps are still seen);
        #      a reference that cannot be trusted is forgotten instead of being guessed
        if seq_ok:
            self._last_seq = int(seq)
        if t is not None and period is not None:
            if len(t):
                self._last_t_first = int(t[0])
                self._next_t = int(t[-1]) + int(round(period))
        else:
            self._next_t = self._last_t_first = None
        if q is not None:
            if len(q):
                self._next_sample_seq = int(q[-1]) + 1
        elif getattr(block, "sample_seq", None) is not None:
            self._next_sample_seq = None
        if internal:
            return self._finish(block, BlockCheck("invalid", relation + internal, ev_rel + ev_int, t_ref_device_ns=t_ref), info)
        if relation:
            return self._finish(block, BlockCheck("discontinuity", relation, ev_rel, t_ref_device_ns=t_ref), info)
        return BlockCheck("process", t_ref_device_ns=t_ref)
