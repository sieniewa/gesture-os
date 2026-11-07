"""Experimental variants (overlay merge, general rotations) and pinch-quality metrics."""
import math
import numpy as np
import pytest
from gesture_os import HandModel
from gesture_os.spec import load_spec, apply_variant
from gesture_os.kinematics import rotation_angle
from gesture_os.opposition import evaluate_pinch, segment_distances, capsule_pairs, PARAMS, solver_bounds, solve_pinch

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
            assert evaluate_pinch(model, model.preset(p), f, sensitivity=False, geometry="sphere-v0")["max_penetration_m"] == 0.0


def test_contact_pair_excluded():
    labels = [p[6] for p in capsule_pairs("index")]
    assert "thumb3-index3" not in labels and "index3-thumb3" not in labels
    assert any(l.startswith("thumb3-middle") for l in labels)


def test_pad_normals_and_m1_pinch_fails_checks(model):
    m = evaluate_pinch(model, model.preset("pinch"), "index", geometry="sphere-v0")
    assert m["tip_separation_m"] < 0.002                                 # tips coincide ...
    assert not m["passes_provisional_checks"]                            # ... but the checks fail
    assert not m["checks"]["normals_opposed"] and not m["checks"]["no_hook"]
    assert math.degrees(m["normal_mismatch_rad"]) > 90


def test_pinch_metrics_mirror_invariant(model):
    q = model.preset("pinch")
    r, l = evaluate_pinch(model, q, "index", "right", geometry="sphere-v0"), evaluate_pinch(model, q, "index", "left", geometry="sphere-v0")
    for k in ("surface_separation_m", "normal_mismatch_rad", "pad_facing_angle_rad", "max_penetration_m", "contact_sensitivity_mm_per_deg", "sideways_tilt_rad"):
        assert l[k] == pytest.approx(r[k], abs=1e-9)


def test_pinch_requires_complete_pose(model):
    with pytest.raises(ValueError):
        evaluate_pinch(model, dict(model.preset("pinch"), index_dip_flex=None), "index", geometry="sphere-v0")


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
    m = evaluate_pinch(model, q, "index", sensitivity=False, geometry="sphere-v0")
    assert m["thumb_min_palmar_z_m"] < 0 and not m["checks"]["thumb_palmar"]
    q2 = dict(model.preset("neutral"), thumb_cmc_abd=0.5, index_mcp_abd=0.5)
    m2 = evaluate_pinch(model, q2, "index", sensitivity=False, geometry="sphere-v0")
    assert m2["checks"]["thumb_palmar"] and not m2["checks"]["sideways_tilt_within_limit"]
    assert set(m2["checks"]) == {"surface_contact", "normals_opposed", "contacts_facing", "no_hook", "curl_within_limit",
                                 "sideways_tilt_within_limit", "no_self_intersection", "within_limit_margin", "thumb_palmar"}



# ------------------------------------------------------------------ revision 3 definitions
def test_curl_counts_only_positive_flexion(model):
    q = dict(model.preset("neutral"), index_mcp_flex=0.5, index_pip_flex=0.8, index_dip_flex=0.0)
    q2 = dict(q, index_dip_flex=0.0)
    m = evaluate_pinch(model, q, "index", sensitivity=False, geometry="sphere-v0")
    assert m["curl_rad"] == pytest.approx(1.3)
    assert m["target_flexion_rad"] == {"mcp": 0.5, "pip": 0.8, "dip": 0.0}


def test_sideways_tilt_geometric_definition(model):
    m0 = evaluate_pinch(model, model.preset("neutral"), "index", sensitivity=False, geometry="sphere-v0")
    assert m0["sideways_tilt_rad"] == pytest.approx(0, abs=1e-12)           # neutral = in its sagittal plane
    q = dict(model.preset("neutral"), index_mcp_abd=-0.3)                   # signed: negative = radial
    assert evaluate_pinch(model, q, "index", sensitivity=False, geometry="sphere-v0")["sideways_tilt_rad"] == pytest.approx(0.3, abs=1e-9)
    q2 = dict(model.preset("neutral"), index_mcp_abd=-0.3, index_mcp_flex=1.0)
    t2 = evaluate_pinch(model, q2, "index", sensitivity=False, geometry="sphere-v0")["sideways_tilt_rad"]
    assert 0 < t2 < 0.3 + 1e-9                                              # flexion after abduction keeps |tilt| <= |abd|
    q3 = dict(model.preset("neutral"), ring_mcp_abd=0.2)
    assert evaluate_pinch(model, q3, "ring", sensitivity=False, geometry="sphere-v0")["sideways_tilt_rad"] == pytest.approx(-0.2, abs=1e-9)


def test_pad_frames_orthonormal_and_lateral_points_radial(model):
    m = evaluate_pinch(model, model.preset("neutral"), "index", sensitivity=False, geometry="sphere-v0")
    f = {k: np.array(v) for k, v in m["pad_frames"]["index"].items()}
    assert np.allclose([f["n"] @ f["t"], f["n"] @ f["b"], f["t"] @ f["b"]], 0, atol=1e-6)
    assert f["n"][2] > 0.99 and f["b"][0] > 0.99                           # pad faces palmar, lateral axis radial


def test_pinch_types(model):
    q = model.preset("pinch")
    tip = evaluate_pinch(model, q, "index", pinch_type="tip", sensitivity=False, geometry="sphere-v0")
    pulp = evaluate_pinch(model, q, "index", pinch_type="pulp", sensitivity=False, geometry="sphere-v0")
    lat = evaluate_pinch(model, q, "index", pinch_type="lateral", sensitivity=False, geometry="sphere-v0")
    assert tip["surface_separation_m"] != pulp["surface_separation_m"] != lat["surface_separation_m"]
    assert tip["surface_separation_m"] < 0                                  # M1 Pinch preset: tips coincide (overlap)
    with pytest.raises(ValueError):
        evaluate_pinch(model, q, "middle", pinch_type="lateral", geometry="sphere-v0")
    assert "thumb3-index2" not in [p[6] for p in capsule_pairs("index", "lateral")]
    assert "thumb3-index3" in [p[6] for p in capsule_pairs("index", "lateral")]


def test_limit_diagnostics_use_solver_bounds(model):
    q = dict(model.preset("neutral"), thumb_ip_flex=-0.3)
    vis = evaluate_pinch(model, q, "index", sensitivity=False, geometry="sphere-v0")
    exp = evaluate_pinch(model, q, "index", bounds=solver_bounds(model, "exploration"), sensitivity=False, geometry="sphere-v0")
    ipv = next(x for x in vis["joint_limits"] if x["joint"] == "thumb_ip_flex")
    ipe = next(x for x in exp["joint_limits"] if x["joint"] == "thumb_ip_flex")
    assert ipv["margin_rad"] == pytest.approx(-0.3) and ipv["nearer_bound"] == "lower"   # outside visualization range
    assert ipe["margin_rad"] == pytest.approx(math.radians(20) - 0.3)
    assert "thumb_ip_flex" in vis["thumb_hyperextension"]
    b = solver_bounds(model, "visualization", thumb_lower_deg=-35)
    assert b["thumb_mcp_flex"][0] == pytest.approx(math.radians(-35)) and b["thumb_ip_flex"][0] == pytest.approx(math.radians(-35))


@pytest.mark.parametrize("joint", ["thumb_mcp_flex", "thumb_ip_flex"])
def test_negative_thumb_flexion_is_extension(model, joint):
    """Negative MCP/IP flexion must rotate the thumb tip opposite to positive flexion (unit check for hyperextension)."""
    L0 = model.forward(model.preset("neutral")).landmarks[4]
    Lp = model.forward(dict(model.preset("neutral"), **{joint: 0.3})).landmarks[4]
    Lm = model.forward(dict(model.preset("neutral"), **{joint: -0.3})).landmarks[4]
    assert np.dot(Lp - L0, Lm - L0) < 0
    to_little = model.forward(model.preset("neutral")).landmarks[17] - model.forward(model.preset("neutral")).landmarks[5]
    assert np.dot(Lp - L0, to_little) > 0 > np.dot(Lm - L0, to_little)  # flexion ulnar, extension radial


def test_relaxation_conditions(model):
    from gesture_os.opposition import base_pose, moving_joints, moving_chains
    assert base_pose(model, "index", "R0") == model.preset("neutral")
    b1 = base_pose(model, "index", "R1")
    assert b1["middle_mcp_flex"] > 0 and b1["index_mcp_flex"] == 0
    assert len(moving_joints(model, "index", "R2")) == len(moving_joints(model, "index", "R0")) + 9
    assert moving_chains("index", "R1") == ("thumb", "index", "middle", "ring", "pinky")
    m = evaluate_pinch(model, b1, "index", relax="R1", sensitivity=False, geometry="sphere-v0")
    assert m["max_penetration_m"] == 0.0                                    # R1 posture itself is collision-free


def test_solver_reports_budget_and_termination(model):
    r = solve_pinch(model, "index", n_samples=5, seed=3, max_evals=40, geometry="sphere-v0")
    assert r["termination"] == "max_evaluations" and r["evaluations"] >= 40 and r["seed"] == 3



# ------------------------------------------------------------------ M3a constrained solver
def test_constrained_solver_planted_and_unreachable():
    import copy
    from gesture_os.opposition import solve_pinch_constrained, effective_checks
    m = HandModel(load_spec(variant="Ec"))
    ck = copy.deepcopy(effective_checks("pulp"))
    ck["surface_contact"]["target_m"] = -0.040                         # provably unreachable (pads overlap at most r_t + r_f)
    r = solve_pinch_constrained(m, "middle", seed=0, checks=ck, max_evals=800, geometry="sphere-v0")
    assert not r["feasible"] and r["violations"]["surface_contact"] > 0.02
    assert r["evaluations"] <= 801 and r["termination"]
    b = solver_bounds(m, "visualization", [-15, -20])
    assert b["thumb_mcp_flex"][0] == pytest.approx(math.radians(-15)) and b["thumb_ip_flex"][0] == pytest.approx(math.radians(-20))


def test_constrained_solver_respects_margin_box():
    from gesture_os.opposition import solve_pinch_constrained
    m = HandModel(load_spec(variant="Bc"))
    r = solve_pinch_constrained(m, "index", seed=1, max_evals=600, geometry="sphere-v0")
    ev = evaluate_pinch(m, r["q"], "index", sensitivity=False, geometry="sphere-v0")
    assert ev["checks"]["within_limit_margin"]                         # bounds shrunk by the margin: holds by construction
    assert set(r["violations"]) >= {"surface_contact", "normals_opposed", "curl_within_limit"}
