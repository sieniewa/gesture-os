"""Causal streaming signal processing and decoding (block in -> window decisions out).

Every stage is causal: the output for time t depends only on samples up to t. StreamingFilter keeps the IIR state across
blocks and reproduces offline forward filtering exactly. Feature/classifier stages reuse the M8/M9 baseline (TD features +
shrinkage LDA) as a placeholder decoder; E1b will compare decoders under the same interface.

M14a (audit finding A, fail closed): every block passes `ContinuityMonitor` (continuity.py) first.
  - duplicate / late block      dropped (logged); state unchanged
  - discontinuity before block  filter state and window buffer are RESET; the block starts a new segment
  - invalid block               state reset; its samples are never analysed
  - after every reset           windows are emitted as INVALID decisions (label None, valid=False, fault=...) until the
                                recovery interval has passed: the first valid window must start after the filter has settled,
                                i.e. it ends >= settle + window samples after the first clean sample (`recovery_s`; 2 kHz,
                                20-450 Hz order 4, 0.2 s window: 0.104 + 0.2 = 0.304 s)
  - a fault also emits one invalid decision at once (end time of the faulty block), so the interaction layer disarms
    without waiting for the next window
Missing samples are never interpolated and an invalid window never reaches the decoder. On a clean, contiguous stream the
output is identical to the pre-M14a pipeline (the stream start is not treated as a fault unless
`ContinuityPolicy(settle_on_start=True)`, part of `LIVE_POLICY`). `faults` lists every detected fault; raw blocks are recorded
unchanged by the recorder.

M14a review corrections:
  - `Pipeline(..., live=True, events=recorder.event)` is the only way to build a pipeline for live acquisition. It uses
    `LIVE_POLICY` (a weaker policy is refused) and needs an event sink: every detected fault is written at once to the
    session event log (`events.jsonl`, kind "acquisition_fault") with its evidence source, block/sample references and
    timestamps, so no diagnostic evidence is lost. emg-session@2 is unchanged (no storage redesign).
  - Every decision carries `acquisition` = "live" or "replay". The live interaction entry point (`rt.supervisor.Supervisor`)
    refuses decisions that were not produced under the live policy, so a live session cannot run on the permissive replay
    policy by accident.
  - The recovery interval is computed from the configured filter and window (`recovery_s`), never hard-coded: 0.304 s holds
    only for 2 kHz, 20-450 Hz order 4 and a 0.2 s window, and is recomputed for any other configuration.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Callable
import numpy as np

from .streams import Block, now_ns
from .continuity import LIVE_POLICY, REPLAY_POLICY, ContinuityMonitor, ContinuityPolicy
from .decision import WindowDecision  # noqa: F401  (re-exported; defined sensor-agnostically since M14)
from ..sensing.emg_baseline import td_features, ShrinkLDA


class StreamingFilter:
    def __init__(self, rate_hz: float, n_channels: int, lo: float = 20.0, hi: float = 450.0, order: int = 4):
        from scipy.signal import butter
        self.sos = butter(order, [lo, min(hi, 0.45 * rate_hz)], btype="bandpass", fs=rate_hz, output="sos")
        self.zi = np.zeros((self.sos.shape[0], 2, n_channels))          # zero initial state = offline sosfilt from t=0
        self.settle_samples = self._settle(rate_hz)

    def _settle(self, rate_hz: float, rel: float = 1e-3) -> int:
        """Samples until the impulse response stays below `rel` of its peak (transient after a state reset)."""
        from scipy.signal import sosfilt
        x = np.zeros(int(2 * rate_hz)); x[0] = 1.0
        h = np.abs(sosfilt(self.sos, x))
        return int(np.flatnonzero(h > rel * h.max())[-1] + 1)

    def reset(self) -> None:
        """M14a: forget the IIR state (after an acquisition fault). The next settle_samples outputs are transient."""
        self.zi = np.zeros_like(self.zi)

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
    """Block -> continuity check -> filtered -> montage -> windows -> decisions. Records host compute time per block."""

    def __init__(self, rate_hz: float, n_in: int, montage: Montage, decoder: EmgDecoder | None, win_s: float = 0.2, hop_s: float = 0.05,
                 continuity: ContinuityPolicy | None = None, live: bool = False, events: Callable[..., None] | None = None):
        if not (isinstance(rate_hz, (int, float)) and not isinstance(rate_hz, bool) and math.isfinite(rate_hz) and rate_hz > 0):
            raise ValueError("rate_hz must be a finite positive number")
        if not (win_s > 0 and hop_s > 0):
            raise ValueError("win_s and hop_s must be positive")
        if live:
            continuity = LIVE_POLICY if continuity is None else continuity
            if not continuity.live_strength:
                raise ValueError("a live pipeline needs LIVE_POLICY-strength checks (unknown quality invalid, finite check, "
                                 "start transient excluded); the replay policy is never used for live acquisition")
            if events is None:
                raise ValueError("a live pipeline needs an event sink (e.g. SessionRecorder.event) so no fault evidence is lost")
        self.live, self.acquisition, self.events = bool(live), ("live" if live else "replay"), events
        self.filter = StreamingFilter(rate_hz, n_in)
        self.montage, self.decoder = montage, decoder
        self._n_out = len(montage.rings[0]) if montage.kind == "bipolar" else len(sum(montage.rings, []))
        self._win, self._hop = int(round(win_s * rate_hz)), int(round(hop_s * rate_hz))
        self.windower = Windower(self._win, self._hop, self._n_out)
        self.compute_ns: list[int] = []
        self.monitor = ContinuityMonitor(n_in, continuity or REPLAY_POLICY, rate_hz=float(rate_hz))
        self.rate_hz = rate_hz
        self.faults: list[dict] = []
        self._settle_left = self.filter.settle_samples if self.monitor.policy.settle_on_start else 0
        self._segment_fault = "stream start (filter settling)" if self._settle_left else None
        self._seg_windows = 0                  # windows emitted since the last reset

    @property
    def recovery_s(self) -> float:
        """Time from the first clean sample after a fault to the end of the first valid window."""
        return (self.filter.settle_samples + self._win) / self.rate_hz

    def reconnect(self, why: str = "reconnect") -> None:
        """The acquisition adapter reconnected: the next block starts a new segment (state reset, recovery interval)."""
        self.monitor.reconnect(why)

    def _reset(self, fault: str) -> None:
        self.filter.reset()
        self.windower = Windower(self._win, self._hop, self._n_out)
        self._seg_windows, self._settle_left, self._segment_fault = 0, self.filter.settle_samples, fault

    def _invalid(self, t_end_ns: int, fault: str) -> WindowDecision:
        return WindowDecision(None, 0.0, int(t_end_ns), now_ns(), {}, valid=False, fault=fault, acquisition=self.acquisition)

    def process(self, block: Block) -> list[WindowDecision]:
        t0 = now_ns()
        chk = self.monitor.check(block)
        out: list[WindowDecision] = []
        if chk.faults:
            self.faults.append(chk.entry)
            if self.events is not None:                  # session event log: evidence source, block/sample refs, timestamps
                self.events("acquisition_fault", **chk.entry)
        if chk.action == "drop":
            self.compute_ns.append(now_ns() - t0)
            return out
        if chk.action in ("discontinuity", "invalid"):
            self._reset(chk.fault)
            out.append(self._invalid(chk.t_ref_device_ns, chk.fault))
            if chk.action == "invalid":                  # samples of an invalid block are never analysed
                self.compute_ns.append(now_ns() - t0)
                return out
        t = block.times_device_ns()
        y = self.montage.apply(self.filter.process(block.samples))
        for w, t_end in self.windower.push(y, t):
            start_in_segment = self._seg_windows * self._hop      # the windower is fresh per segment: k-th window starts at k*hop
            self._seg_windows += 1
            if start_in_segment < self._settle_left:
                out.append(self._invalid(t_end, f"recovering after {self._segment_fault}"))
                continue
            if self.decoder is not None:
                d = self.decoder.decide(w, t_end)
                d.acquisition = self.acquisition
                out.append(d)
        self.compute_ns.append(now_ns() - t0)
        return out
