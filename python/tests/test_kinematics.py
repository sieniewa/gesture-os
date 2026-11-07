import math
import numpy as np
import pytest
from gesture_os.rotations import MIRROR_X, rot

FINGERS = ["index", "middle", "ring", "pinky"]


def rand_q(model, rng):
    return {n: float(rng.uniform(*model.spec.limits[n])) for n in model.joint_names}


def test_neutral_fingers_straight_in_palm_plane(model):
    L = model.forward(model.preset("neutral")).landmarks
    for base in (5, 9, 13, 17):
        pts = L[base:base + 4]
        assert np.allclose(pts[:, 2], 0, atol=1e-12)  # z = 0 (palm plane)
        d = np.diff(pts, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        assert np.allclose(d, d[0], atol=1e-12)        # collinear
        assert d[0][1] > 0.95                            # points distally


def test_segment_lengths_preserved(model):
    rng = np.random.default_rng(0)
    ref = model.segment_lengths(model.forward(model.preset("neutral")))
    for i in range(200):
        res = model.forward(rand_q(model, rng), "left" if i % 2 else "right", wrist_enabled=True)
        got = model.segment_lengths(res)
        assert got.keys() == ref.keys()
        for k in ref:
            assert got[k] == pytest.approx(ref[k], abs=1e-12)


def test_segment_lengths_match_spec(model):
    res = model.forward(model.preset("fist"))
    for ch in model.spec.chains:
        idx = [ch["base_landmark"]] + [lk["landmark"] for lk in ch["links"]]
        for k, lk in enumerate(ch["links"]):
            assert np.linalg.norm(res.landmarks[idx[k + 1]] - res.landmarks[idx[k]]) == pytest.approx(lk["length"], abs=1e-12)


def test_calibration_scale(model):
    a = model.forward(model.preset("point")).landmarks
    b = model.forward(model.preset("point"), calibration={"scale": 1.1}).landmarks
    assert np.allclose(b, 1.1 * a, atol=1e-12)


@pytest.mark.parametrize("finger", FINGERS)
@pytest.mark.parametrize("joint", ["mcp_flex", "pip_flex", "dip_flex"])
def test_positive_flexion_moves_tip_palmar(model, finger, joint):
    tip = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}[finger]
    q = model.preset("neutral")
    q[f"{finger}_{joint}"] = 0.5
    L = model.forward(q).landmarks
    L0 = model.forward(model.preset("neutral")).landmarks
    assert L[tip][2] > L0[tip][2] + 1e-3          # toward +Z = palmar
    assert L[tip][1] < L0[tip][1]                  # tip comes back proximally


def test_pip_dip_flexion_planar(model):
    """PIP/DIP are hinges: with abduction fixed they keep the finger in one plane."""
    q = model.preset("neutral")
    q.update(index_mcp_abd=0.2, index_mcp_flex=0.4, index_pip_flex=1.2, index_dip_flex=0.7)
    L = model.forward(q).landmarks[5:9]
    n = np.cross(L[1] - L[0], L[2] - L[1])
    assert abs(np.dot(n / np.linalg.norm(n), L[3] - L[2])) < 1e-12


@pytest.mark.parametrize("finger,expected_sign", [("index", +1), ("middle", +1), ("ring", -1), ("pinky", -1)])
def test_abduction_direction(model, finger, expected_sign):
    """Positive MCP abduction = away from the middle finger (middle: radial). +X is radial for the right hand."""
    tip = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}[finger]
    q = model.preset("neutral")
    q[f"{finger}_mcp_abd"] = 0.3
    dx = model.forward(q).landmarks[tip][0] - model.forward(model.preset("neutral")).landmarks[tip][0]
    assert np.sign(dx) == expected_sign and abs(dx) > 5e-3


def test_spread_preset_increases_tip_spacing(model):
    def spacing(p):
        L = model.forward(model.preset(p)).landmarks
        return np.linalg.norm(L[8] - L[20])
    assert spacing("spread") > spacing("open") + 0.02


def test_left_is_mirror_of_right(model):
    rng = np.random.default_rng(1)
    for _ in range(50):
        q = rand_q(model, rng)
        R = model.forward(q, "right", True)
        Lh = model.forward(q, "left", True)
        assert np.allclose(Lh.landmarks, (MIRROR_X @ R.landmarks.T).T, atol=1e-14)
        for name, (Rm, _) in Lh.frames.items():
            assert np.linalg.det(Rm) == pytest.approx(1.0, abs=1e-12), name
            assert np.allclose(Rm.T @ Rm, np.eye(3), atol=1e-12)


def test_chirality(model):
    """Right hand: thumb on +X; left hand: thumb on -X (palm frame, neutral)."""
    q = model.preset("neutral")
    assert model.forward(q, "right").landmarks[4][0] > 0.02
    assert model.forward(q, "left").landmarks[4][0] < -0.02
    # the (index MCP - pinky MCP) x (middle MCP - wrist) triple product flips with handedness
    def chir(L): return np.dot(np.cross(L[5] - L[17], L[9] - L[0]), [0, 0, 1])
    assert np.sign(chir(model.forward(q, "right").landmarks)) == -np.sign(chir(model.forward(q, "left").landmarks))


def test_wrist_disabled_equals_zero_wrist(model):
    q = model.preset("fist")
    a = model.forward(q, wrist_enabled=False).landmarks
    q2 = dict(q, wrist_flex=0.0, wrist_dev=0.0)
    assert np.allclose(model.forward(q2, wrist_enabled=True).landmarks, a, atol=1e-15)


def test_wrist_transform(model):
    q = dict(model.preset("open"), wrist_flex=0.6, wrist_dev=0.25)
    base = model.forward(model.preset("open"))
    res = model.forward(q, wrist_enabled=True)
    Rw = rot("x", 0.6) @ rot("z", -0.25)
    assert np.allclose(res.frames["palm"][0], Rw, atol=1e-14)
    assert np.allclose(res.landmarks, (Rw @ base.landmarks.T).T, atol=1e-14)  # rigid about wrist landmark
    assert np.allclose(res.landmarks[0], 0)
    flex = model.forward(dict(model.preset("open"), wrist_flex=0.5, wrist_dev=0.0), wrist_enabled=True).landmarks
    assert flex[9][2] > 0.03                         # flexion -> palmar
    dev = model.forward(dict(model.preset("open"), wrist_flex=0.0, wrist_dev=0.3), wrist_enabled=True).landmarks
    assert dev[9][0] > base.landmarks[9][0] + 0.01   # radial deviation -> +X (right hand)


def test_missing_joint_invalidates_downstream_only(model):
    q = model.preset("fist")
    q["index_pip_flex"] = None
    res = model.forward(q)
    assert res.valid[5] and res.valid[6] and not res.valid[7] and not res.valid[8]
    assert np.isnan(res.landmarks[7]).all() and np.isnan(res.landmarks[8]).all()
    assert res.valid[[0, 1, 2, 3, 4, 9, 10, 11, 12]].all()
    del q["thumb_ip_flex"]
    res = model.forward(q)
    assert res.valid[3] and not res.valid[4]


def test_missing_wrist_invalidates_hand_when_enabled(model):
    q = dict(model.preset("open"), wrist_flex=None, wrist_dev=0.0)
    res = model.forward(q, wrist_enabled=True)
    assert res.valid[0] and not res.valid[1:].any()
    assert model.forward(q, wrist_enabled=False).valid.all()


def test_ring_frame_on_proximal_phalanx(model):
    res = model.forward(model.preset("point"))
    _, p = res.frames["ring"]
    assert np.allclose(p, 0.5 * (res.landmarks[5] + res.landmarks[6]), atol=1e-14)


def test_root_transform(model):
    root = {"position": [0.1, -0.2, 0.3], "quaternion_wxyz": [math.cos(0.4), 0, math.sin(0.4), 0]}
    a = model.forward(model.preset("pinch"))
    b = model.forward(model.preset("pinch"), root=root)
    Rr = rot("y", 0.8)
    assert np.allclose(b.landmarks, (Rr @ a.landmarks.T).T + root["position"], atol=1e-14)
