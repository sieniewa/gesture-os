"""Minimal, dependency-free sEMG gesture baseline (M8): time-domain features + shrinkage LDA.

Purpose: quantify how a CLASSICAL wrist-sEMG gesture pipeline degrades across sessions (re-donning) and across users, on
commercially usable data (GRABMyo, CC BY 4.0 / ODC-By 1.0). It is a reference floor for the V1 gesture-controller question,
not a state-of-the-art model and not evidence about deep generic models (e.g. Kaifosh et al. 2025).

Features per channel and window (Hudgins et al. 1993 time-domain set): mean absolute value, waveform length, zero crossings,
slope-sign changes (amplitude threshold), plus log RMS. Classifier: LDA with Ledoit-Wolf-style shrinkage toward the scaled
identity (fixed shrinkage, no tuning on test data).
"""
from __future__ import annotations
import numpy as np


def windows(x: np.ndarray, fs: float, win_s: float = 0.2, step_s: float = 0.1, skip_s: float = 0.5) -> np.ndarray:
    """x: (N, C) -> (W, n, C) windows; the first `skip_s` (movement onset) is dropped."""
    n, step, s0 = int(round(win_s * fs)), int(round(step_s * fs)), int(round(skip_s * fs))
    starts = np.arange(s0, len(x) - n + 1, step)
    return np.stack([x[s:s + n] for s in starts]) if len(starts) else np.zeros((0, n, x.shape[1]))


def td_features(w: np.ndarray, thr: float | np.ndarray = 0.0) -> np.ndarray:
    """w: (W, n, C) -> (W, 5C): MAV, WL, ZC, SSC, log RMS. thr: amplitude threshold (scalar or per channel)."""
    thr = np.broadcast_to(np.asarray(thr, float), (w.shape[2],))
    d = np.diff(w, axis=1)
    mav = np.mean(np.abs(w), axis=1)
    wl = np.sum(np.abs(d), axis=1)
    zc = np.sum((w[:, :-1] * w[:, 1:] < 0) & (np.abs(d) >= thr), axis=1)
    ssc = np.sum((d[:, :-1] * d[:, 1:] < 0) & ((np.abs(d[:, :-1]) >= thr) | (np.abs(d[:, 1:]) >= thr)), axis=1)
    lrms = np.log(np.sqrt(np.mean(w ** 2, axis=1)) + 1e-12)
    return np.concatenate([mav, wl, zc, ssc, lrms], axis=1)


class ShrinkLDA:
    def __init__(self, shrink: float = 0.1):
        self.shrink = shrink

    def fit(self, X: np.ndarray, y: np.ndarray) -> "ShrinkLDA":
        self.mu_, self.sd_ = X.mean(0), X.std(0) + 1e-12
        Z = (X - self.mu_) / self.sd_
        self.classes_ = np.unique(y)
        M = np.stack([Z[y == c].mean(0) for c in self.classes_])
        R = Z - M[np.searchsorted(self.classes_, y)]
        S = R.T @ R / max(len(Z) - len(self.classes_), 1)
        S = (1 - self.shrink) * S + self.shrink * np.trace(S) / S.shape[0] * np.eye(S.shape[0])
        P = np.linalg.solve(S, M.T)                                   # (F, K)
        self.W_, self.b_ = P, -0.5 * np.sum(M.T * P, axis=0) + np.log(np.bincount(np.searchsorted(self.classes_, y)) / len(y))
        return self

    def decision(self, X: np.ndarray) -> np.ndarray:
        return ((X - self.mu_) / self.sd_) @ self.W_ + self.b_

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.classes_[np.argmax(self.decision(X), axis=1)]


def majority(pred: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Trial-level decision: most frequent window prediction per group. Returns (group ids, decisions)."""
    ids = np.unique(groups)
    out = []
    for g in ids:
        v, c = np.unique(pred[groups == g], return_counts=True)
        out.append(v[np.argmax(c)])
    return ids, np.array(out)


# ------------------------------------------------------------------ M9 audit helpers (montages and causal filtering)
def common_average(x: np.ndarray) -> np.ndarray:
    """Re-reference monopolar channels to their common average (per sample)."""
    return x - x.mean(axis=1, keepdims=True)


def longitudinal_bipolar(ring_a: np.ndarray, ring_b: np.ndarray) -> np.ndarray:
    """Bipolar derivation between corresponding electrodes of two rings (e.g. GRABMyo wrist rings 2 cm apart): a_i - b_i."""
    if ring_a.shape != ring_b.shape:
        raise ValueError("rings must have the same shape")
    return ring_a - ring_b


def causal_bandpass(x: np.ndarray, fs: float, lo: float = 20.0, hi: float = 450.0, order: int = 4) -> np.ndarray:
    """Causal (forward-only) Butterworth band-pass, as a real-time system would apply it (state starts at zero)."""
    from scipy.signal import butter, sosfilt
    hi = min(hi, 0.45 * fs)
    sos = butter(order, [lo, hi], btype="bandpass", fs=fs, output="sos")
    return sosfilt(sos, x, axis=0)
