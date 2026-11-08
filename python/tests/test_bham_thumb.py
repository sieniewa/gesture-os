"""Functional thumb-axis methods on SYNTHETIC rigid marker clusters with known axes (R0: method correctness only)."""
import math
import numpy as np
import pytest
from scipy.spatial.transform import Rotation as Rot

from gesture_os.datasets import bham_thumb as T


def _synthetic(n=400, um=(0.2, 0.1, 1.0), ui=(-0.15, 0.05, 1.0), noise=0.0, seed=0, ab_axis=None):
    """Palm fixed; MC rotates about the CMC (2 DOF); Prox about MCP axis um; Dist about IP axis ui (static = identity).
    Returns marker arrays (N, M, 3), templates, ground-truth axes and centres."""
    rng = np.random.default_rng(seed)
    um, ui = np.array(um) / np.linalg.norm(um), np.array(ui) / np.linalg.norm(ui)
    c_cmc, c_mcp, c_ip = np.array([0.03, 0.03, 0.0]), np.array([0.05, 0.07, 0.01]), np.array([0.06, 0.10, 0.015])
    tpl = {"palm": rng.normal(0, 0.02, (7, 3)) + [0, 0.06, 0.01], "MC": rng.normal(0, 0.006, (6, 3)) + (c_cmc + c_mcp) / 2 + [0, 0, 0.008],
           "Prox": rng.normal(0, 0.004, (3, 3)) + (c_mcp + c_ip) / 2 + [0, 0, 0.007], "Dist": rng.normal(0, 0.004, (3, 3)) + c_ip + [0, 0.01, 0.006]}
    t = np.linspace(0, 6 * math.pi, n)
    a1, a2 = 0.4 * np.sin(t), 0.3 * np.sin(0.7 * t + 1)
    qm, qi = 0.5 + 0.5 * np.sin(1.3 * t), 0.6 + 0.6 * np.sin(1.1 * t + 0.4)
    qa = 0.2 * np.sin(0.5 * t) if ab_axis is not None else np.zeros(n)
    X = []
    for k in range(n):
        Rmc = Rot.from_rotvec([0, 0, a1[k]]) * Rot.from_rotvec([a2[k], 0, 0])
        Rm = Rot.from_rotvec(qm[k] * um)
        if ab_axis is not None:
            Rm = Rot.from_rotvec(qa[k] * np.array(ab_axis) / np.linalg.norm(ab_axis)) * Rm
        Ri = Rot.from_rotvec(qi[k] * ui)
        P = lambda R, c, x: R.apply(x - c) + c
        mc = P(Rmc, c_cmc, tpl["MC"])
        prox = P(Rmc, c_cmc, P(Rm, c_mcp, tpl["Prox"]))
        dist = P(Rmc, c_cmc, P(Rm, c_mcp, P(Ri, c_ip, tpl["Dist"])))
        X.append(np.concatenate([tpl["palm"], mc, prox, dist]))
    X = np.array(X) + rng.normal(0, noise, (n, 19, 3))
    idx = {"palm": list(range(7)), "MC": list(range(7, 13)), "Prox": list(range(13, 16)), "Dist": list(range(16, 19))}
    return X, tpl, idx, um, ui, (c_cmc, c_mcp, c_ip)


def _poses(X, tpl, idx):
    return {g: T.segment_poses(X, idx[g], tpl[g]) for g in idx}


def test_kabsch_and_missing_marker_mask():
    X, tpl, idx, *_ = _synthetic(50)
    X[5, idx["Prox"][0]] = np.nan
    X[6, idx["Prox"][:2]] = np.nan                     # only one Prox marker left -> pose invalid, never filled
    P = _poses(X, tpl, idx)
    assert P["Prox"]["valid"][5] and P["Prox"]["n_markers"][5] == 2 or not P["Prox"]["valid"][5]
    assert not P["Prox"]["valid"][6] and np.isnan(P["Prox"]["R"][6]).all()
    assert np.nanmax(P["MC"]["rms"]) < 1e-12


def test_hinge_axis_recovered_and_explained_fraction():
    X, tpl, idx, um, ui, _ = _synthetic(400)
    P = _poses(X, tpl, idx)
    Rm, _ = T.relative(P["MC"], P["Prox"]); Ri, _ = T.relative(P["Prox"], P["Dist"])
    hm, hi = T.hinge_axis(Rm), T.hinge_axis(Ri)
    assert abs(abs(hm["axis"] @ um) - 1) < 1e-9 and abs(abs(hi["axis"] @ ui) - 1) < 1e-9
    assert hm["explained"] > 0.999999 and hm["off_axis_rms_deg"] < 1e-6


def test_score_centre_two_dof_joint_and_hinge_gauge():
    X, tpl, idx, um, ui, (c_cmc, c_mcp, c_ip) = _synthetic(400)
    P = _poses(X, tpl, idx)
    cmc = T.score_centre(P["palm"], P["MC"])
    assert np.allclose(cmc["c_parent"], c_cmc, atol=1e-8) and cmc["rms_m"] < 1e-9      # 2-DOF: centre determined
    mcp = T.score_centre(P["MC"], P["Prox"])
    assert mcp["rms_m"] < 1e-9
    off = mcp["c_parent"] - c_mcp                                                     # hinge: only along the axis is free
    assert np.linalg.norm(off - (off @ um) * um) < 1e-8
    assert mcp["condition"] > 1e6


def test_cmc_coupling_detected():
    rng = np.random.default_rng(1)
    n = 300
    fl, ab = rng.uniform(-0.6, 0.6, n), rng.uniform(-0.4, 0.4, n)
    axial, flex_axis = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
    R = np.array([(Rot.from_rotvec(f * flex_axis) * Rot.from_rotvec([a, 0, 0]) * Rot.from_rotvec(0.8 * f * axial)).as_matrix() for f, a in zip(fl, ab)])
    d = T.cmc_decomposition(R, axial, flex_axis)
    assert d["coupling_slope"] == pytest.approx(0.8, abs=0.1) and d["coupling_r2"] > 0.9
    R0 = np.array([(Rot.from_rotvec(f * flex_axis) * Rot.from_rotvec([a, 0, 0])).as_matrix() for f, a in zip(fl, ab)])
    assert abs(T.cmc_decomposition(R0, axial, flex_axis)["coupling_slope"]) < 0.1


def test_hinge_models_rank_and_parallel_constraint():
    X, tpl, idx, um, ui, _ = _synthetic(300)
    P = _poses(X, tpl, idx)
    Rm, _ = T.relative(P["MC"], P["Prox"]); Ri, _ = T.relative(P["Prox"], P["Dist"])
    F = np.eye(3)
    beff = T.HingeModels("Beff", F).fit(Rm, Ri)
    c = T.HingeModels("C", F).fit(Rm, Ri)
    assert beff["rms_deg"] < 0.05                     # free axes reproduce exact hinges
    assert c["rms_deg"] > 1.0                         # MCP/IP truly non-parallel: the parallel/perpendicular structure misfits
    m = T.HingeModels("Beff", F)
    um_fit, ui_fit, _ = m.axes(beff["params"])
    assert abs(abs(um_fit @ um) - 1) < 1e-4 and abs(abs(ui_fit @ ui) - 1) < 1e-4


def test_eeff_extra_dof_only_helps_when_present():
    X, tpl, idx, *_ = _synthetic(300, ab_axis=(1.0, 0.0, 0.0))
    P = _poses(X, tpl, idx)
    Rm, _ = T.relative(P["MC"], P["Prox"]); Ri, _ = T.relative(P["Prox"], P["Dist"])
    F = np.eye(3)
    assert T.HingeModels("Eeff", F).fit(Rm, Ri)["rms_deg"] < T.HingeModels("Beff", F).fit(Rm, Ri)["rms_deg"] - 1.0


def test_ik_artefact_screen():
    cols = ["time", "cmc_flexion", "cmc_abduction", "mp_flexion", "ip_flexion"]
    ik = np.zeros((50, 5)); ik[:, 1] = np.linspace(-10, 10, 50); ik[30, 1] = -131.0
    r = T.ik_artefacts(ik, cols)
    assert r["cmc_flexion"]["flagged"] and r["cmc_flexion"]["min"] == -131.0 and not r["mp_flexion"]["flagged"]


def test_cmc_models_recover_coupling_and_canonical_has_none():
    rng = np.random.default_rng(4)
    P = np.eye(3); a0 = np.array([0.3, 1.0, 0.1]); a0 /= np.linalg.norm(a0)
    n, e0 = P[:, 2], P[:, 0]
    f, b = rng.uniform(-0.5, 0.7, 50), rng.uniform(-0.3, 0.5, 50)
    R0 = Rot.from_rotvec([0.1, -0.2, 0.05]).as_matrix()
    mk = lambda k: np.array([Rot.from_rotvec(fi * n).as_matrix() @ Rot.from_rotvec(bi * e0).as_matrix() @ R0 @ Rot.from_rotvec(k * fi * a0).as_matrix()
                             for fi, bi in zip(f, b)])
    Rk = mk(0.8)
    fitK = T.CmcModels("K", P, a0).fit(Rk)
    fitK0 = T.CmcModels("K0", P, a0).fit(Rk)
    assert fitK["k"] == pytest.approx(0.8, abs=0.05) and fitK["rms_deg"] < 0.3
    assert fitK0["rms_deg"] > fitK["rms_deg"] + 1.0
    fit0 = T.CmcModels("K", P, a0).fit(mk(0.0))
    assert abs(fit0["k"]) < 0.05


def test_left_right_mirror_pipeline_recovers_same_coupling():
    """End-to-end chirality check: a right hand with known CMC coupling and its exact mirror image (a left hand) must give
    the same k after the pipeline's hand decision + explicit reflection + palm frame + K fit."""
    rng = np.random.default_rng(7)
    n = 40
    stat = {"Radius": [0.02, 0.0, 0.0], "Ulna": [-0.02, 0.0, 0.0], "2DistMC": [0.025, 0.09, 0.0], "3DistMC": [0.005, 0.095, 0.0],
            "4DistMC": [-0.012, 0.09, 0.0], "5DistMC": [-0.028, 0.08, 0.0], "2ProxMC": [0.02, 0.03, 0.0], "3ProxMC": [0.0, 0.03, 0.0],
            "4ProxMC": [-0.015, 0.03, 0.0]}
    stat = {k: np.array(v) for k, v in stat.items()}
    c_cmc = np.array([0.03, 0.02, 0.01]); a0 = np.array([0.5, 0.8, 0.1]); a0 /= np.linalg.norm(a0)
    mc_local = rng.normal(0, 0.006, (6, 3)) + c_cmc + 0.02 * a0 + [0, 0, 0.006]
    dist_local = rng.normal(0, 0.004, (3, 3)) + c_cmc + 0.07 * a0 + [0, 0, 0.004]
    f, b = np.linspace(-0.2, 0.7, n), 0.3 * np.sin(np.linspace(0, 6, n)) + 0.2        # abduction > 0 moves the thumb palmar
    k_true = 0.8
    def frames(mirror):
        out = []
        for fi, bi in zip(f, b):
            R = (Rot.from_rotvec(fi * np.array([0, 0, 1.0])) * Rot.from_rotvec(bi * np.array([1.0, 0, 0])) * Rot.from_rotvec(k_true * fi * a0)).as_matrix()
            mc = (mc_local - c_cmc) @ R.T + c_cmc
            ds = (dist_local - c_cmc) @ R.T + c_cmc
            pts = {**stat, **{f"1MC{i+1}": mc[i] for i in range(6)}, **{f"1Dist{i+1}": ds[i] for i in range(3)}}
            out.append({k: (v * [-1, 1, 1] if mirror else v) for k, v in pts.items()})
        static = {k: (v * [-1, 1, 1] if mirror else v) for k, v in {**stat, **{f"1MC{i+1}": mc_local[i] for i in range(6)},
                                                                       **{f"1Dist{i+1}": dist_local[i] for i in range(3)}}.items()}
        return static, out
    ks = {}
    for mirror in (False, True):
        static, seq = frames(mirror)
        P = T.palm_frame(static)
        dz = np.mean([(np.mean([fr[f"1Dist{i+1}"] for i in range(3)], axis=0) - np.mean([static[f"1Dist{i+1}"] for i in range(3)], axis=0)) @ P[:, 2] for fr in seq])
        refl = dz < 0
        assert refl == mirror                                    # hand decision: the mirrored hand is detected as left
        S = np.array([-1.0, 1, 1]) if refl else np.ones(3)
        static = {k: v * S for k, v in static.items()}; seq = [{k: v * S for k, v in fr.items()} for fr in seq]
        P = T.palm_frame(static)
        names = [f"1MC{i+1}" for i in range(6)]
        tpl = np.array([static[k] for k in names]); palm_names = T.GROUPS["palm"]
        ptpl = np.array([static[k] for k in palm_names])
        Xp = np.array([[fr[k] for k in palm_names] for fr in seq]); Xm = np.array([[fr[k] for k in names] for fr in seq])
        pp = T.segment_poses(Xp, list(range(len(palm_names))), ptpl); pm = T.segment_poses(Xm, list(range(6)), tpl)
        Rr, _ = T.relative(pp, pm)
        ax = a0                                                  # data are back in canonical (right-hand) coordinates
        ks[mirror] = T.CmcModels("K", P, ax).fit(Rr, starts=1)["k"]
    assert ks[False] == pytest.approx(k_true, abs=0.08)
    assert ks[True] == pytest.approx(ks[False], abs=0.08)        # same anatomy -> same k after reflection
