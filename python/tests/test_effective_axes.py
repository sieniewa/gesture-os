"""Effective (observable) thumb axis parameterisation: exact legacy mapping, gauges, rank, handedness (M4)."""
import math
import numpy as np
import pytest

from gesture_os import HandModel
from gesture_os.spec import load_spec
from gesture_os.thumb_variants import build_overlay
from gesture_os.effective_axes import (EffectiveThumbAxes, build_effective_overlay, model_for, landmark_jacobian,
                                       rank_report, GAUGE_PARAMS)

D = math.radians
A0, B0, G0, K0 = D(40), D(60), D(60), 1.0


def legacy(alpha, beta, gamma, mcp_abd, k=0.0):
    return HandModel(load_spec(variant=build_overlay("L", alpha, beta, gamma, mcp_abd=mcp_abd, k_flex=k)))


def poses(model, n=12, seed=0):
    rng = np.random.default_rng(seed)
    js = [j for j in model.joint_names if j.startswith("thumb")]
    vb = model.spec.visualization_bounds
    return [{j: float(rng.uniform(*vb[j])) for j in js} for _ in range(n)]


def lm(model, q, hand="right"):
    return model.forward({**model.preset("neutral"), **q}, hand).landmarks


@pytest.mark.parametrize("mcp_abd,k", [(False, 0.0), (True, K0), (True, 0.0)])
def test_legacy_maps_exactly_to_effective_axes(mcp_abd, k):
    L, E = legacy(A0, B0, G0, mcp_abd, k), model_for(EffectiveThumbAxes.from_legacy(A0, B0, G0, k), mcp_abd)
    for q in poses(L, 20):
        for hand in ("right", "left"):
            assert np.allclose(lm(L, q, hand), lm(E, q, hand), atol=1e-12)


def test_beta_gamma_exact_gauge_without_x00():
    """Bc: landmarks depend on beta and gamma only through beta + gamma."""
    a, b = legacy(A0, B0, G0, False), legacy(A0, B0 + D(25), G0 - D(25), False)
    for q in poses(a, 20, 1):
        assert np.allclose(lm(a, q), lm(b, q), atol=1e-12)


def test_beta_gamma_separable_only_through_x00():
    a, b = legacy(A0, B0, G0, True), legacy(A0, B0 + D(25), G0 - D(25), True)
    q0 = {j: v for j, v in poses(a, 1, 2)[0].items()}
    assert np.allclose(lm(a, {**q0, "thumb_mcp_abd": 0.0}), lm(b, {**q0, "thumb_mcp_abd": 0.0}), atol=1e-12)
    assert not np.allclose(lm(a, {**q0, "thumb_mcp_abd": 0.3}), lm(b, {**q0, "thumb_mcp_abd": 0.3}), atol=1e-6)


def test_alpha_is_a_gauge_of_cmc_abduction_zero():
    a, b = legacy(A0, B0, G0, False), legacy(A0 + D(10), B0, G0, False)
    for q in poses(a, 10, 3):
        assert np.allclose(lm(a, q), lm(b, {**q, "thumb_cmc_abd": q["thumb_cmc_abd"] - D(10)}), atol=1e-12)
    assert "cmc_abd_zero" in GAUGE_PARAMS


def test_to_legacy_round_trip_and_family_check():
    e = EffectiveThumbAxes.from_legacy(A0, B0, G0)
    back = e.to_legacy(gamma_ref=D(10))
    assert back["beta"] + back["gamma"] == pytest.approx(B0 + G0) and back["gamma"] == pytest.approx(D(10))
    L1, L2 = legacy(A0, B0, G0, False), legacy(back["alpha"], back["beta"], back["gamma"], False)
    q = poses(L1, 1, 4)[0]
    assert np.allclose(lm(L1, q), lm(L2, q), atol=1e-12)
    assert EffectiveThumbAxes.from_legacy(A0, B0, G0).to_legacy(0.0, mcp_abd=True)["beta"] == pytest.approx(B0)
    with pytest.raises(ValueError):
        EffectiveThumbAxes(mcp_incl=0.1).to_legacy(0.0)


def test_hinge_axis_semantics_and_inclination():
    """The child landmark moves on a circle about the stated axis through the pivot (joint landmark); a non-zero
    inclination produces conical (non-planar w.r.t. the bone) motion."""
    p = EffectiveThumbAxes(mcp_tilt=D(70), mcp_incl=D(15), ip_tilt=D(50))
    m = model_for(p, False)
    q = {"thumb_cmc_flex": 0.3, "thumb_cmc_abd": 0.2, "thumb_mcp_flex": 0.0, "thumb_ip_flex": 0.0}
    pts = np.array([lm(m, {**q, "thumb_mcp_flex": a})[3] for a in np.linspace(-0.3, 1.2, 9)])
    piv = lm(m, q)[2]
    # fit the rotation axis from the circle: the normal of the plane of the points
    c = pts.mean(axis=0)
    n = np.linalg.svd(pts - c)[2][-1]
    radii = np.linalg.norm(np.cross(pts - piv, n), axis=1)
    assert np.ptp(radii) < 1e-10                                   # constant distance from the axis through the pivot
    assert abs(np.dot(c - piv, n)) > 1e-4                          # inclined axis: circle plane does not contain the pivot
    p0 = EffectiveThumbAxes(mcp_tilt=D(70), ip_tilt=D(50))
    m0 = model_for(p0, False)
    pts0 = np.array([lm(m0, {**q, "thumb_mcp_flex": a})[3] for a in np.linspace(-0.3, 1.2, 9)])
    n0 = np.linalg.svd(pts0 - pts0.mean(axis=0))[2][-1]
    assert abs(np.dot(pts0.mean(axis=0) - lm(m0, q)[2], n0)) < 1e-10   # perpendicular hinge: planar through the pivot


def test_left_hand_is_explicit_reflection():
    m = model_for(EffectiveThumbAxes(mcp_tilt=D(80), mcp_incl=D(10), ip_tilt=D(40), axial_k=0.5), True)
    for q in poses(m, 5, 5):
        assert np.allclose(lm(m, q, "left"), lm(m, q, "right") * [-1, 1, 1], atol=1e-14)


def test_rank_and_condition_of_legacy_vs_effective():
    P = poses(legacy(A0, B0, G0, False), 15, 6)
    # legacy (beta, gamma) with joints known: rank 1 (exact null direction beta - gamma)
    fn = lambda th: legacy(A0, th[0], th[1], False)
    rep = rank_report(landmark_jacobian(fn, np.array([B0, G0]), P), ["beta", "gamma"])
    assert rep["rank"] == 1 and len(rep["null_directions"]) == 1
    nd = rep["null_directions"][0]
    assert abs(abs(nd["beta"]) - 1 / math.sqrt(2)) < 1e-6 and nd["beta"] * nd["gamma"] < 0
    assert math.isinf(rep["std_at_sigma"]["beta"]) and math.isinf(rep["std_at_sigma"]["gamma"])
    # effective axes (tilt and inclination of each hinge, coupling): full rank on varied poses
    names = ["mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl", "axial_k"]
    th0 = np.array([B0 + G0, 0.0, B0 + G0, 0.0, 0.5])
    fe = lambda th: model_for(EffectiveThumbAxes(**dict(zip(names, th))), False)
    rep2 = rank_report(landmark_jacobian(fe, th0, P), names)
    assert rep2["rank"] == 5 and np.isfinite(rep2["condition_number"])
    assert all(np.isfinite(v) for v in rep2["std_at_sigma"].values())


def test_alpha_null_when_joint_offsets_are_unknown():
    """With per-pose CMC abduction unknown, alpha and the abduction angles share an exact null direction."""
    P = poses(legacy(A0, B0, G0, False), 6, 7)
    def fn(th):
        return legacy(th[0], B0, G0, False)
    def stack(th):
        m = fn(th)
        return np.concatenate([m.forward({**m.preset("neutral"), **q, "thumb_cmc_abd": th[1 + i]}, "right").landmarks[1:5].ravel()
                               for i, q in enumerate(P)])
    th0 = np.array([A0] + [q["thumb_cmc_abd"] for q in P])
    J = np.array([(stack(th0 + e) - stack(th0 - e)) / 2e-6 for e in np.eye(len(th0)) * 1e-6]).T
    rep = rank_report(J, ["alpha"] + [f"abd{i}" for i in range(len(P))])
    assert rep["rank"] == len(th0) - 1


def test_overlay_is_versioned_and_declares_gauges():
    ov = build_effective_overlay("X", EffectiveThumbAxes(mcp_tilt=1.0), False)
    assert ov["construction"] == "m4-effective-axis-v1" and set(ov["gauge_parameters"]) == set(GAUGE_PARAMS)
    assert "EXPERIMENTAL" in ov["status"]
    m = HandModel(load_spec(variant=ov))
    assert len([j for j in m.joint_names if not j.startswith("wrist")]) == 20      # canonical DOF count unchanged


def _synthetic_obs(variant_params, mcp_abd, n=16, seed=11, noise=0.0):
    m = model_for(variant_params, mcp_abd)
    rng = np.random.default_rng(seed)
    vb = m.spec.visualization_bounds
    js = [j for j in m.joint_names if not j.startswith("wrist")]
    Q = [{j: float(rng.uniform(*vb[j])) * 0.8 for j in js} for _ in range(n)]
    obs = np.array([m.forward({**m.preset("neutral"), **q}, "right").landmarks for q in Q])
    return obs + rng.normal(0, noise, obs.shape), Q


def test_fit_recovers_effective_tilts_with_unknown_joints():
    from gesture_os.fitting import FitConfig, fit
    true = EffectiveThumbAxes(mcp_tilt=D(110), ip_tilt=D(95))
    obs, Q = _synthetic_obs(true, False)
    cfg = FitConfig(variant="Bc_eff", fit_cmc=("mcp_tilt", "ip_tilt"), sigma_landmark_m=0.0005)
    r = fit(obs, cfg, n_starts=2, seed=0)
    assert abs(r["cmc"]["mcp_tilt"] - true.mcp_tilt) < D(1.0)
    assert abs(r["cmc"]["ip_tilt"] - true.ip_tilt) < D(1.0)
    assert r["identifiable"]["cmc:mcp_tilt"] and r["identifiable"]["cmc:ip_tilt"]


def test_same_data_legacy_beta_gamma_not_identifiable_effective_tilt_is():
    from gesture_os.fitting import FitConfig, fit
    d = EffectiveThumbAxes.from_legacy(D(40), D(60), D(60))
    obs, _ = _synthetic_obs(d, False, n=12, seed=12)
    leg = fit(obs, FitConfig(variant="Bc", fit_cmc=("beta", "gamma"), sigma_landmark_m=0.0005), n_starts=1)
    assert not leg["identifiable"]["cmc:beta"] and not leg["identifiable"]["cmc:gamma"]
    eff = fit(obs, FitConfig(variant="Bc_eff", fit_cmc=("mcp_tilt",), sigma_landmark_m=0.0005,
                             ), n_starts=1, cmc_defaults={"ip_tilt": D(120)})
    # ip_tilt fixed at the (correct) value: the joint tilt is identifiable and recovered
    assert eff["identifiable"]["cmc:mcp_tilt"] and abs(eff["cmc"]["mcp_tilt"] - D(120)) < D(1.0)


def test_discrete_hinge_sign_gauge_and_canonical_form():
    p = EffectiveThumbAxes(mcp_tilt=D(110), mcp_incl=D(8), ip_tilt=D(95), ip_incl=D(-5))
    flipped = EffectiveThumbAxes(mcp_tilt=D(110) + math.pi, mcp_incl=-D(8), ip_tilt=D(95), ip_incl=D(-5))
    a, b = model_for(p, False), model_for(flipped, False)
    for q in poses(a, 6, 9):
        assert np.allclose(lm(a, q), lm(b, {**q, "thumb_mcp_flex": -q["thumb_mcp_flex"]}), atol=1e-12)
    can, signs = flipped.canonical(ref_tilt=D(100))
    assert signs == {"mcp": -1, "ip": 1}
    assert can.mcp_tilt == pytest.approx(p.mcp_tilt) and can.mcp_incl == pytest.approx(p.mcp_incl)


def test_second_discrete_gauge_incl_plus_pi():
    p = EffectiveThumbAxes(mcp_tilt=D(110), mcp_incl=D(8), ip_tilt=D(95), ip_incl=D(-5))
    alt = EffectiveThumbAxes(mcp_tilt=D(110), mcp_incl=D(8), ip_tilt=D(95) + math.pi, ip_incl=math.pi - D(-5))   # same q
    a, b = model_for(p, False), model_for(alt, False)
    for q in poses(a, 6, 10):
        assert np.allclose(lm(a, q), lm(b, q), atol=1e-12)
    can, signs = alt.canonical(ref_tilt=D(100))
    assert signs["ip"] == 1 and can.ip_tilt == pytest.approx(p.ip_tilt) and can.ip_incl == pytest.approx(p.ip_incl)
