"""Causal streaming signal processing and decoding (block in -> window decisions out).

Every stage is causal: the output for time t depends only on samples up to t. StreamingFilter keeps the IIR state across
blocks and reproduces offline forward filtering exactly. Feature/classifier stages reuse the M8/M9 baseline (TD features +
shrinkage LDA) as a placeholder decoder; E1b will compare decoders under the same interface.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

from .streams import Block, now_ns
from ..sensing.emg_baseline import td_features, ShrinkLDA


class StreamingFilter:
    def __init__(self, rate_hz: float, n_channels: int, lo: float = 20.0, hi: float = 450.0, order: int = 4):
        from scipy.signal import butter
        self.sos = butter(order, [lo, min(hi, 0.45 * rate_hz)], btype="bandpass", fs=rate_hz, output="sos")
        self.zi = np.zeros((self.sos.shape[0], 2, n_channels))          # zero initial state = offline sosfilt from t=0

    def process(self, x: np.ndarray) -> np.ndarray:
        from scipy.signal import sosfilt
        y, self.zi = sosfilt(self.sos, np.asarray(x, float), axis=0, zi=self.zi)
        return y


class Montage:
    """Derive analysis channels from MONOPOLAR inputs: 'mono' (as recorded), 'car' (common average within each ring),
    'bipolar' (ring_a[i] - ring_b[i], longitudinal pairs). rings: list of channel-index lists (equal lengths for bipolar)."""

    def __init__(self, kind: str, rings: list[list[int]]):
        if kind not in ("mono", "car", "bipolar"):
            raise ValueError(kind)
        if kind == "bipolar" and (len(rings) != 2 or len(rings[0]) != len(rings[1])):
            raise ValueError("bipolar needs two rings of equal size")
        self.kind, self.rings = kind, rings

    def apply(self, x: np.ndarray) -> np.ndarray:
        if self.kind == "mono":
            return x[:, sum(self.rings, [])]
        if self.kind == "car":
            return np.concatenate([x[:, r] - x[:, r].mean(1, keepdims=True) for r in self.rings], axis=1)
        return x[:, self.rings[0]] - x[:, self.rings[1]]


class Windower:
    """Emits (window, t_end_device_ns) for every window ending at global sample index win, win+hop, win+2*hop, ..."""

    def __init__(self, win: int, hop: int, n_channels: int):
        self.win, self.hop = win, hop
        self.buf = np.zeros((0, n_channels)); self.t = np.zeros(0, np.int64)
        self.n_total = 0                    # global index of the first sample AFTER the buffer
        self.next_end = win                 # global index (exclusive) of the next window end

    def push(self, x: np.ndarray, t_ns: np.ndarray):
        self.buf = np.concatenate([self.buf, x]); self.t = np.concatenate([self.t, np.asarray(t_ns, np.int64)])
        self.n_total += len(x)
        start = self.n_total - len(self.buf)  # global index of buf[0]
        out = []
        while self.next_end <= self.n_total:
            i = self.next_end - start
            out.append((self.buf[i - self.win:i].copy(), int(self.t[i - 1])))
            self.next_end += self.hop
        keep = self.win                     # samples needed for the next window
        self.buf, self.t = self.buf[-keep:], self.t[-keep:]
        return out


@dataclass
class WindowDecision:
    label: object
    confidence: float
    t_window_end_device_ns: int
    t_decided_host_ns: int
    probabilities: dict


class EmgDecoder:
    def __init__(self, clf: ShrinkLDA):
        self.clf = clf

    @staticmethod
    def train(windows_by_label: dict) -> "EmgDecoder":
        X = np.concatenate([td_features(np.stack(w)) for w in windows_by_label.values()])
        y = np.concatenate([[lab] * len(w) for lab, w in windows_by_label.items()])
        return EmgDecoder(ShrinkLDA().fit(X, y))

    def decide(self, window: np.ndarray, t_end_ns: int) -> WindowDecision:
        d = self.clf.decision(td_features(window[None]))[0]
        p = np.exp(d - d.max()); p /= p.sum()
        i = int(np.argmax(p))
        return WindowDecision(self.clf.classes_[i], float(p[i]), t_end_ns, now_ns(), dict(zip(self.clf.classes_.tolist(), p.tolist())))


class Pipeline:
    """Block -> filtered -> montage -> windows -> decisions. Records host compute time per block."""

    def __init__(self, rate_hz: float, n_in: int, montage: Montage, decoder: EmgDecoder | None, win_s: float = 0.2, hop_s: float = 0.05):
        self.filter = StreamingFilter(rate_hz, n_in)
        self.montage, self.decoder = montage, decoder
        n_out = len(montage.rings[0]) if montage.kind == "bipolar" else len(sum(montage.rings, []))
        self.windower = Windower(int(round(win_s * rate_hz)), int(round(hop_s * rate_hz)), n_out)
        self.compute_ns: list[int] = []

    def process(self, block: Block) -> list[WindowDecision]:
        t0 = now_ns()
        y = self.montage.apply(self.filter.process(block.samples))
        out = []
        for w, t_end in self.windower.push(y, block.times_device_ns()):
            if self.decoder is not None:
                out.append(self.decoder.decide(w, t_end))
        self.compute_ns.append(now_ns() - t0)
        return out
