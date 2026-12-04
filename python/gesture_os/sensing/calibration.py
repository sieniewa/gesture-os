"""Calibration / re-donning adaptation methods for the classical sEMG baseline (M10).

All methods share one LDA form (standardised features, shared shrunk covariance, uniform class priors) so that differences
come from the data used and how it is combined:

  fit(X, y, w)                     weighted fit; w = per-sample weights (e.g. old-session samples down-weighted)
  adapt(model, Xc, yc, lam, beta)  personalised adaptation of an existing model with calibration data:
                                   class means  mu_c <- (1 - lam) mu_c + lam * mean_cal_c
                                   covariance   S    <- (1 - beta) S   + beta * S_cal
                                   (standardisation of the initial model is kept)

The initial model may be a stale model (the user's previous session) or a session-independent initialisation (other users,
optionally plus the user's earlier sessions). No hyperparameter is chosen here; selection is done on development data only.
"""
from __future__ import annotations
import math
import numpy as np


class CalLDA:
    def __init__(self, shrink: float = 0.1):
        self.shrink = shrink

    # -- core
    def _finish(self):
        S = (1 - self.shrink) * self.S_ + self.shrink * np.trace(self.S_) / self.S_.shape[0] * np.eye(self.S_.shape[0])
        P = np.linalg.solve(S, self.M_.T)
        self.W_, self.b_ = P, -0.5 * np.sum(self.M_.T * P, axis=0)          # uniform priors
        return self

    def fit(self, X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> "CalLDA":
        w = np.ones(len(X)) if w is None else np.asarray(w, float)
        W = w / w.sum()
        self.mu_ = W @ X
        self.sd_ = np.sqrt(W @ (X - self.mu_) ** 2) + 1e-12
        Z = (X - self.mu_) / self.sd_
        self.classes_ = np.unique(y)
        idx = np.searchsorted(self.classes_, y)
        self.M_ = np.stack([np.average(Z[idx == i], axis=0, weights=w[idx == i]) for i in range(len(self.classes_))])
        R = Z - self.M_[idx]
        self.S_ = (R * w[:, None]).T @ R / w.sum()
        return self._finish()

    def decision(self, X: np.ndarray) -> np.ndarray:
        return ((X - self.mu_) / self.sd_) @ self.W_ + self.b_

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.classes_[np.argmax(self.decision(X), axis=1)]

    def copy(self) -> "CalLDA":
        m = CalLDA(self.shrink)
        m.__dict__.update({k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in self.__dict__.items()})
        return m


def adapt(model: CalLDA, Xc: np.ndarray, yc: np.ndarray, lam: float, beta: float = 0.0) -> CalLDA:
    """Personalised adaptation of `model` with calibration windows (Xc, yc). Classes absent from yc keep their means."""
    m = model.copy()
    Z = (Xc - m.mu_) / m.sd_
    present = [i for i, c in enumerate(m.classes_) if np.any(yc == c)]
    for i in present:
        m.M_[i] = (1 - lam) * m.M_[i] + lam * Z[yc == m.classes_[i]].mean(0)
    if beta > 0:
        idx = np.searchsorted(m.classes_, yc)
        R = Z - m.M_[idx]
        m.S_ = (1 - beta) * m.S_ + beta * (R.T @ R / max(len(R) - len(present), 1))
    return m._finish()


# ---------------------------------------------------------------- M11: calibration timing and labelling
QUICK_TARGET_S = 60.0          # guided re-calibration target (P3, PROVISIONAL)


def calibration_time_s(n_classes: int, k: int, hold_s: float, lead_s: float, rest_s: float, instruction_s: float,
                       processing_s: float) -> float:
    """Total guided calibration time, from the first instruction to a ready model. One prompt per class and example
    (rest is a prompted class). Each prompt = lead-in/countdown + hold + rest/transition; plus one instruction screen and the
    measured processing time (features + fit)."""
    return instruction_s + n_classes * k * (lead_s + hold_s + rest_s) + processing_s


def label_calibration(total_s: float, target_s: float = QUICK_TARGET_S) -> str:
    """'quick' when total_s <= target_s. Otherwise 'extended': allowed for E1a first-day setup, but it must be labelled as such
    and never reported as meeting the quick re-calibration target."""
    return "quick" if total_s <= target_s else "extended"


# M11b (directive §6): 65 s is approved as "EXTENDED_CALIBRATION" for E1a and diagnostic E1b sessions; <= 60 s remains the
# PROPOSED quick re-calibration target. Longer procedures are not approved for any session type without a new decision.
EXTENDED_CALIBRATION_MAX_S = 65.0


def calibration_class(total_s: float, quick_s: float = QUICK_TARGET_S, extended_s: float = EXTENDED_CALIBRATION_MAX_S) -> str:
    """'QUICK' (<= 60 s, the proposed quick target), 'EXTENDED_CALIBRATION' (<= 65 s: E1a and diagnostic E1b only, always
    labelled) or 'NOT_APPROVED' (> 65 s). The class describes time only; it says nothing about recognition quality, which
    must be demonstrated separately (lower confidence bound >= the target, never a point estimate).

    Times are compared in whole seconds (half up), the precision at which M11 reported, and the architect approved, the 65 s
    figure: the M11 configuration (k = 1, 5 s holds, 8 prompts, central ASSUMED overheads, container processing) computes to
    65.1 s. A measured E1a procedure that takes 65.5 s or longer is NOT_APPROVED."""
    t = math.floor(total_s + 0.5)
    if t <= quick_s:
        return "QUICK"
    return "EXTENDED_CALIBRATION" if t <= extended_s else "NOT_APPROVED"
