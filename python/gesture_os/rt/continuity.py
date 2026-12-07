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
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .streams import Block


@dataclass(frozen=True)
class ContinuityPolicy:
    timestamp_tolerance_samples: float = 0.5   # |first sample time - expected| beyond this many sample periods = jump
    require_quality: bool = False              # True: a block without Block.quality is invalid (unknown quality)
    check_finite: bool = True                  # NaN/inf samples make the block invalid
    settle_on_start: bool = False              # True: the stream start is treated like a recovery (filter transient excluded)


LIVE_POLICY = ContinuityPolicy(require_quality=True, settle_on_start=True)


@dataclass
class BlockCheck:
    action: str                                # process | drop | discontinuity | invalid
    faults: list = field(default_factory=list)

    @property
    def fault(self) -> str | None:
        return ",".join(self.faults) if self.faults else None


class ContinuityMonitor:
    def __init__(self, n_channels: int | None = None, policy: ContinuityPolicy = ContinuityPolicy()):
        self.n_channels, self.policy = n_channels, policy
        self.stream: str | None = None
        self.log: list[dict] = []
        self.counts: dict[str, int] = {}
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

    def _record(self, block: Block, chk: BlockCheck) -> BlockCheck:
        for f in chk.faults:
            self.counts[f.split(":", 1)[0]] = self.counts.get(f.split(":", 1)[0], 0) + 1
        if chk.faults:
            self.log.append({"stream": block.stream, "seq": int(block.seq), "t0_device_ns": int(block.t0_device_ns),
                             "host_rx_ns": int(block.host_rx_ns), "action": chk.action, "faults": list(chk.faults)})
        return chk

    def check(self, block: Block) -> BlockCheck:
        p = self.policy
        if self.stream is None:
            self.stream = block.stream
        if block.stream != self.stream:
            return self._record(block, BlockCheck("drop", [f"wrong_stream:{block.stream}"]))
        x = np.asarray(block.samples)
        n = len(x)
        t = block.times_device_ns()
        period = 1e9 / block.rate_hz if block.rate_hz > 0 else None
        tol = p.timestamp_tolerance_samples * period if period else None
        q = None if block.sample_seq is None else np.asarray(block.sample_seq, np.int64)

        # ---- relation to the previous block (duplicates and late blocks are dropped before anything else)
        relation: list[str] = []
        if self._pending_reconnect is not None:
            relation.append(f"reconnect:{self._pending_reconnect}")
            self._pending_reconnect = None
            self._reset_ref()
        elif self._last_seq is not None:
            first_t = int(t[0]) if n else None
            if q is not None and len(q) and self._next_sample_seq is not None:
                if q[0] < self._next_sample_seq:
                    kind = "duplicate_block" if block.seq == self._last_seq else "out_of_order"
                    return self._record(block, BlockCheck("drop", [kind]))
                if q[0] > self._next_sample_seq:
                    relation.append(f"sample_gap:{int(q[0] - self._next_sample_seq)}")
            if block.seq == self._last_seq:
                return self._record(block, BlockCheck("drop", ["duplicate_block"]))
            if block.seq < self._last_seq:
                if first_t is None or self._next_t is None or first_t < self._next_t - (tol or 0):
                    return self._record(block, BlockCheck("drop", ["out_of_order"]))
                relation.append("sequence_restart")
            elif block.seq > self._last_seq + 1:
                relation.append(f"missing_blocks:{int(block.seq - self._last_seq - 1)}")
            if tol is not None and first_t is not None and self._next_t is not None and abs(first_t - self._next_t) > tol:
                relation.append(f"timestamp_jump:{(first_t - self._next_t) / 1e6:+.3f}ms")

        # ---- validity of the block itself
        internal: list[str] = []
        if x.ndim != 2 or (self.n_channels is not None and x.shape[1] != self.n_channels):
            internal.append("shape_mismatch")
        elif p.check_finite and n and not np.all(np.isfinite(np.asarray(x, np.float64))):
            internal.append("non_finite")
        quality = getattr(block, "quality", None)
        if quality is None:
            if p.require_quality:
                internal.append("unknown_quality")
        elif quality.get("valid") is not True:
            internal.append("bad_quality" + (f":{quality.get('reason')}" if quality.get("reason") else ""))
        if q is not None and len(q) > 1 and np.any(np.diff(q) != 1):
            internal.append("sample_gap_in_block")
        if block.t_device_ns is not None and n > 1:
            dt = np.diff(np.asarray(block.t_device_ns, np.int64))
            if np.any(dt <= 0) or (tol is not None and np.any(np.abs(dt - period) > tol)):
                internal.append("timestamp_irregular_in_block")

        # ---- advance the continuity reference past this block (also past an invalid one, so later gaps are still seen)
        self._last_seq = int(block.seq)
        if n:
            self._last_t_first = int(t[0])
            self._next_t = int(t[-1]) + (int(round(period)) if period else 0)
            if q is not None and len(q):
                self._next_sample_seq = int(q[-1]) + 1
        if internal:
            return self._record(block, BlockCheck("invalid", relation + internal))
        if relation:
            return self._record(block, BlockCheck("discontinuity", relation))
        return BlockCheck("process")
