"""M11 calibrated rejection (out-of-fold thresholds) and the rest-energy gate (synthetic data, R0)."""
import numpy as np
import pytest

from gesture_os.rt.pipeline import WindowDecision
from gesture_os.rt.safeguards import RestEnergyGate
from gesture_os.sensing import rejection as RJ
from gesture_os.sensing.emg_baseline import td_features


def synth(n_per, rng, shift=0.0):
    means = {"rest": np.zeros(6), "a": np.r_[3, 0, 0, 0, 0, 0.0], "b": np.r_[0, 3, 0, 0, 0, 0.0]}
    X = np.concatenate([rng.normal(m + shift, 1.0, (n_per, 6)) for m in means.values()])
    y = np.repeat(list(means), n_per)
    return X, y


def test_out_of_fold_threshold_realizes_nominal_frr_on_fresh_data():
    rng = np.random.default_rng(0)
    X, y = synth(600, rng)
    groups = np.tile(np.repeat([1, 2, 3], 200), 3)
    oof = RJ.out_of_fold_scores(X, y, groups)
    cal = RJ.calibrate(oof, y, 0.10)
    m, o = RJ.fit(X, y)
    Xt, yt = synth(3000, rng)
    for rule in ("posterior", "distance", "both"):
        lab = RJ.apply(RJ.scores(m, o, Xt), cal[rule])
        frr = np.mean(lab[yt != "rest"] == "reject")
        assert 0.05 < frr < 0.16, (rule, frr)
    # a distribution shift (re-donning proxy) moves the realized FRR well above nominal: thresholds must be recalibrated
    Xs, ys = synth(3000, rng, shift=1.5)
    lab = RJ.apply(RJ.scores(m, o, Xs), cal["distance"])
    assert np.mean(lab[ys != "rest"] == "reject") > 0.3


def test_out_of_fold_needs_two_groups():
    rng = np.random.default_rng(1)
    X, y = synth(50, rng)
    with pytest.raises(ValueError):
        RJ.out_of_fold_scores(X, y, np.ones(len(X)))


def test_rest_gate_energy_matches_td_features_and_gates_low_energy_only():
    rng = np.random.default_rng(2)
    quiet, active = rng.normal(0, 1.0, (400, 12)), rng.normal(0, 50.0, (400, 12))
    F = td_features(np.stack([quiet, active]))
    e = RJ.rest_energy(F, 12)
    assert e[0] == pytest.approx(RestEnergyGate.energy(quiet)) and e[1] == pytest.approx(RestEnergyGate.energy(active))
    tau = RJ.calibrate_rest_gate(td_features(rng.normal(0, 1.0, (50, 400, 12))), 12, 0.99)
    g = RestEnergyGate(tau)
    d = WindowDecision("hand_open", 0.95, 0, 0, {})
    assert g.apply(d, quiet * 0.5).label == "rest"            # low energy: forced to rest
    assert g.apply(d, active).label == "hand_open"            # gesture energy: untouched
    assert g.gated == 1
