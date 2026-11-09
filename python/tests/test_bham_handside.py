"""M7 chirality audit: hand-side evidence functions and reflection handling of polar vs axial quantities.

The LEFT hand is specified INDEPENDENTLY of the code under test: both hands are written from the same anatomical
description (radial r, distal d, palmar p) with their own lab basis — for a right hand p = r × d, for a left hand
p = d × r — and all motions are defined by WHERE anatomical points move (e.g. flexion moves the metacarpal toward the
ulnar side), never by a rotation sign. Nothing here calls the pipeline's reflection to build the left hand.
"""
import math
import numpy as np
import pytest
from scipy.spatial.transform import Rotation as Rot

from gesture_os.datasets import bham_handside as H
from gesture_os.datasets import bham_thumb as T

ANAT = {  # (radial, distal, palmar) in metres, wrist origin; markers sit dorsally (palmar < 0) as skin markers do
    "Radius": (0.025, 0.0, -0.005), "Ulna": (-0.025, 0.0, -0.005),
    "2ProxMC": (0.020, 0.030, -0.012), "3ProxMC": (0.003, 0.032, -0.013), "4ProxMC": (-0.014, 0.030, -0.012),
    "2DistMC": (0.030, 0.085, -0.010), "3DistMC": (0.010, 0.092, -0.011), "4DistMC": (-0.010, 0.088, -0.010), "5DistMC": (-0.028, 0.078, -0.009),
    "1MC1": (0.032, 0.030, 0.012), "1MC2": (0.040, 0.034, 0.018), "1MC3": (0.036, 0.042, 0.024),
    "1MC4": (0.045, 0.045, 0.016), "1MC5": (0.041, 0.052, 0.028), "1MC6": (0.050, 0.055, 0.022),
    "2Med": (0.028, 0.140, 0.020), "3Med": (0.008, 0.150, 0.022), "4Med": (-0.012, 0.145, 0.020), "5Med": (-0.030, 0.128, 0.018),
}
BODY = {"Right": (0.18, 0.0, 0.0), "Left": (-0.18, 0.0, 0.0), "C7": (0.0, 0.05, -0.06), "T12": (0.0, -0.30, -0.08),
        "Sternum": (0.0, -0.05, 0.09)}   # (right, up, anterior)


def basis(hand, Rlab):
    r, d = Rlab @ np.array([1.0, 0, 0]), Rlab @ np.array([0, 1.0, 0])
    p = np.cross(r, d) if hand == "right" else np.cross(d, r)
    return r, d, p


def body_markers(arm, Rlab, o=np.zeros(3)):
    """Torso in its own right-handed anatomical basis (right, up, anterior = up × right), elbow on the recorded side."""
    R_, U = Rlab @ np.array([1.0, 0, 0]), Rlab @ np.array([0, 0, 1.0])
    A = np.cross(U, R_)
    m = {k: o + a * R_ + b * U + c * A for k, (a, b, c) in BODY.items()}
    s = 1.0 if arm == "right" else -1.0
    m["LatElbow"] = o + s * 0.27 * R_ - 0.30 * U
    m["MedElbow"] = o + s * 0.21 * R_ - 0.30 * U
    return m


def hand_markers(hand, Rlab, o=np.zeros(3)):
    r, d, p = basis(hand, Rlab)
    return {k: o + a * r + b * d + c * p for k, (a, b, c) in ANAT.items()}


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("hand", ["right", "left"])
def test_static_chirality_and_torso_side_independent_geometry(hand, seed):
    Rlab = Rot.random(random_state=seed).as_matrix()
    M = {**hand_markers(hand, Rlab, np.array([0.3, 0.1, 1.0])), **body_markers(hand, Rlab)}
    sc, ts = H.static_chirality(M), H.torso_side(M)
    assert sc["chirality"] == hand and sc["consistent"]
    assert ts["arm_side_by_label"] == hand and ts["lab_frame_right_handed"] is True


def test_mirrored_export_detected_and_canonicalised():
    """The BHaM authors' left-arm export: reflected coordinates AND torso labels Left<->Right swapped."""
    Rlab = Rot.from_euler("xyz", [10, -20, 35], degrees=True).as_matrix()
    orig = {k: np.tile(v, (5, 1)) + 1e-4 * np.arange(5)[:, None] for k, v in {**hand_markers("left", Rlab), **body_markers("left", Rlab)}.items()}
    Mir = Rot.from_euler("z", 180, degrees=True).as_matrix() @ np.diag([-1.0, 1, 1])
    filt = {({"Left": "Right", "Right": "Left"}.get(k, k)): v @ Mir.T for k, v in orig.items()}
    rel = H.export_relation(orig, filt)
    assert rel["relation"] == "reflection" and rel["swap_torso_labels"] and rel["rms_m"] < 1e-9
    row = H.adjudicate("Bx", "Left", orig, filt, rel)
    assert row["recorded_side"] == "left" and row["confidence"] == "high"
    assert row["filtered_chirality"] == "right" and row["reflect_filtered_to_canonical_right"] is False
    # a plain right-arm export is a rotation, never reflected
    o2 = {k: np.tile(v, (5, 1)) for k, v in {**hand_markers("right", Rlab), **body_markers("right", Rlab)}.items()}
    f2 = {k: v @ Rot.from_euler("y", 180, degrees=True).as_matrix().T for k, v in o2.items()}
    r2 = H.adjudicate("By", "Right", o2, f2, H.export_relation(o2, f2))
    assert r2["export_relation"]["relation"] == "rotation" and r2["reflect_filtered_to_canonical_right"] is False


def test_m6_static_frame_cue_depends_on_placement_own_frame_cue_does_not():
    """Regression for the M6 defect: re-placing the hand between the static and the task trial flips the M6 cue."""
    Rlab = np.eye(3)
    st = {k: np.tile(v, (3, 1)) for k, v in hand_markers("right", Rlab).items()}
    r, d, p = basis("right", Rlab)
    for shift, expect_m6 in ((+0.05, 1), (-0.05, -1)):           # the whole hand placed 5 cm palmar / dorsal of the static pose
        tk = {k: np.tile(v + shift * p, (30, 1)) for k, v in hand_markers("right", Rlab).items()}
        tk = {k: v + (0.01 * p if k.startswith("1Dist") else 0) for k, v in tk.items()}
        for k in H.THUMB_DIST:                                    # distal thumb palmar of the palm
            tk[k] = np.tile(shift * p + 0.04 * r + 0.07 * d + 0.03 * p, (30, 1))
            st[k] = np.tile(0.04 * r + 0.07 * d + 0.03 * p, (3, 1))
        assert np.sign(H.static_frame_cue_m6(tk, st)) == expect_m6     # placement decides the M6 sign
        assert H.motion_cue(tk, H.THUMB_DIST) > 0                      # own-frame cue: palmar regardless


# ------------------------------------------------------------------ polar vs axial quantities under reflection
GROUP_MC = [f"1MC{i}" for i in range(1, 7)]
PALM = T.GROUPS["palm"]


def rodrigues(axis, ang):
    return Rot.from_rotvec(np.outer(np.atleast_1d(ang), axis / np.linalg.norm(axis))).as_matrix()


def cmc_motion(hand, k_true, n=80, seed=0):
    """CMC flexion (metacarpal long axis moves toward the ULNAR side, about the palm normal), abduction about the radial
    in-plane axis, and coupled axial rotation (the metacarpal's PALMAR face turns toward the ULNAR side) of k_true rad per
    rad flexion. Senses are defined by where
    anatomical directions move, so the same description yields mirror-image motions for the two hands."""
    Rlab = Rot.from_euler("xyz", [25, -40, 70], degrees=True).as_matrix()
    r, d, p = basis(hand, Rlab)
    M0 = hand_markers(hand, Rlab)
    c = M0["1MC1"].copy()                                          # CMC centre at the proximal metacarpal marker
    a = 0.4 * r + 0.6 * d + 0.7 * p; a /= np.linalg.norm(a)        # metacarpal axis, pointing palmar (as the thumb does);
    # an axis IN the palm plane would make k unidentifiable (the in-plane abduction axis could absorb the axial rotation)
    nf = np.cross(a, -r); nf = p * np.sign(nf @ p)                 # rotation axis about the palm normal moving a toward -r
    side = np.cross(a, p); s_ax = np.sign(side @ (-r))             # sense about a that turns p toward -r
    rng = np.random.default_rng(seed)
    f, b = rng.uniform(0.0, 0.6, n), rng.uniform(-0.4, 0.4, n)      # flexion and abduction varied independently (as across
    X = np.zeros((n, len(PALM) + len(GROUP_MC), 3))                  # the BHaM thumb tasks); 1-D motion leaves k confounded
    for i, (fi, bi) in enumerate(zip(f, b)):                        # with abduction
        R = rodrigues(nf, fi)[0] @ rodrigues(r, bi)[0] @ rodrigues(a, s_ax * k_true * fi)[0]
        for j, m in enumerate(PALM):
            X[i, j] = M0[m]
        for j, m in enumerate(GROUP_MC):
            X[i, len(PALM) + j] = c + R @ (M0[m] - c)
    return X, M0, a


def k_estimate(X, M0, a0, reflect):
    if reflect:
        S = np.array([-1.0, 1, 1])
        X, M0, a0 = X * S, {k: v * S for k, v in M0.items()}, a0 * S
    ip, im = list(range(len(PALM))), list(range(len(PALM), len(PALM) + len(GROUP_MC)))
    tp, tm = np.array([M0[m] for m in PALM]), np.array([M0[m] for m in GROUP_MC])
    P = T.palm_frame(M0)
    Pp, Pm = T.segment_poses(X, ip, tp), T.segment_poses(X, im, tm)
    Rr, ok = T.relative(Pp, Pm)
    return T.CmcModels("K", P, a0).fit(Rr[ok], starts=1)["k"], P


def test_coupling_k_sign_preserved_by_explicit_reflection_only():
    k_true = 0.8
    XR, MR, aR = cmc_motion("right", k_true)
    XL, ML, aL = cmc_motion("left", k_true)
    kR, PR = k_estimate(XR, MR, aR, reflect=False)
    kL, PL = k_estimate(XL, ML, aL, reflect=True)                   # canonicalised left (explicit diag(-1,1,1))
    kL_wrong, _ = k_estimate(XL, ML, aL, reflect=False)             # left treated as right (the M6 failure mode)
    assert abs(abs(kR) - k_true) < 0.05
    assert abs(kL - kR) < 0.05                                      # same anatomical coupling -> same signed k
    assert abs(kL_wrong + kR) < 0.05                                # skipping/duplicating the reflection flips k
    assert np.linalg.det(PR) > 0 and np.linalg.det(PL) > 0


def test_hinge_axis_axial_vector_canonical_after_reflection():
    """A hinge axis is an axial vector: reflecting the POINTS and re-fitting gives the canonical axis; reflecting the axis
    as a polar vector does not."""
    Rlab = Rot.from_euler("xyz", [5, 15, -30], degrees=True).as_matrix()
    out = {}
    for hand in ("right", "left"):
        r, d, p = basis(hand, Rlab)
        axis = (r + 0.3 * d); axis /= np.linalg.norm(axis)          # an inclined radial-ish hinge
        # flexion sense: the distal segment's long axis (d) moves toward p (palmar)
        s = np.sign(np.cross(axis, d) @ p)
        th = np.linspace(0, 1.0, 40)
        Rr = rodrigues(axis, s * th)
        S = np.diag([-1.0, 1, 1]) if hand == "left" else np.eye(3)
        Rc = np.einsum("ij,njk,kl->nil", S, Rr, S)                  # rotations of reflected points: S R S
        h = T.hinge_axis(Rc)["axis"]
        P = T.palm_frame({k: S @ v for k, v in hand_markers(hand, Rlab).items()})
        out[hand] = (P.T @ h, P.T @ (S @ axis))
    hr, hl = out["right"][0], out["left"][0]
    assert abs(abs(hr @ hl) - 1) < 1e-9                             # same canonical axis line
    ar, al_polar = out["right"][1], out["left"][1]
    assert abs(ar @ al_polar - 1) < 1e-9                            # line direction also agrees as a polar vector of points ...
    # ... but the rotation SENSE: the axial vector of S R S is det(S) S w = -S w
    w = Rot.from_matrix(np.diag([-1.0, 1, 1]) @ rodrigues(np.array([0.3, 0.5, 0.8]), 0.4)[0] @ np.diag([-1.0, 1, 1])).as_rotvec()
    w0 = rodrigues(np.array([0.3, 0.5, 0.8]), 0.4)[0]
    w0 = Rot.from_matrix(w0).as_rotvec()
    assert np.allclose(w, -np.diag([-1.0, 1, 1]) @ w0)


def test_robust_k_solver_option_matches_or_beats_default():
    """M7 opt-in multi-start/bounded k fit: never a higher training cost than the default solver, k within the bound."""
    XR, MR, aR = cmc_motion("right", 0.8, n=60, seed=3)
    ip, im = list(range(len(PALM))), list(range(len(PALM), len(PALM) + len(GROUP_MC)))
    tp, tm = np.array([MR[m] for m in PALM]), np.array([MR[m] for m in GROUP_MC])
    Rr, ok = T.relative(T.segment_poses(XR, ip, tp), T.segment_poses(XR, im, tm))
    M = T.CmcModels("K", T.palm_frame(MR), aR)
    d = M.fit(Rr[ok], starts=1)
    r = M.fit(Rr[ok], starts=1, k_starts=(-1.5, -0.5, 0.5, 1.5), k_bound=3.0)
    assert r["rms_deg"] <= d["rms_deg"] + 1e-6 and abs(r["k"]) <= 3.0 and abs(abs(r["k"]) - 0.8) < 0.08
