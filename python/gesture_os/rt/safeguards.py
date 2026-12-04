"""Interaction safeguards against false activations (M10). All thresholds are chosen on development data and frozen
(interaction_config_id) before any test; nothing here enables external actions.

  posterior / margin rejection   top-1 posterior >= min_posterior and (top-1 - top-2) >= min_margin
  open-set rejection             Mahalanobis distance of the window's features to the nearest class mean (training
                                 standardisation and shrunk pooled covariance) <= the q-quantile of the TRAINING windows'
                                 distances (calibrated on training data only)
  IMU motion gate                decisions are rejected while gyro magnitude or |accel| - g exceeds a threshold, and for
                                 hold_s afterwards (interface + synthetic test; GRABMyo has no IMU)
  rest-energy gate (M11)         windows with mean log-RMS below a threshold calibrated on the session's rest prompt are
                                 forced to rest (RestEnergyGate; thresholds from sensing/rejection.py, which also calibrates
                                 posterior/open-set thresholds to a nominal known-gesture FRR with out-of-fold scores)
  interaction (InteractionConfig) reject label treated like rest; activation only after a quiet (rest/reject) period;
                                 one-shot / auto-disarm after N discrete actions (see interaction.py)
  E1b gate                       ActionDispatcher(mode='enabled') is refused unless a human-signed, reviewed E1b gate record
                                 covers the frozen interaction configuration (e1b_permitted)

A rejected window becomes WindowDecision(label=reject_label) with the original posterior kept in .probabilities, and the
reason is counted, so rejection can be audited.
"""
from __future__ import annotations
import datetime as _dt
from dataclasses import dataclass

import numpy as np

from .pipeline import WindowDecision
from .streams import now_ns
from ..sensing.emg_baseline import td_features


@dataclass
class RejectionConfig:
    min_posterior: float = 0.0
    min_margin: float = 0.0
    open_set_quantile: float | None = None       # None = open-set rejection off
    reject_label: object = "reject"


class OpenSetModel:
    """Nearest-class Mahalanobis distance in the decoder's standardised feature space; threshold from training data."""

    def __init__(self, shrink: float = 0.1):
        self.shrink = shrink

    def fit(self, X: np.ndarray, y: np.ndarray) -> "OpenSetModel":
        self.mu_, self.sd_ = X.mean(0), X.std(0) + 1e-12
        Z = (X - self.mu_) / self.sd_
        self.classes_ = np.unique(y)
        self.M_ = np.stack([Z[y == c].mean(0) for c in self.classes_])
        R = Z - self.M_[np.searchsorted(self.classes_, y)]
        S = R.T @ R / max(len(Z) - len(self.classes_), 1)
        S = (1 - self.shrink) * S + self.shrink * np.trace(S) / S.shape[0] * np.eye(S.shape[0])
        self.Sinv_ = np.linalg.inv(S)
        self.train_d_ = np.sort(self.distance(X))
        return self

    def distance(self, X: np.ndarray) -> np.ndarray:
        Z = (np.atleast_2d(X) - self.mu_) / self.sd_
        D = Z[:, None, :] - self.M_[None]
        return np.sqrt(np.einsum("nkf,fg,nkg->nk", D, self.Sinv_, D).min(1))

    def threshold(self, q: float) -> float:
        return float(np.quantile(self.train_d_, q))


class MotionGate:
    """Rejects decisions whose window end falls inside a motion interval [first large sample, last large sample + hold_s].
    Thresholds are placeholders until E1 data exist (GRABMyo has no IMU)."""

    def __init__(self, gyro_max_rad_s: float = 2.0, accel_dev_max_m_s2: float = 3.0, hold_s: float = 0.5, g: float = 9.81,
                 keep: int = 64):
        self.gyro_max, self.acc_max, self.hold_ns, self.g, self.keep = gyro_max_rad_s, accel_dev_max_m_s2, int(hold_s * 1e9), g, keep
        self.intervals: list[list[int]] = []
        self.events = 0

    def update(self, t_ns: np.ndarray, gyro_rad_s: np.ndarray, accel_m_s2: np.ndarray) -> None:
        t_ns = np.asarray(t_ns, np.int64)
        big = (np.linalg.norm(gyro_rad_s, axis=1) > self.gyro_max) | (np.abs(np.linalg.norm(accel_m_s2, axis=1) - self.g) > self.acc_max)
        self.events += int(big.sum())
        for t in t_ns[big]:
            t = int(t)
            if self.intervals and t <= self.intervals[-1][1]:
                self.intervals[-1][1] = max(self.intervals[-1][1], t + self.hold_ns)
            else:
                self.intervals.append([t, t + self.hold_ns])
        del self.intervals[:-self.keep]

    def blocked(self, t_ns: int) -> bool:
        return any(a <= t_ns <= b for a, b in self.intervals)


class RestEnergyGate:
    """M11 rest gate: a window whose energy (mean over channels of log RMS) is below `threshold` is forced to rest, whatever
    the classifier says. Calibrate with sensing.rejection.calibrate_rest_gate on the rest prompt of the CURRENT session's
    calibration: the q-quantile of rest-window energy, so q is the nominal fraction of rest windows the gate catches. Energy
    shifts after re-donning, so a threshold from an earlier session is stale."""

    def __init__(self, threshold: float, rest_label: object = "rest"):
        self.threshold, self.rest_label = float(threshold), rest_label
        self.gated = 0

    @staticmethod
    def energy(window: np.ndarray) -> float:
        return float(np.mean(np.log(np.sqrt(np.mean(np.asarray(window, float) ** 2, axis=0)) + 1e-12)))

    def apply(self, d: WindowDecision, window: np.ndarray) -> WindowDecision:
        if d.label != self.rest_label and self.energy(window) < self.threshold:
            self.gated += 1
            return WindowDecision(self.rest_label, d.confidence, d.t_window_end_device_ns, d.t_decided_host_ns, d.probabilities)
        return d


def gate_decision(label, probs: dict, distance: float | None, cfg: RejectionConfig, open_set_thr: float | None,
                  motion_blocked: bool = False) -> tuple[object, str | None]:
    """Return (label or reject_label, reason). Pure function so that replays can apply it to stored decisions."""
    p = sorted(probs.values(), reverse=True)
    if motion_blocked:
        return cfg.reject_label, "motion"
    if p[0] < cfg.min_posterior:
        return cfg.reject_label, "posterior"
    if len(p) > 1 and p[0] - p[1] < cfg.min_margin:
        return cfg.reject_label, "margin"
    if open_set_thr is not None and distance is not None and distance > open_set_thr:
        return cfg.reject_label, "open_set"
    return label, None


class SafeguardedDecoder:
    """Drop-in decoder for Pipeline: wraps an EmgDecoder and applies posterior/margin/open-set/motion rejection."""

    def __init__(self, decoder, cfg: RejectionConfig, open_set: OpenSetModel | None = None, motion: MotionGate | None = None):
        self.decoder, self.cfg, self.open_set, self.motion = decoder, cfg, open_set, motion
        self.thr = open_set.threshold(cfg.open_set_quantile) if (open_set is not None and cfg.open_set_quantile is not None) else None
        self.rejections: dict[str, int] = {}
        self.decisions = 0

    def decide(self, window: np.ndarray, t_end_ns: int) -> WindowDecision:
        f = td_features(window[None])
        d = self.decoder.clf.decision(f)[0]
        p = np.exp(d - d.max()); p /= p.sum()
        i = int(np.argmax(p))
        probs = dict(zip(self.decoder.clf.classes_.tolist(), p.tolist()))
        dist = float(self.open_set.distance(f)[0]) if self.thr is not None else None
        lab, why = gate_decision(self.decoder.clf.classes_[i], probs, dist, self.cfg, self.thr,
                                 self.motion.blocked(t_end_ns) if self.motion else False)
        self.decisions += 1
        if why:
            self.rejections[why] = self.rejections.get(why, 0) + 1
        return WindowDecision(lab, float(p[i]), t_end_ns, now_ns(), probs)


# ---------------------------------------------------------------- E1b gate (external actions)
E1B_SCHEMA = "gesture-os/e1b-gate@1"
E1B_CHECKS = (
    ("E1B-1", "rejection/activation thresholds frozen (interaction_config_id) and the shadow-mode false-activation estimate reviewed"),
    ("E1B-2", "receiver-side safe stop verified: every clutch release stopped within 100 ms, zero failures (A6 census)"),
    ("E1B-3", "action allow-list limited to non-destructive, reversible actions; handlers reviewed"),
    ("E1B-4", "kill switch tested: disarm and dispatcher disable from the experimenter station"),
    ("E1B-5", "wear-safety sign-off valid for the device configuration (body-worn sessions)"),
    ("E1B-6", "A2 observation plan registered before enabling (gesture-os/e1-observation-plan@1)"),
)


def e1b_permitted(signoff: dict | None, interaction_config_id: str | None, today: str | None = None) -> tuple[bool, list[str]]:
    """(permitted, reasons). Software block only; it certifies nothing."""
    today = today or _dt.date.today().isoformat()
    if not signoff:
        return False, ["no reviewed E1b gate record"]
    r = []
    if signoff.get("schema") != E1B_SCHEMA:
        r.append("unexpected E1b gate schema")
    if signoff.get("signed_by_human") is not True:
        r.append("E1b gate not signed by a human reviewer")
    rev = signoff.get("reviewer") or {}
    if not rev.get("name") or not rev.get("role"):
        r.append("reviewer name/role missing")
    rep = signoff.get("report_ref") or {}
    if not rep.get("file") or not rep.get("sha256"):
        r.append("review report reference (file + sha256) missing")
    if not interaction_config_id or (signoff.get("scope") or {}).get("interaction_config_id") != interaction_config_id:
        r.append("E1b gate scope does not cover this interaction configuration")
    if not signoff.get("valid_until") or signoff["valid_until"] < today:
        r.append("E1b gate expired or without expiry")
    checks = signoff.get("checks") or {}
    for cid, _ in E1B_CHECKS:
        if (checks.get(cid) or {}).get("status") not in ("pass", "not_applicable") or (
                (checks.get(cid) or {}).get("status") == "not_applicable" and not checks[cid].get("note")):
            r.append(f"E1b check {cid} not passed")
    return (not r), r
