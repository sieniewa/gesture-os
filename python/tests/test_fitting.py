"""M3b: synthetic parameter-recovery tests for the fitting tool (planted parameters, known answers)."""
import math
import numpy as np
import pytest
from gesture_os.fitting import Fitter, FitConfig, fit, fit_train_test, split_frames

D = math.radians


def planted(variant="A", n=8, seed=1, cmc=None, scales=None, hand="right", frac=0.6):
    g = Fitter(FitConfig(variant=variant), n, hand, cmc_defaults=cmc)
    rng = np.random.default_rng(seed)
    lo = np.array([g.vb[j][0] for j in g.joints]); hi = np.array([g.vb[j][1] for j in g.joints])
    q = rng.uniform(lo * frac, hi * frac, (n, g.J))
    m = g._model({**g.cmc0, **(cmc or {})}, np.asarray(scales if scales is not None else np.ones(5)), np.zeros((5, 3)))
    base = m.preset("neutral")
    obs = np.array([m.forward({**base, **dict(zip(g.joints, qi))}, hand).landmarks for qi in q])
    return obs, q, g.joints


def test_joint_recovery_with_known_geometry():
    obs, q, joints = planted("A", n=6)
    r = fit(obs, FitConfig(variant="A"), n_starts=2)
    assert r["landmark_rmse_m"] < 5e-5
    assert np.max(np.abs(r["q"] - q)) < D(1.0)                 # MAP estimate: weak joint priors bias by < 1 deg
    assert set(r["loss_terms"]) == {"landmark", "contact", "prior", "limits", "temporal"}


def test_segment_length_recovery():
    s = np.array([1.05, 0.97, 1.0, 1.03, 0.95])
    obs, *_ = planted("Ec", n=10, scales=s)
    r = fit(obs, FitConfig(variant="Ec", fit_lengths=True), n_starts=2)
    assert np.max(np.abs(r["scales"] - s)) < 0.003
    assert all(r["identifiable"][f"scale:{c}"] for c in ("thumb", "index", "middle", "ring", "pinky"))


def test_alpha_is_not_identifiable_with_cmc_abduction():
    """alpha (resting elevation) is mathematically an offset of q_cmc_abd: the fit must say so, not return false precision."""
    obs, *_ = planted("Bc", n=6, cmc={"alpha": D(25)})
    r = fit(obs, FitConfig(variant="Bc", fit_cmc=("alpha",)), n_starts=1)
    assert not r["identifiable"]["cmc:alpha"]
    assert r["null_space_weight"]["cmc:alpha"] > 0.1                   # exact null direction of the data Jacobian
    assert math.isinf(r["std_from_data"]["cmc:alpha"]) and r["std"]["cmc:alpha"] < D(60)   # posterior std = prior only


def test_missing_landmarks_make_distal_joints_non_identifiable():
    obs, q, joints = planted("A", n=4)
    obs[:, 4, :] = np.nan                                   # thumb tip never observed
    r = fit(obs, FitConfig(variant="A", sigma_landmark_m=0.0005), n_starts=1)   # stated noise model: 0.5 mm
    assert not any(r["identifiable"][f"f{f}:thumb_ip_flex"] for f in range(4))
    assert all(r["identifiable"][f"f{f}:index_pip_flex"] for f in range(4))


def test_root_pose_estimation():
    from scipy.spatial.transform import Rotation
    obs, q, _ = planted("A", n=4)
    R = Rotation.from_rotvec([0.2, -0.1, 0.3])
    moved = np.array([R.apply(o) + [0.02, -0.01, 0.03] for o in obs])
    r = fit(moved, FitConfig(variant="A", estimate_root=True), n_starts=1)
    assert r["landmark_rmse_m"] < 1e-4


def test_left_hand_fit():
    obs, q, _ = planted("A", n=4, hand="left")
    r = fit(obs, FitConfig(variant="A"), handedness="left", n_starts=1)
    assert r["landmark_rmse_m"] < 5e-5 and np.max(np.abs(r["q"] - q)) < D(1.0)


def test_reproducible_split_and_heldout_evaluation():
    assert split_frames(10, 0.3, seed=4) == split_frames(10, 0.3, seed=4)
    tr, te = split_frames(10, 0.3, seed=4)
    assert len(te) == 3 and not set(tr) & set(te)
    s = np.array([1.04, 1.0, 1.0, 1.0, 0.96])
    obs, *_ = planted("A", n=10, scales=s)
    r = fit_train_test(obs, FitConfig(variant="A", fit_lengths=True), test_fraction=0.3, seed=4, n_starts=1)
    assert r["heldout_rmse_m"] < 2e-4 and r["test_frames"] == te


def test_contact_term_is_separate():
    obs, q, joints = planted("A", n=2)
    r = fit(obs, FitConfig(variant="A"), n_starts=1, contacts={0: ("pulp", "index")}, max_nfev=20)
    assert "contact" in r["loss_terms"] and r["loss_terms"]["contact"] >= 0
