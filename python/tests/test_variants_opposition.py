"""Experimental variants (overlay merge, general rotations) and pinch-quality metrics."""
import math
import numpy as np
import pytest
from gesture_os import HandModel
from gesture_os.spec import load_spec, apply_variant
from gesture_os.kinematics import rotation_angle
from gesture_os.opposition import evaluate_pinch, segment_distances, capsule_pairs, PARAMS

MCP_ABD = {"name": "thumb_mcp_abd", "legacy_id": "x00", "group": "thumb", "optional": False, "experimental": True,
           "visualization_bounds": [-0.35, 0.35], "anatomical_bounds": None}


def overlay(**kw):
    return {"schema": "gesture-os/hand-model-variant@1", "variant_id": "T", "label": "t", "status": "EXPERIMENTAL", **kw}


def test_rotation_angle_forms():
    assert rotation_angle({"axis": "x", "joint": "a", "sign": -1}, {"a": 0.3}) == -0.3
    assert rotation_angle({"axis": "y", "terms": [{"joint": "a", "coef": 0.5}, {"joint": "b", "coef": 2}], "offset": 0.1},
                          {"a": 0.2, "b": 0.3}) == pytest.approx(0.1 + 0.1 + 0.6)
    assert rotation_angle({"axis": "y", "terms": [], "offset": 0.7}, {}) == 0.7
    assert rotation_angle({"axis": "y", "terms": [{"joint": "a", "coef": 1}]}, {"a": None}) is None


def test_overlay_appends_joints_without_reindexing(model):
    base = model.spec.raw
    spec = load_spec(variant=overlay(add_joints=[MCP_ABD]))
    assert spec.joint_names[:22] == model.joint_names
    assert spec.joint_names[22] == "thumb_mcp_abd" and spec.raw["joints"][22]["index"] == 22
    assert all(q["thumb_mcp_abd"] == 0.0 for q in spec.presets.values())
    assert len(base["joints"]) == 22                                     # canonical spec untouched
    assert spec.variant_id == "T"


def test_zero_offset_tilt_is_identity_at_zero_angles(model):
    """Hinge tilt Ry(g) Rz(q) Ry(-g) must not change the neutral pose."""
    links = [dict(l) for l in model.spec.chains[0]["links"]]
    for k, j in ((1, "thumb_mcp_flex"), (2, "thumb_ip_flex")):
        links[k] = {**links[k], "rotations": [{"axis": "y", "terms": [], "offset": 0.8}, {"axis": "z", "joint": j, "sign": 1},
                                              {"axis": "y", "terms": [], "offset": -0.8}]}
    m = HandModel(load_spec(variant=overlay(chain_overrides={"thumb": {"links": links}})))
    assert np.allclose(m.forward(m.preset("neutral")).landmarks, model.forward(model.preset("neutral")).landmarks, atol=1e-15)
    q = dict(model.preset("neutral"), thumb_ip_flex=0.5)
    assert not np.allclose(m.forward(q).landmarks[4], model.forward(q).landmarks[4], atol=1e-4)


def test_coupled_rotation_turns_pad_without_moving_metacarpal(model):
    links = [dict(l) for l in model.spec.chains[0]["links"]]
    links[0] = {**links[0], "rotations": links[0]["rotations"] + [
        {"axis": "y", "terms": [{"joint": "thumb_cmc_flex", "coef": 1.0}], "offset": 0.0}]}
    m = HandModel(load_spec(variant=overlay(chain_overrides={"thumb": {"links": links}})))
    q = dict(model.preset("neutral"), thumb_cmc_flex=0.5, thumb_mcp_flex=0.3)
    a, b = model.forward(q).landmarks, m.forward(q).landmarks
    assert np.allclose(a[2], b[2], atol=1e-15)                           # axial rotation leaves the MCP landmark in place
    assert not np.allclose(a[4], b[4], atol=1e-4)                        # but changes the distal chain orientation
    assert m.forward(dict(q, thumb_cmc_flex=None)).valid[2] is np.False_


def test_segment_distance_cases():
    P = lambda *v: np.array([v], dtype=float)
    d = segment_distances(P(0, 0, 0), P(1, 0, 0), P(0, 1, 0), P(1, 1, 0))       # parallel
    assert d[0] == pytest.approx(1.0)
    d = segment_distances(P(0, 0, 0), P(1, 0, 0), P(0.5, -1, 1), P(0.5, 1, 1))  # crossing, offset in z
    assert d[0] == pytest.approx(1.0)
    d = segment_distances(P(0, 0, 0), P(1, 0, 0), P(2, 0, 0), P(3, 0, 0))       # collinear gap
    assert d[0] == pytest.approx(1.0)
    d = segment_distances(P(0, 0, 0), P(0, 0, 0), P(0, 2, 0), P(0, 3, 0))       # degenerate point
    assert d[0] == pytest.approx(2.0)


def test_capsule_model_clean_on_open_poses(model):
    for p in ("neutral", "open", "spread"):
        for f in ("index", "middle", "ring", "pinky"):
            assert evaluate_pinch(model, model.preset(p), f, sensitivity=False)["max_penetration_m"] == 0.0


def test_contact_pair_excluded():
    labels = [p[6] for p in capsule_pairs("index")]
    assert "thumb3-index3" not in labels and "index3-thumb3" not in labels
    assert any(l.startswith("thumb3-middle") for l in labels)


def test_pad_normals_and_m1_pinch_is_not_natural(model):
    m = evaluate_pinch(model, model.preset("pinch"), "index")
    assert m["tip_separation_m"] < 0.002                                 # tips coincide ...
    assert not m["natural_provisional"]                                  # ... but the pinch is not natural
    assert not m["rubric"]["pads_opposed"] and not m["rubric"]["no_hook"]
    assert math.degrees(m["pad_opposition_angle_rad"]) > 90


def test_pinch_metrics_mirror_invariant(model):
    q = model.preset("pinch")
    r, l = evaluate_pinch(model, q, "index", "right"), evaluate_pinch(model, q, "index", "left")
    for k in ("pad_gap_m", "pad_opposition_angle_rad", "pad_facing_angle_rad", "max_penetration_m", "contact_sensitivity_mm_per_deg"):
        assert l[k] == pytest.approx(r[k], abs=1e-9)


def test_pinch_requires_complete_pose(model):
    with pytest.raises(ValueError):
        evaluate_pinch(model, dict(model.preset("pinch"), index_dip_flex=None), "index")


@pytest.mark.parametrize("vid", ["A", "B", "C", "D", "E"])
def test_variant_files_load_and_keep_canonical_order(model, vid):
    m = HandModel(load_spec(variant=vid))
    assert m.joint_names[:22] == model.joint_names
    assert m.spec.raw["variant"]["status"].startswith("EXPERIMENTAL")
    assert m.forward(m.preset("neutral")).valid.all()


def test_segment_distance_degenerate_both_orders():
    P = lambda *v: np.array([v], dtype=float)
    assert segment_distances(P(0, 2, 0), P(0, 3, 0), P(0, 0, 0), P(0, 0, 0))[0] == pytest.approx(2.0)
    assert segment_distances(P(1, 0, 0), P(1, 0, 0), P(0, 0, 0), P(0, 0, 0))[0] == pytest.approx(1.0)


def test_rubric_rev2_thumb_palmar_and_finger_abduction(model):
    q = dict(model.preset("neutral"), thumb_cmc_abd=-0.5)                # thumb swung dorsal of the palm plane
    m = evaluate_pinch(model, q, "index", sensitivity=False)
    assert m["thumb_min_palmar_z_m"] < 0 and not m["rubric"]["thumb_palmar"]
    q2 = dict(model.preset("neutral"), thumb_cmc_abd=0.5, index_mcp_abd=0.5)
    m2 = evaluate_pinch(model, q2, "index", sensitivity=False)
    assert m2["rubric"]["thumb_palmar"] and not m2["rubric"]["moderate_finger_abduction"]
    assert set(m2["rubric"]) == {"pad_contact", "pads_opposed", "pads_facing", "no_hook", "no_self_intersection",
                                 "within_limit_margin", "moderate_finger_abduction", "thumb_palmar"}
