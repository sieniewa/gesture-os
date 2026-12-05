"""Fast clutch-release detection and the six-event release-latency record (M11b, architect directive §5).

Why the classifier path is slow: a 200 ms window hopped every 50 ms keeps seeing the clutch EMG after the hand opens. The
label flips only once enough of the window is post-release, so release -> detection = hop phase (0-50 ms) + the windows
still dominated by pre-release data (typically 100-200 ms). A STOP must not wait for that.

`EnvelopeReleaseDetector`: a causal RMS envelope of the band-passed EMG (all channels) over `env_s`, evaluated every `hop_s`.
Release = the envelope stays below a per-session threshold for `n_below` consecutive evaluations while the clutch is engaged.
The threshold is calibrated from the session's own labelled clutch-hold and rest data, which the calibration already
prompts: no extra calibration time. Geometric midpoint between a low quantile of the clutch-hold envelope and a high
quantile of the rest envelope; if they overlap, the detector is NOT separable and stays disabled (M11b: the classifier path
remains; M12 with InteractionConfig.require_release_detector: the session runs without continuous control). It may only STOP: a detector that can stop but never start is fail-safe in direction; its cost is premature
stops (false stops) during a hold, which are counted.

The six release events (what is measurable where):
  1 physical release reference   replay: end of the clutch segment; real system: an independent reference on its own clock
                                 (e.g. a force/contact sensor on a separate battery logger with sync pulses, or >= 120 fps video)
  2 first detectable indication  earliest causal-envelope crossing (short window, single evaluation) at/after event 1
  3 software release detection   classifier: end of the first non-clutch window (+ processing); detector: its detection time
  4 release decision             STOP command emitted by InteractionManager
  5 receiver stop command        dispatcher hand-off (disabled / dry-run in shadow mode)
  6 receiver-confirmed stop      receiver acknowledgement: NOT MEASURABLE in shadow mode (needs a receiver and a reviewed E1b
                                 external-action gate)
The approved <= 100 ms target (A6) runs from event 3/4 (detected release) to event 6.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

RELEASE_EVENTS = ("physical_release", "first_indication", "software_detection", "release_decision", "receiver_stop_command",
                  "receiver_confirmed_stop")


def envelope_series(y: np.ndarray, fs: float, env_s: float, hop_s: float, start: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Causal RMS envelope (mean over channels of the mean square over the last env_s), evaluated every hop_s.
    Returns (exclusive end sample index, envelope). y must already be band-pass filtered (causal)."""
    y = np.asarray(y, float)
    p = (y ** 2).mean(1) if y.ndim == 2 else y ** 2
    c = np.r_[0.0, np.cumsum(p)]
    n, h = max(1, int(round(env_s * fs))), max(1, int(round(hop_s * fs)))
    ends = np.arange(max(n, start + h), len(p) + 1, h)
    return ends, np.sqrt(np.maximum((c[ends] - c[ends - n]) / n, 0.0))


@dataclass
class EnvelopeReleaseDetector:
    fs: float
    env_s: float = 0.05
    hop_s: float = 0.01
    n_below: int = 2
    q_clutch: float = 0.05
    q_rest: float = 0.95
    threshold: float | None = None
    calibration: dict | None = None

    def calibrate(self, clutch_y: list, rest_y: list) -> dict:
        """clutch_y / rest_y: lists of band-passed (n, ch) arrays from the session's calibration prompts."""
        ec = np.concatenate([envelope_series(y, self.fs, self.env_s, self.hop_s)[1] for y in clutch_y])
        er = np.concatenate([envelope_series(y, self.fs, self.env_s, self.hop_s)[1] for y in rest_y])
        lo, hi = float(np.quantile(ec, self.q_clutch)), float(np.quantile(er, self.q_rest))
        sep = lo > hi
        self.threshold = float(np.sqrt(lo * hi)) if sep else None
        self.calibration = {"clutch_q": lo, "rest_q": hi, "separable": bool(sep), "threshold": self.threshold,
                            "margin_db": float(20 * np.log10(lo / hi)) if hi > 0 and lo > 0 else None}
        return self.calibration

    def detections(self, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Offline (replay): (evaluation end sample, release-condition flag) for a whole band-passed stream."""
        ends, env = envelope_series(y, self.fs, self.env_s, self.hop_s)
        if self.threshold is None:
            return ends, np.zeros(len(ends), bool)
        below = env < self.threshold
        run = np.zeros(len(below), int)
        for i, b in enumerate(below):
            run[i] = run[i - 1] + 1 if (b and i) else int(b)
        return ends, run >= self.n_below


class StreamingEnvelope:
    """Real-time form of envelope_series (same evaluation instants: first at max(n, h), then every h samples):
    push band-passed blocks, get (end sample index, envelope) per evaluation."""

    def __init__(self, fs: float, n_ch: int, env_s: float, hop_s: float):
        self.n, self.h = max(1, int(round(env_s * fs))), max(1, int(round(hop_s * fs)))
        self.first = max(self.n, self.h)
        self.buf = np.zeros(self.n)
        self.k = 0                       # samples seen
        self.acc = 0.0

    def push(self, block: np.ndarray) -> list[tuple[int, float]]:
        out = []
        p = (np.asarray(block, float) ** 2).mean(1)
        for v in p:
            i = self.k % self.n
            self.acc += v - self.buf[i]
            self.buf[i] = v
            self.k += 1
            if self.k >= self.first and (self.k - self.first) % self.h == 0:
                out.append((self.k, float(np.sqrt(max(self.acc / self.n, 0.0)))))
        return out
