"""Timestamped sample streams, ring buffers and device->host clock mapping."""
from __future__ import annotations
import time
from dataclasses import dataclass, field
import numpy as np


def now_ns() -> int:
    """Host monotonic clock (ns). Never wall-clock time for latency measurement."""
    return time.perf_counter_ns()


@dataclass(frozen=True)
class StreamInfo:
    name: str                      # e.g. "emg", "imu", "markers", "reference"
    kind: str                      # emg | imu | marker | reference | audio
    n_channels: int
    nominal_rate_hz: float         # 0 for irregular streams (markers)
    units: str                     # e.g. "uV", "m/s^2|rad/s", "label"
    channel_labels: tuple = ()
    clock: str = "device"          # device | host
    dtype: str = "float32"         # float32 | int32 (int32 = raw ADC counts, exact; see scale_to_units)
    scale_to_units: float | None = None   # units per raw count for int32 streams (e.g. uV/count)


@dataclass
class Block:
    """A block of samples from one stream. Device time of sample i = t0_device_ns + i * 1e9 / rate (regular streams), or
    t_device_ns[i] for irregular ones. host_rx_ns = host monotonic time when the block was received."""
    stream: str
    samples: np.ndarray            # (n, C) float32/float64
    t0_device_ns: int
    rate_hz: float
    host_rx_ns: int
    t_device_ns: np.ndarray | None = None
    seq: int = 0                   # block sequence number (gap detection)
    sample_seq: np.ndarray | None = None   # per-sample device sequence counter (e.g. ADC frame index), if the device has one
    quality: dict | None = None            # M14a: adapter signal-quality record {"valid": bool, "reason": ...}; None = unknown

    def times_device_ns(self) -> np.ndarray:
        if self.t_device_ns is not None:
            return np.asarray(self.t_device_ns, np.int64)
        n = len(self.samples)
        return self.t0_device_ns + np.round(np.arange(n) * 1e9 / self.rate_hz).astype(np.int64)


class RingBuffer:
    """Fixed-capacity sample buffer for one regular stream; counts samples and detects sequence gaps."""

    def __init__(self, capacity: int, n_channels: int):
        self.buf = np.zeros((capacity, n_channels), np.float64)
        self.capacity, self.total, self.gaps, self._last_seq = capacity, 0, 0, None

    def push(self, block: Block) -> None:
        if self._last_seq is not None and block.seq != self._last_seq + 1:
            self.gaps += 1
        self._last_seq = block.seq
        x = np.asarray(block.samples, np.float64)
        if len(x) >= self.capacity:
            self.buf[:] = x[-self.capacity:]
        else:
            i = self.total % self.capacity
            first = min(len(x), self.capacity - i)
            self.buf[i:i + first] = x[:first]
            self.buf[:len(x) - first] = x[first:]
        self.total += len(x)

    def last(self, n: int) -> np.ndarray:
        n = min(n, self.total, self.capacity)
        end = self.total % self.capacity
        idx = (np.arange(end - n, end)) % self.capacity
        return self.buf[idx]


@dataclass
class ClockSync:
    """Maps a device clock to the host clock: host = offset + (1 + drift) * device, fitted on (device, host) pairs.
    Pairs come from block receive times; the lower envelope (minimum host - device per window) removes transport delay
    jitter, as in NTP/LSL-style offset estimation. The residual transport delay is reported, not hidden."""
    pairs: list = field(default_factory=list)
    window: int = 50

    def add(self, device_ns: int, host_ns: int) -> None:
        self.pairs.append((int(device_ns), int(host_ns)))

    def fit(self) -> dict:
        if len(self.pairs) < 2:
            raise ValueError("need at least two pairs")
        P = np.array(self.pairs, np.float64)
        d0, h0 = P[0]
        d, h = P[:, 0] - d0, P[:, 1] - h0                      # centred for numerical conditioning
        groups = np.array_split(np.argsort(d), max(2, len(P) // self.window))
        env = np.array([g[np.argmin((h - d)[g])] for g in groups if len(g)])   # lower envelope = least-delayed pairs
        A = np.column_stack([np.ones(len(env)), d[env]])
        (c0, slope), *_ = np.linalg.lstsq(A, h[env], rcond=None)
        resid = h - (c0 + slope * d)
        coef = (h0 + c0 - slope * d0, slope)
        return {"offset_ns": float(coef[0]), "slope": float(coef[1]), "drift_ppm": float((coef[1] - 1) * 1e6),
                "transport_delay_ns_median": float(np.median(resid)), "transport_delay_ns_p95": float(np.percentile(resid, 95)), "n_pairs": len(P)}

    @staticmethod
    def to_host(device_ns, fit: dict):
        return fit["offset_ns"] + fit["slope"] * np.asarray(device_ns, np.float64)
