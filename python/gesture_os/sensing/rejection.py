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


# ----------------------------------------------------------------------------- M11b: background class and open-set scorers
# M11b additions.
#
# B  explicit background ("unknown") class. The decoder is trained on the vocabulary classes PLUS one sub-class per
#    representative non-vocabulary movement category ("unk:<name>"); several sub-classes are used because one Gaussian cannot
#    model heterogeneous movements. Background score = log max P(unk:*) - log max P(vocabulary class). A window is labelled
#    with the best VOCABULARY class and rejected when the background score exceeds tau_b, calibrated out-of-fold to a nominal
#    known-gesture FRR. An explicit class only covers movements like those it was trained on: it is NOT a guarantee against
#    genuinely novel movements.
# C  open-set scorers that use no unknown data at all, so they can in principle reject entirely unseen categories:
#      pooled  nearest-class Mahalanobis distance with the pooled shrunk covariance (= the M10/M11 OpenSetModel)
#      class   nearest-class Mahalanobis distance with a class-specific shrunk covariance (Gaussian class-conditional)
#      knn     distance to the k-th nearest training window in the pooled-whitened space (non-parametric)
#    Thresholds: (1 - alpha)-quantile of out-of-fold distances of known non-rest windows.
UNK_PREFIX = "unk:"


def _whitener(Z: np.ndarray, y: np.ndarray, shrink: float) -> tuple[np.ndarray, np.ndarray]:
    classes = np.unique(y)
    M = np.stack([Z[y == c].mean(0) for c in classes])
    R = Z - M[np.searchsorted(classes, y)]
    S = R.T @ R / max(len(Z) - len(classes), 1)
    S = (1 - shrink) * S + shrink * np.trace(S) / S.shape[0] * np.eye(S.shape[0])
    w, V = np.linalg.eigh(S)
    return classes, V / np.sqrt(np.maximum(w, 1e-12))


class OpenSetScorer:
    """Distance of a window to the known (vocabulary) training data; larger = more unlike anything known."""

    def __init__(self, kind: str = "pooled", shrink: float = 0.1, class_shrink: float = 0.5, k: int = 5, max_ref: int = 4000):
        if kind not in ("pooled", "class", "knn"):
            raise ValueError(f"unknown open-set kind {kind!r}")
        self.kind, self.shrink, self.class_shrink, self.k, self.max_ref = kind, shrink, class_shrink, k, max_ref

    def fit(self, X: np.ndarray, y: np.ndarray) -> "OpenSetScorer":
        X = np.asarray(X, float)
        self.mu_, self.sd_ = X.mean(0), X.std(0) + 1e-12
        Z = (X - self.mu_) / self.sd_
        self.classes_, self.W_ = _whitener(Z, y, self.shrink)
        if self.kind == "pooled":
            self.M_ = np.stack([Z[y == c].mean(0) for c in self.classes_]) @ self.W_
        elif self.kind == "class":
            self.cls_ = []
            for c in self.classes_:
                Zc = Z[y == c]
                m = Zc.mean(0)
                S = np.cov(Zc, rowvar=False) if len(Zc) > 1 else np.eye(Z.shape[1])
                S = (1 - self.class_shrink) * S + self.class_shrink * np.trace(S) / S.shape[0] * np.eye(S.shape[0])
                w, V = np.linalg.eigh(S)
                self.cls_.append((m, V / np.sqrt(np.maximum(w, 1e-12))))
        else:
            ref = Z @ self.W_
            if len(ref) > self.max_ref:                       # deterministic thinning keeps every class
                ref = ref[np.linspace(0, len(ref) - 1, self.max_ref).astype(int)]
            self.ref_ = ref
        return self

    def distance(self, X: np.ndarray) -> np.ndarray:
        Z = (np.atleast_2d(np.asarray(X, float)) - self.mu_) / self.sd_
        if self.kind == "pooled":
            U = Z @ self.W_
            return np.sqrt(((U[:, None, :] - self.M_[None]) ** 2).sum(-1).min(1))
        if self.kind == "class":
            return np.sqrt(np.stack([(((Z - m) @ W) ** 2).sum(1) for m, W in self.cls_], 1).min(1))
        U = Z @ self.W_
        out = np.empty(len(U))
        rr = (self.ref_ ** 2).sum(1)
        for i in range(0, len(U), 2000):
            u = U[i:i + 2000]
            d2 = np.maximum((u ** 2).sum(1)[:, None] + rr[None] - 2 * u @ self.ref_.T, 0.0)
            out[i:i + 2000] = np.sqrt(np.partition(d2, self.k - 1, axis=1)[:, self.k - 1])
        return out


class BackgroundModel:
    """CalLDA over vocabulary classes plus 'unk:<category>' sub-classes (B)."""

    def __init__(self, shrink: float = 0.1):
        self.shrink = shrink

    def fit(self, X: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> "BackgroundModel":
        self.lda_ = CalLDA(self.shrink).fit(X, y, w)
        self.unk_ = np.array([str(c).startswith(UNK_PREFIX) for c in self.lda_.classes_])
        if not self.unk_.any() or self.unk_.all():
            raise ValueError("BackgroundModel needs both vocabulary and 'unk:' classes")
        self.vocab_ = self.lda_.classes_[~self.unk_]
        return self

    def scores(self, X: np.ndarray) -> dict:
        d = self.lda_.decision(X)
        L = d - d.max(1, keepdims=True)
        L = L - np.log(np.exp(L).sum(1, keepdims=True))            # log posteriors (uniform priors)
        Lv, Lu = L[:, ~self.unk_], L[:, self.unk_]
        iv = Lv.argmax(1)
        top1 = np.exp(Lv[np.arange(len(L)), iv]) / np.exp(Lv).sum(1)  # posterior renormalised over vocabulary classes
        return {"label": self.vocab_[iv], "top1": top1, "background": Lu.max(1) - Lv.max(1)}


def calibrate_upper(oof_score: np.ndarray, y: np.ndarray, alpha: float, rest_label="rest") -> float:
    """Threshold on a 'reject if score > tau' score: the (1 - alpha)-quantile over known NON-REST out-of-fold windows."""
    return float(np.quantile(np.asarray(oof_score)[np.asarray(y) != rest_label], 1 - alpha))
