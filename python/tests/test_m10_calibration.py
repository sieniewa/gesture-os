"""M10 calibration methods: weighted LDA, personalised adaptation, negative transfer on a synthetic session shift; frozen selection."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing.calibration import CalLDA, adapt  # noqa: E402
from gesture_os.sensing.emg_baseline import ShrinkLDA  # noqa: E402


def sessions(shift=3.0, n=200, F=6, seed=0):
    rng = np.random.default_rng(seed)
    mu = rng.normal(0, 2, (4, F))
    def draw(m):
        y = np.repeat(np.arange(4), n)
        return m[y] + rng.normal(0, 1, (len(y), F)), y
    old = draw(mu)
    new_mu = mu + shift * rng.normal(0, 1, (4, F))          # class-specific session shift (re-donning-like)
    return old, draw(new_mu), new_mu


def test_equal_weights_match_shrink_lda_on_balanced_data():
    (X, y), _, _ = sessions()
    a, b = CalLDA().fit(X, y), ShrinkLDA().fit(X, y)
    assert np.array_equal(a.predict(X), b.predict(X))
    da, db = a.decision(X), b.decision(X)
    da, db = da - da.mean(1, keepdims=True), db - db.mean(1, keepdims=True)
    assert np.allclose(da * (len(X) - 4) / len(X), db)                  # covariance divisor N vs N-K only


def test_weights_and_adaptation_limits():
    (Xo, yo), (Xn, yn), _ = sessions()
    tiny = CalLDA().fit(np.concatenate([Xo, Xn]), np.concatenate([yo, yn]), np.r_[np.full(len(Xo), 1e-12), np.ones(len(Xn))])
    only = CalLDA().fit(Xn, yn)
    assert np.mean(tiny.predict(Xn) == only.predict(Xn)) > 0.99
    stale = CalLDA().fit(Xo, yo)
    same = adapt(stale, Xn[:40], yn[:40], lam=0.0, beta=0.0)
    assert np.array_equal(same.predict(Xn), stale.predict(Xn))
    full = adapt(stale, Xn, yn, lam=1.0)
    Z = (Xn - stale.mu_) / stale.sd_
    assert np.allclose(full.M_, np.stack([Z[yn == c].mean(0) for c in range(4)]))
    part = adapt(stale, Xn[yn == 0], yn[yn == 0], lam=1.0)              # only class 0 calibrated
    assert np.allclose(part.M_[1:], stale.M_[1:])


def test_adaptation_beats_stale_and_pooling_shows_negative_transfer():
    (Xo, yo), (Xn, yn), _ = sessions(shift=4.0, seed=1)
    cal = np.r_[np.flatnonzero(yn == 0)[:10], np.flatnonzero(yn == 1)[:10], np.flatnonzero(yn == 2)[:10], np.flatnonzero(yn == 3)[:10]]
    test = np.setdiff1d(np.arange(len(yn)), cal)
    acc = lambda m: np.mean(m.predict(Xn[test]) == yn[test])
    stale = CalLDA().fit(Xo, yo)
    a_stale = acc(stale)
    a_adapt = acc(adapt(stale, Xn[cal], yn[cal], lam=1.0))
    a_cal = acc(CalLDA().fit(Xn[cal], yn[cal]))
    a_pool = acc(CalLDA().fit(np.concatenate([Xo, Xn[cal]]), np.concatenate([yo, yn[cal]])))
    assert a_adapt > a_stale + 0.2 and a_pool < a_cal                   # stale data dominates the pooled fit
    assert a_adapt >= a_cal - 0.05                                       # adaptation keeps the well-estimated covariance


def test_frozen_selection_matches_dev_argmax():
    p = ROOT / "web/samples/m10_calibration_study.json"
    if not p.exists():
        return
    o = json.loads(p.read_text())
    sel = json.loads((ROOT / "web/samples/m10_calibration_selection.json").read_text())
    assert sel["selection"] == o["selection"]["selection"]
    for m, per_k in sel["selection"].items():
        for k, s in per_k.items():
            dev = {c: v["mean"] for c, v in o["dev"][m].items() if f"|k={k}|" in c}
            assert abs(dev[s["config"]] - max(dev.values())) < 1e-9          # chosen on dev only
    assert "testB_heldout_day29" in o and o["calibration_time_s_per_k"] == 40
