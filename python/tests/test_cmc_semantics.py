"""M3a: finite-difference direction/sign tests of thumb CMC semantics on the FIRST METACARPAL (landmarks 1 -> 2),
in the anatomical palm frame, at the zero pose and many configurations, both hands."""
import math
import numpy as np
import pytest
from gesture_os import HandModel
from gesture_os.spec import load_spec
from gesture_os.thumb_variants import build_overlay

H = 1e-6
D = math.radians


def metacarpal(m, q, hand="right"):
    L = m.forward(q, hand).landmarks
    v = L[2] - L[1]
    if hand == "left":
        v = v * np.array([-1.0, 1, 1])        # express in the canonical anatomical frame (+X radial for both hands)
    return v / np.linalg.norm(v)


def d_meta(m, q, joint, hand="right"):
    return (metacarpal(m, {**q, joint: q[joint] + H}, hand) - metacarpal(m, {**q, joint: q[joint] - H}, hand)) / (2 * H)


def configs(m, n=60, seed=0):
    rng = np.random.default_rng(seed)
    vb = m.spec.visualization_bounds
    out = [m.preset("neutral")]
    for _ in range(n):
        q = m.preset("neutral")
        for j in m.joint_names:
            if j.startswith("thumb"):
                q[j] = float(rng.uniform(*vb[j]))
        out.append(q)
    return out


CORRECTED = {
    "Bc(M2 params)": build_overlay("T1", D(40), D(60), D(60), mcp_abd=False),
    "Ec(M2 params)": build_overlay("T2", D(40), D(60), D(60), mcp_abd=True, k_flex=1.0),
    "corrected(no offsets)": build_overlay("T3", 0, 0, 0, mcp_abd=False),
}


def flex_ok(m, q, hand):
    d = metacarpal(m, q, hand)
    g = d_meta(m, q, "thumb_cmc_flex", hand)
    in_plane = math.hypot(g[0], g[1]) / np.linalg.norm(g)
    ccw = np.dot(np.cross([0, 0, 1.0], d), g) > 0           # counter-clockwise about +Z = toward the little finger
    return in_plane > 0.999 and ccw


def abd_ok(m, q, hand):
    d = metacarpal(m, q, hand)
    g = d_meta(m, q, "thumb_cmc_abd", hand)
    elevation = math.asin(max(-1, min(1, d[2])))
    if elevation >= D(45):
        return None                                          # documented regime: fixed axis carries the tip back over the palm
    return g[2] > 0 and abs(g[2]) / np.linalg.norm(g) >= math.cos(elevation) - 1e-9


@pytest.mark.parametrize("name", list(CORRECTED))
@pytest.mark.parametrize("hand", ["right", "left"])
def test_corrected_cmc_flexion_is_in_plane_toward_ulnar(name, hand):
    m = HandModel(load_spec(variant=CORRECTED[name]))
    assert all(flex_ok(m, q, hand) for q in configs(m))


@pytest.mark.parametrize("name", list(CORRECTED))
@pytest.mark.parametrize("hand", ["right", "left"])
def test_corrected_cmc_abduction_leaves_palm_plane_palmar(name, hand):
    m = HandModel(load_spec(variant=CORRECTED[name]))
    res = [abd_ok(m, q, hand) for q in configs(m)]
    checked = [r for r in res if r is not None]
    assert len(checked) >= 20 and all(checked)


def test_canonical_A_semantics(model):
    assert all(flex_ok(model, q, "right") for q in configs(model))
    assert all(r for r in (abd_ok(model, q, "right") for q in configs(model)) if r is not None)


@pytest.mark.parametrize("vid", ["B", "E"])
def test_m2_construction_fails_the_semantic_tests(vid):
    """Regression record: the M2 B/E construction violates the approved CMC meanings (kept unchanged for the record)."""
    m = HandModel(load_spec(variant=vid))
    flex = [flex_ok(m, q, "right") for q in configs(m)]
    assert not all(flex)


def test_axial_coupling_rotates_pad_not_metacarpal():
    m0 = HandModel(load_spec(variant=build_overlay("T4", D(20), D(30), D(30), mcp_abd=True, k_flex=0.0)))
    m1 = HandModel(load_spec(variant=build_overlay("T5", D(20), D(30), D(30), mcp_abd=True, k_flex=1.0)))
    for q in configs(m0, 20, seed=3):
        assert np.allclose(metacarpal(m0, q), metacarpal(m1, q), atol=1e-12)     # coupling never moves the metacarpal
        L0, L1 = m0.forward(q).landmarks, m1.forward(q).landmarks
        axis = metacarpal(m0, q)
        # distal chain rotated about the metacarpal axis: components of (IP - MCP) along the axis are preserved
        v0, v1 = L0[3] - L0[2], L1[3] - L1[2]
        assert abs(np.dot(v0, axis) - np.dot(v1, axis)) < 1e-12
        if abs(q["thumb_cmc_flex"]) > 0.05:
            assert np.linalg.norm(v0 - v1) > 1e-4


def test_pad_normal_turns_with_coupling():
    from gesture_os.opposition import evaluate_pinch
    m0 = HandModel(load_spec(variant=build_overlay("T6", 0, 0, 0, mcp_abd=True, k_flex=0.0)))
    m1 = HandModel(load_spec(variant=build_overlay("T7", 0, 0, 0, mcp_abd=True, k_flex=1.0)))
    q = dict(m0.preset("neutral"), thumb_cmc_flex=0.6, thumb_cmc_abd=0.4)
    n0 = np.array(evaluate_pinch(m0, q, "index", sensitivity=False, geometry="sphere-v0")["pad_frames"]["thumb"]["n"])
    n1 = np.array(evaluate_pinch(m1, q, "index", sensitivity=False, geometry="sphere-v0")["pad_frames"]["thumb"]["n"])
    axis = metacarpal(m0, q)
    assert math.degrees(math.acos(np.clip(n0 @ n1, -1, 1))) > 10            # coupling changes pad orientation
    assert abs(n0 @ axis - n1 @ axis) < 1e-6                                # by rotation about the metacarpal axis
