"""Sample sources: replay of recorded arrays, synthetic signals, and the hardware adapter interface (no hardware here)."""
from __future__ import annotations
from typing import Iterator, Protocol
import numpy as np

from .streams import Block, StreamInfo, now_ns


class Source(Protocol):
    def info(self) -> list[StreamInfo]: ...
    def blocks(self) -> Iterator[Block]: ...


class ReplaySource:
    """Replays an (N, C) array as fixed-size blocks with device timestamps; optional label array (N,) emitted as a marker
    stream at label changes. realtime=False runs as fast as possible (timestamps still advance at the nominal rate)."""

    def __init__(self, x: np.ndarray, rate_hz: float, block_ms: float = 10.0, labels: np.ndarray | None = None,
                 name: str = "emg", units: str = "mV", t0_device_ns: int = 0, realtime: bool = False):
        self.x, self.rate, self.labels, self.name, self.units = np.asarray(x), float(rate_hz), labels, name, units
        self.n = max(1, int(round(block_ms * 1e-3 * self.rate)))
        self.t0, self.realtime = int(t0_device_ns), realtime

    def info(self) -> list[StreamInfo]:
        s = [StreamInfo(self.name, "emg", self.x.shape[1], self.rate, self.units)]
        if self.labels is not None:
            s.append(StreamInfo("markers", "marker", 1, 0.0, "label"))
        return s

    def blocks(self) -> Iterator[Block]:
        import time
        start = now_ns()
        last_label = None
        for seq, i in enumerate(range(0, len(self.x), self.n)):
            t0 = self.t0 + int(round(i * 1e9 / self.rate))
            if self.realtime:
                wait = (start + (t0 - self.t0)) - now_ns()
                if wait > 0:
                    time.sleep(wait / 1e9)
            if self.labels is not None:
                seg = self.labels[i:i + self.n]
                for j, lab in enumerate(seg):
                    if lab != last_label:
                        yield Block("markers", np.array([[lab]], dtype=object), t0 + int(round(j * 1e9 / self.rate)), 0.0, now_ns(),
                                    t_device_ns=np.array([t0 + int(round(j * 1e9 / self.rate))]), seq=seq)
                        last_label = lab
            yield Block(self.name, self.x[i:i + self.n], t0, self.rate, now_ns(), seq=seq)


def synthetic_emg(labels: np.ndarray, rate_hz: float = 2000.0, n_channels: int = 16, seed: int = 0,
                  noise_uv: float = 2.0, activity_uv: float = 50.0) -> np.ndarray:
    """SYNTHETIC multichannel 'EMG-like' signal (provenance.kind = synthetic): band-limited noise whose per-channel amplitude
    depends on the active label. Software testing only; never evidence about sensing performance."""
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(seed)
    classes = sorted(set(int(l) for l in labels))
    gains = {c: (0.0 if c == 0 else 1.0) * rng.uniform(0.2, 1.0, n_channels) for c in classes}
    sos = butter(4, [20, min(450, 0.45 * rate_hz)], btype="bandpass", fs=rate_hz, output="sos")
    carrier = sosfilt(sos, rng.normal(size=(len(labels), n_channels)), axis=0)
    carrier /= carrier.std(0, keepdims=True)
    amp = np.array([gains[int(l)] for l in labels]) * activity_uv
    return carrier * (amp + noise_uv)


class DeviceAdapter(Protocol):
    """Interface every acquisition device adapter implements (vendor SDK, LSL inlet, serial/BLE board).
    Requirements: one monotonic device clock shared by EMG and IMU samples on the device; per-block sequence numbers;
    channel map and units reported in info(); connect()/disconnect() never energise the body (passive recording only)."""
    def connect(self) -> None: ...
    def disconnect(self) -> None: ...
    def info(self) -> list[StreamInfo]: ...
    def blocks(self) -> Iterator[Block]: ...


def lsl_inlet_source(stream_type: str = "EMG"):
    """Optional Lab Streaming Layer inlet (pylsl is not a project dependency; install it on the rig PC)."""
    try:
        import pylsl  # noqa: F401
    except ImportError as e:
        raise RuntimeError("pylsl not installed: `pip install pylsl` on the acquisition PC to use LSL inlets") from e
    raise NotImplementedError("LSL adapter is specified in docs/m9/realtime-architecture.md; implemented when the device is chosen")
