"""Calibrated rejection thresholds (M11): unknown-gesture rejection and the rest-energy gate.

M10 set the open-set threshold from the TRAINING windows' own distances (in-sample). In-sample distances are optimistically
small, so the realized rejection of known gestures is larger than the nominal quantile suggests. M11 calibrates each threshold
to a NOMINAL known-gesture false-rejection rate (FRR) alpha using out-of-fold scores: leave one calibration run (trial) out,
fit on the others, and score the held-out run. The final model is then fitted on all runs and keeps the out-of-fold thresholds.

Scores per window: top-1 posterior and top-1 minus top-2 margin (CalLDA, uniform priors), and the Mahalanobis distance to the
nearest class mean (OpenSetModel). Rules:
  posterior   reject if top-1 < tau_p      tau_p = alpha-quantile of out-of-fold top-1 over known NON-REST windows
  distance    reject if distance > tau_d   tau_d = (1 - alpha)-quantile of out-of-fold distances over known non-rest windows
  both        posterior at alpha/2 OR distance at alpha/2 (union bound: nominal FRR <= alpha)

Rest windows are excluded from the FRR, because rejecting rest is harmless (reject is treated like rest).

The rest-energy gate (rt.safeguards.RestEnergyGate) forces rest when the mean log-RMS over channels is below tau_e. tau_e is
the q-quantile of the rest windows' energy in the calibration data, so q is the nominal fraction of rest windows caught.
Energy shifts after re-donning, so the gate is recalibrated from the rest prompt of every calibration.

Nominal rates are calibrated on ONE session's calibration runs. Realized rates on later runs and days are what the M11
rejection study reports. Nothing here guarantees a rate in use.
"""
from __future__ import annotations

import numpy as np

from .calibration import CalLDA
from ..rt.safeguards import OpenSetModel


def scores(model: CalLDA, osm: OpenSetModel, X: np.ndarray) -> dict:
    d = model.decision(X)
    P = np.exp(d - d.max(1, keepdims=True))
    P /= P.sum(1, keepdims=True)
    o = np.argsort(-P, axis=1)
    top1 = P[np.arange(len(P)), o[:, 0]]
    return {"label": model.classes_[o[:, 0]], "top1": top1, "margin": top1 - P[np.arange(len(P)), o[:, 1]],
            "distance": osm.distance(X)}


def fit(X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> tuple[CalLDA, OpenSetModel]:
    return CalLDA().fit(X, y, w), OpenSetModel().fit(X, y)


def out_of_fold_scores(X: np.ndarray, y: np.ndarray, groups: np.ndarray) -> dict:
    """Leave-one-group-out scores (groups = calibration runs/trials). Needs >= 2 groups, each with every class."""
    ug = np.unique(groups)
    if len(ug) < 2:
        raise ValueError("out-of-fold calibration needs at least two calibration runs")
    out = {k: np.empty(len(X), dtype=object if k == "label" else float) for k in ("label", "top1", "margin", "distance")}
    for g in ug:
        te = groups == g
        m, o = fit(X[~te], y[~te])
        s = scores(m, o, X[te])
        for k in out:
            out[k][te] = s[k]
    return out


def calibrate(oof: dict, y: np.ndarray, alpha: float, rest_label="rest") -> dict:
    known = y != rest_label
    t1, dist = oof["top1"][known], oof["distance"][known]
    return {"alpha": alpha,
            "posterior": {"min_posterior": float(np.quantile(t1, alpha))},
            "distance": {"max_distance": float(np.quantile(dist, 1 - alpha))},
            "both": {"min_posterior": float(np.quantile(t1, alpha / 2)), "max_distance": float(np.quantile(dist, 1 - alpha / 2))}}


def apply(s: dict, rule: dict, reject_label="reject") -> np.ndarray:
    lab = s["label"].astype(object).copy()
    rej = np.zeros(len(lab), bool)
    if "min_posterior" in rule:
        rej |= s["top1"] < rule["min_posterior"]
    if "max_distance" in rule:
        rej |= s["distance"] > rule["max_distance"]
    lab[rej] = reject_label
    return lab


def rest_energy(X: np.ndarray, n_channels: int) -> np.ndarray:
    """Mean log-RMS over channels (the last n_channels columns of td_features)."""
    return np.asarray(X)[:, -n_channels:].mean(1)


def calibrate_rest_gate(X_rest: np.ndarray, n_channels: int, q: float) -> float:
    return float(np.quantile(rest_energy(X_rest, n_channels), q))
