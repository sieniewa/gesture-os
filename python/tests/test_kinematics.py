import math
import numpy as np
import pytest
from gesture_os.rotations import MIRROR_X, rot

FINGERS = ["index", "middle", "ring", "pinky"]
TIP = {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}


def rand_q(model, rng):
    return {n: float(rng.uniform(*model.spec.visualization_bounds[n])) for n in model.joint_names}


def neutral(model, **kw):
    q = model.preset("neutral"); q.update(kw); return q


def test_neutral_fingers_straight_in_palm_plane(model):
    L = model.forward(model.preset("neutral")).landmarks
    for base in (5, 9, 13, 17):
        pts = L[base:base + 4]
        assert np.allclose(pts[:, 2], 0, atol=1e-12)
        d = np.diff(pts, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
        assert np.allclose(d, d[0], atol=1e-12) and d[0][1] > 0.95


def test_segment_lengths_preserved(model):
    rng = np.random.default_rng(0)
    ref = model.segment_lengths(model.forward(model.preset("neutral")))
    for i in range(200):
        got = model.segment_lengths(model.forward(rand_q(model, rng), "left" if i % 2 else "right", wrist_enabled=True))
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


# ---------------------------------------------------------------- finger conventions
@pytest.mark.parametrize("finger", FINGERS)
@pytest.mark.parametrize("joint", ["mcp_flex", "pip_flex", "dip_flex"])
def test_positive_flexion_moves_tip_palmar(model, finger, joint):
    L0 = model.forward(model.preset("neutral")).landmarks
    L = model.forward(neutral(model, **{f"{finger}_{joint}": 0.5})).landmarks
    assert L[TIP[finger]][2] > L0[TIP[finger]][2] + 1e-3 and L[TIP[finger]][1] < L0[TIP[finger]][1]


def test_pip_dip_flexion_planar(model):
    q = neutral(model, index_mcp_abd=0.2, index_mcp_flex=0.4, index_pip_flex=1.2, index_dip_flex=0.7)
    L = model.forward(q).landmarks[5:9]
    n = np.cross(L[1] - L[0], L[2] - L[1])
    assert abs(np.dot(n / np.linalg.norm(n), L[3] - L[2])) < 1e-12


@pytest.mark.parametrize("finger", ["index", "middle", "ring", "pinky"])
@pytest.mark.parametrize("hand", ["right", "left"])
def test_signed_abduction_is_ulnar_positive_for_every_finger(model, finger, hand):
    """Legacy v0.2 signed MCP rotation (model >= 0.5.0): positive q moves the tip toward the little finger."""
    L0 = model.forward(model.preset("neutral"), hand).landmarks
    L = model.forward(neutral(model, **{f"{finger}_mcp_abd": 0.3}), hand).landmarks
    toward_little = L0[17] - L0[5]
    toward_little /= np.linalg.norm(toward_little)
    assert np.dot(L[TIP[finger]] - L0[TIP[finger]], toward_little) > 5e-3


def test_spread_preset_increases_tip_spacing(model):
    sp = lambda p: np.linalg.norm(model.forward(model.preset(p)).landmarks[8] - model.forward(model.preset(p)).landmarks[20])
    assert sp("spread") > sp("open") + 0.02


# ---------------------------------------------------------------- thumb conventions (PROPOSED axes)
def test_thumb_neutral_lies_in_palm_plane_along_legacy_direction(model):
    L = model.forward(model.preset("neutral")).landmarks
    d = np.array([0.030, 0.021, 0.0]); d /= np.linalg.norm(d)
    for i in (2, 3, 4):
        v = L[i] - L[1]
        assert np.allclose(v / np.linalg.norm(v), d, atol=1e-12)


def test_thumb_cmc_flexion_moves_within_palm_plane_toward_ulnar(model):
    L0 = model.forward(model.preset("neutral")).landmarks
    L = model.forward(neutral(model, thumb_cmc_flex=0.6)).landmarks
    assert np.allclose(L[1:5, 2], L0[1:5, 2], atol=1e-12)        # stays in plane (z unchanged)
    assert L[4][0] < L0[4][0] - 0.02                              # toward ulnar (-X, right hand)
    Lm = model.forward(neutral(model, thumb_cmc_flex=-0.4)).landmarks
    assert Lm[4][0] > L0[4][0] or Lm[4][1] < L0[4][1]             # extension: radial / proximal


def test_thumb_cmc_abduction_moves_out_of_palm_plane_palmar(model):
    L0 = model.forward(model.preset("neutral")).landmarks
    L = model.forward(neutral(model, thumb_cmc_abd=0.6)).landmarks
    assert L[4][2] > L0[4][2] + 0.03                              # palmar (+Z)
    d = np.array([0.030, 0.021, 0.0]); d /= np.linalg.norm(d)
    axis = np.cross(d, [0, 0, 1])
    assert abs(np.dot(L[2] - L[1], axis)) < 1e-12                 # rotation about d x Z keeps metacarpal ⟂ axis
    assert model.forward(neutral(model, thumb_cmc_abd=-0.6)).landmarks[4][2] < L0[4][2] - 0.03


@pytest.mark.parametrize("joint", ["thumb_mcp_flex", "thumb_ip_flex"])
def test_thumb_mcp_ip_flexion_parallel_to_cmc_flexion(model, joint):
    L0 = model.forward(model.preset("neutral")).landmarks
    L = model.forward(neutral(model, **{joint: 0.6})).landmarks
    assert np.allclose(L[1:5, 2], L0[1:5, 2], atol=1e-12)        # same plane as CMC flexion
    assert L[4][0] < L0[4][0]                                     # curls toward ulnar side


# ---------------------------------------------------------------- handedness
def test_left_is_explicit_reflection_of_right(model):
    rng = np.random.default_rng(1)
    for _ in range(50):
        q = rand_q(model, rng)
        R = model.forward(q, "right", True, ring_mount={"chain": "index", "link": 0, "offset_fraction": 0.5})
        Lh = model.forward(q, "left", True, ring_mount={"chain": "index", "link": 0, "offset_fraction": 0.5})
        assert np.allclose(Lh.landmarks, (MIRROR_X @ R.landmarks.T).T, atol=1e-14)
        for name, (Rm, pm) in Lh.frames.items():
            Rr, pr = R.frames[name]
            assert np.allclose(Rm, MIRROR_X @ Rr, atol=1e-14)
            assert np.linalg.det(Rm) == pytest.approx(-1.0, abs=1e-12), name   # reflected, not a rotation
            assert np.linalg.det(Rr) == pytest.approx(1.0, abs=1e-12), name
            assert np.allclose(Rm.T @ Rm, np.eye(3), atol=1e-12)
    assert "left-handed" in Lh.frame_chirality and "right-handed" in R.frame_chirality


@pytest.mark.parametrize("hand", ["right", "left"])
def test_palm_x_axis_points_toward_that_hands_thumb(model, hand):
    res = model.forward(model.preset("neutral"), hand)
    x_axis = res.frames["palm"][0][:, 0]
    thumb_side = res.landmarks[1] - res.landmarks[9]
    assert np.dot(x_axis, thumb_side) > 0
    assert np.sign(res.landmarks[4][0]) == (1 if hand == "right" else -1)


# ---------------------------------------------------------------- wrist (PROPOSED order)
def test_wrist_disabled_equals_zero_wrist(model):
    q = model.preset("fist")
    a = model.forward(q, wrist_enabled=False).landmarks
    assert np.allclose(model.forward(dict(q, wrist_flex=0.0, wrist_dev=0.0), wrist_enabled=True).landmarks, a, atol=1e-15)


def test_wrist_matrix_order(model):
    q = dict(model.preset("open"), wrist_flex=0.6, wrist_dev=0.25)
    base = model.forward(model.preset("open"))
    res = model.forward(q, wrist_enabled=True)
    Rw = rot("z", -0.25) @ rot("x", 0.6)        # R = Rz(-radial_dev) @ Rx(flexion)
    assert np.allclose(res.frames["palm"][0], Rw, atol=1e-14)
    assert np.allclose(res.landmarks, (Rw @ base.landmarks.T).T, atol=1e-14)
    assert np.allclose(res.landmarks[0], 0)


@pytest.mark.parametrize("hand", ["right", "left"])
@pytest.mark.parametrize("joint,value,axis,expected", [
    ("wrist_flex", +0.5, 2, +1), ("wrist_flex", -0.5, 2, -1),    # flexion -> palmar (+Z), extension -> dorsal
    ("wrist_dev", +0.3, 0, +1), ("wrist_dev", -0.3, 0, -1),      # radial dev -> toward thumb, ulnar -> away
])
def test_wrist_four_directions_each_hand(model, hand, joint, value, axis, expected):
    q = {**model.preset("open"), "wrist_flex": 0.0, "wrist_dev": 0.0, joint: value}
    L = model.forward(q, hand, wrist_enabled=True).landmarks
    L0 = model.forward(model.preset("open"), hand).landmarks
    delta = L[9][axis] - L0[9][axis]
    if axis == 0:   # "toward the thumb" is +X for right hand, -X for left hand in world coordinates
        thumb_dir = np.sign(L0[4][0])
        assert np.sign(delta) * thumb_dir == expected and abs(delta) > 0.01
    else:
        assert np.sign(delta) == expected and abs(delta) > 0.02


# ---------------------------------------------------------------- validity, ring, root
def test_missing_joint_invalidates_downstream_only(model):
    q = model.preset("fist"); q["index_pip_flex"] = None
    res = model.forward(q)
    assert res.valid[5] and res.valid[6] and not res.valid[7] and not res.valid[8]
    assert np.isnan(res.landmarks[7]).all()
    assert res.valid[[0, 1, 2, 3, 4, 9, 10, 11, 12]].all()
    del q["thumb_ip_flex"]
    res = model.forward(q)
    assert res.valid[3] and not res.valid[4]


def test_missing_wrist_invalidates_hand_when_enabled(model):
    q = dict(model.preset("open"), wrist_flex=None, wrist_dev=0.0)
    assert model.forward(q, wrist_enabled=True).valid.sum() == 1
    assert model.forward(q, wrist_enabled=False).valid.all()


def test_no_ring_frame_unless_hypothetical_mount_given(model):
    assert "R" not in model.forward(model.preset("point")).frames


@pytest.mark.parametrize("chain,link,a,b", [("index", 0, 5, 6), ("ring", 0, 13, 14), ("middle", 1, 10, 11)])
def test_hypothetical_ring_frame_placement(model, chain, link, a, b):
    res = model.forward(model.preset("point"), ring_mount={"chain": chain, "link": link, "offset_fraction": 0.25})
    _, p = res.frames["R"]
    assert np.allclose(p, res.landmarks[a] + 0.25 * (res.landmarks[b] - res.landmarks[a]), atol=1e-14)


def test_ring_frame_absent_when_mount_joint_missing(model):
    q = model.preset("point"); q["ring_mcp_abd"] = None
    assert "R" not in model.forward(q, ring_mount={"chain": "ring", "link": 0, "offset_fraction": 0.5}).frames


def test_root_transform(model):
    root = {"position": [0.1, -0.2, 0.3], "quaternion_wxyz": [math.cos(0.4), 0, math.sin(0.4), 0]}
    a = model.forward(model.preset("pinch"))
    b = model.forward(model.preset("pinch"), root=root)
    assert np.allclose(b.landmarks, (rot("y", 0.8) @ a.landmarks.T).T + root["position"], atol=1e-14)


# ---------------------------------------------------------------- M2 legacy regression (verified v0.2 values)
@pytest.mark.parametrize("finger,splay", [("index", -0.100), ("middle", -0.025), ("ring", 0.040), ("pinky", 0.120)])
def test_legacy_natural_splay_restored(model, finger, splay):
    base = {"index": 5, "middle": 9, "ring": 13, "pinky": 17}[finger]
    L = model.forward(model.preset("neutral")).landmarks
    d = L[base + 3] - L[base]
    d /= np.linalg.norm(d)
    # legacy Rz_legacy(s) @ +Y in the palm plane = (-sin s, cos s, 0); negative splay points radially (+X)
    assert np.allclose(d, [-math.sin(splay), math.cos(splay), 0.0], atol=1e-12)
    assert math.atan2(-d[0], d[1]) == pytest.approx(splay, abs=1e-12)


@pytest.mark.parametrize("hand", ["right", "left"])
def test_zero_pose_thumb_mcp_radial_and_distal_of_cmc(model, hand):
    L = model.forward(model.preset("neutral"), hand).landmarks
    radial = 1.0 if hand == "right" else -1.0     # world +X is radial only for the right hand
    v = L[2] - L[1]
    assert v[0] * radial > 0.02 and v[1] > 0.01


@pytest.mark.parametrize("hand", ["right", "left"])
def test_thumb_cmc_flexion_toward_little_finger_each_hand(model, hand):
    L0 = model.forward(model.preset("neutral"), hand).landmarks
    L = model.forward(neutral(model, thumb_cmc_flex=0.6), hand).landmarks
    to_little = L0[17] - L0[5]                       # index MCP -> little MCP: ulnar direction of that hand
    assert np.dot(L[4] - L0[4], to_little) > 0


@pytest.mark.parametrize("hand", ["right", "left"])
def test_thumb_cmc_abduction_palmar_each_hand(model, hand):
    L0 = model.forward(model.preset("neutral"), hand).landmarks
    L = model.forward(neutral(model, thumb_cmc_abd=0.6), hand).landmarks
    assert L[4][2] - L0[4][2] > 0.03                 # +Z palmar for both hands (reflection only flips X)
