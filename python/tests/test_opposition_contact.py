"""Unified contact geometry for opposition (contact-v1, opposition revision 5, M4)."""
import copy
import math
import numpy as np
import pytest

from gesture_os import HandModel
from gesture_os.spec import load_spec, HandSpec
from gesture_os import contact as con
from gesture_os import opposition as opp
from gesture_os.opposition_contact import (contact_geometry, evaluate_pinch_v1, DegenerateGeometry, effective_checks_v1,
                                           solve_pinch_constrained_v1, constraint_vector_v1)

R = opp.PARAMS["capsules"]["radius_m"]


def _frame(chain, link, A, B, n):
    A, B, n = (np.asarray(v, float) for v in (A, B, n))
    t = (B - A) / np.linalg.norm(B - A)
    n = n - np.dot(n, t) * t
    n /= np.linalg.norm(n)
    return con.BoneFrame(chain, link, A, B, float(R[chain][link]), t, n, np.cross(t, n))


def _rot(v, axis, ang):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    v = np.asarray(v, float)
    return v * math.cos(ang) + np.cross(axis, v) * math.sin(ang) + axis * np.dot(axis, v) * (1 - math.cos(ang))


def pulp_frames(gap=0.0, finger_n_angle=0.0, finger="index", cross=0.0):
    """Thumb and finger distal phalanges parallel (+x), pads facing each other (thumb n=+z, finger n=-z), proximal
    bones bent away. finger_n_angle rotates the finger pad normal about its axis. cross rotates the whole finger chain
    about the vertical through x=-0.005 (with cross=0 the thicker finger middle phalanx genuinely overlaps the thumb)."""
    h = R["thumb"][2] + R[finger][2] + gap
    fr = {("thumb", 2): _frame("thumb", 2, (-0.03, 0, 0), (0, 0, 0), (0, 0, 1)),
          ("thumb", 1): _frame("thumb", 1, (-0.06, 0, -0.02), (-0.03, 0, 0), (0, 0, 1)),
          ("thumb", 0): _frame("thumb", 0, (-0.09, 0, -0.05), (-0.06, 0, -0.02), (0, 0, 1))}
    nf = _rot((0, 0, -1), (1, 0, 0), finger_n_angle)
    fr[(finger, 2)] = _frame(finger, 2, (-0.02, 0, h), (0.01, 0, h), nf)
    fr[(finger, 1)] = _frame(finger, 1, (-0.05, 0, h + 0.02), (-0.02, 0, h), (0, 0, -1))
    fr[(finger, 0)] = _frame(finger, 0, (-0.08, 0, h + 0.05), (-0.05, 0, h + 0.02), (0, 0, -1))
    if cross:
        c = np.array([-0.005, 0, h])
        for k in range(3):
            f = fr[(finger, k)]
            A, B = c + _rot(f.A - c, (0, 0, 1), cross), c + _rot(f.B - c, (0, 0, 1), cross)
            fr[(finger, k)] = _frame(finger, k, A, B, _rot(f.n, (0, 0, 1), cross))
    return fr


def tip_frames(gap=0.0, finger="index"):
    d = R["thumb"][2] + R[finger][2] + gap
    fr = {("thumb", 2): _frame("thumb", 2, (-0.03, 0, 0), (0, 0, 0), (0, 0, 1)),
          ("thumb", 1): _frame("thumb", 1, (-0.05, 0, -0.02), (-0.03, 0, 0), (0, 0, 1)),
          ("thumb", 0): _frame("thumb", 0, (-0.07, 0, -0.05), (-0.05, 0, -0.02), (0, 0, 1))}
    fr[(finger, 2)] = _frame(finger, 2, (d + 0.03, 0, 0), (d, 0, 0), (0, 0, 1))
    fr[(finger, 1)] = _frame(finger, 1, (d + 0.05, 0, 0.02), (d + 0.03, 0, 0), (0, 0, 1))
    fr[(finger, 0)] = _frame(finger, 0, (d + 0.07, 0, 0.05), (d + 0.05, 0, 0.02), (0, 0, 1))
    return fr


def test_active_geometry_is_contact_v1_and_legacy_retained():
    assert opp.ACTIVE_GEOMETRY == "contact-v1"
    assert set(opp.GEOMETRIES) == {"contact-v1", "sphere-v0"}
    m = HandModel()
    q = m.preset("pinch")
    new, old = opp.evaluate_pinch(m, q, "index"), opp.evaluate_pinch(m, q, "index", geometry="sphere-v0")
    assert new["geometry"] == "contact-v1" and old["geometry"] == "sphere-v0"
    assert "normals_opposed" in old["checks"] and "normals_opposed" not in new["checks"]
    assert "contact_on_permitted_patches" in new["checks"]
    with pytest.raises(ValueError):
        opp.evaluate_pinch(m, q, "index", geometry="sphere-v9")
    with pytest.raises(ValueError):
        opp.evaluate_pinch(m, q, "index", pad_scale=0.8)                # pad_scale is sphere-v0 only


def test_exact_pulp_contact_gap_location_and_alignment():
    for gap in (-0.001, 0.0, 0.0015):
        G = contact_geometry(pulp_frames(gap), "index", "pulp")
        sel = G["sel"]
        assert sel["c"]["gap_m"] == pytest.approx(gap, abs=1e-12)
        assert sel["in_patch"] == (True, True)
        assert max(sel["alignment"]) == pytest.approx(0.0, abs=1e-9)
        assert sel["local"][0]["s"] == pytest.approx(2 / 3, abs=1e-12)     # midpoint of the overlap (parallel rule)
        assert sel["local"][1]["s"] == pytest.approx(1 / 3, abs=1e-12)
    st = con.contact_from_frames(pulp_frames(0.0), "index", "pulp")
    assert st["contact_state"] == "wrong_surface" and not st["nearest_bone_pair"]["permitted"]   # middle phalanx overlaps
    X = 0.6
    st = con.contact_from_frames(pulp_frames(0.0, cross=X), "index", "pulp")
    assert st["contact_state"] == "allowed_contact"


def test_parallel_bones_are_stable_under_tiny_rotation():
    """Exactly parallel axes use the overlap midpoint; a 1e-7 rad tilt switches to the general branch. The gap must be
    continuous across that switch (the contact LOCATION may legitimately jump along a parallel overlap)."""
    base = contact_geometry(pulp_frames(0.0005), "index", "pulp")["sel"]["c"]["gap_m"]
    for eps in (1e-9, 1e-7, 1e-5):
        fr = pulp_frames(0.0005)
        f = fr[("index", 2)]
        B = f.A + _rot(f.B - f.A, (0, 1, 0), eps)
        fr[("index", 2)] = _frame("index", 2, f.A, B, f.n)
        g = contact_geometry(fr, "index", "pulp")["sel"]["c"]["gap_m"]
        assert abs(g - base) <= 0.03 * eps + 1e-12


def test_tip_caps():
    G = contact_geometry(tip_frames(0.0), "index", "tip")
    sel = G["sel"]
    assert sel["c"]["gap_m"] == pytest.approx(0.0, abs=1e-12)
    assert sel["local"][0]["region"] == "distal_cap" and sel["local"][1]["region"] == "distal_cap"
    assert sel["in_patch"] == (True, True)
    assert max(sel["alignment"]) == pytest.approx(0.0, abs=1e-9)
    # the same pose is NOT a pulp contact (caps are outside the side pulp patches)
    assert con.contact_from_frames(tip_frames(0.0), "index", "pulp")["contact_state"] == "wrong_surface"


def test_grazing_contacts_at_patch_and_gap_boundaries():
    half = con.CFG["patches"]["finger_pulp"]["phi_half_width"]
    inside = contact_geometry(pulp_frames(0.0, half - 1e-6), "index", "pulp")["sel"]
    outside = contact_geometry(pulp_frames(0.0, half + 1e-6), "index", "pulp")["sel"]
    assert inside["in_patch"][1] and not outside["in_patch"][1]
    assert inside["alignment"][1] == pytest.approx(half, abs=2e-6)
    tol = con.CFG["contact_tolerance_m"]
    assert con.contact_from_frames(pulp_frames(tol - 1e-9, cross=0.6), "index", "pulp")["contact_state"] == "allowed_contact"
    assert con.contact_from_frames(pulp_frames(tol + 1e-9, cross=0.6), "index", "pulp")["contact_state"] == "no_contact"
    pen = con.CFG["excessive_penetration_m"]
    assert con.contact_from_frames(pulp_frames(-pen + 1e-9, cross=0.6), "index", "pulp")["contact_state"] == "allowed_contact"
    assert con.contact_from_frames(pulp_frames(-pen - 1e-9, cross=0.6), "index", "pulp")["contact_state"] == "excessive_penetration"


def test_reflection_invariance():
    """Evaluation runs on the canonical right hand; a left-hand observation is the reflection diag(-1,1,1) of the same
    joint angles, so every contact-v1 scalar is identical and contact points mirror in X."""
    m = HandModel()
    q = dict(m.preset("pinch"))
    a = evaluate_pinch_v1(m, q, "index")
    r, l = con.evaluate_contact(m, q, "index", "pulp", "right"), con.evaluate_contact(m, q, "index", "pulp", "left")
    assert r["contact_state"] == l["contact_state"]
    pr, pl = np.array(r["permitted_pairs"][0]["contact_point_hand_m"]), np.array(l["permitted_pairs"][0]["contact_point_hand_m"])
    assert np.allclose(pr * [-1, 1, 1], pl, atol=1e-12)
    assert a["permitted_bone_gap_m"] == pytest.approx(r["permitted_pairs"][0]["capsule_gap_m"], abs=1e-12)


def test_degenerate_and_invalid_geometry():
    raw = copy.deepcopy(load_spec().raw)
    th = next(ch for ch in raw["chains"] if ch["name"] == "thumb")
    th["links"][1]["length"] = 0.0                                   # zero-length thumb proximal phalanx
    m = HandModel(HandSpec(raw))
    with pytest.raises(DegenerateGeometry):
        evaluate_pinch_v1(m, m.preset("pinch"), "index")
    mA = HandModel()
    with pytest.raises(ValueError):
        evaluate_pinch_v1(mA, dict(mA.preset("pinch"), index_dip_flex=None), "index")   # missing joint: never substituted
    with pytest.raises(ValueError):
        evaluate_pinch_v1(mA, mA.preset("pinch"), "middle", pinch_type="lateral")


def test_numerical_stability_under_tiny_joint_perturbation():
    m = HandModel(load_spec(variant="Bc"))
    q = m.preset("pinch")
    a = evaluate_pinch_v1(m, q, "index")
    b = evaluate_pinch_v1(m, dict(q, thumb_ip_flex=q["thumb_ip_flex"] + 1e-10), "index")
    assert abs(a["permitted_bone_gap_m"] - b["permitted_bone_gap_m"]) < 1e-9
    assert abs(a["patch_alignment_rad"] - b["patch_alignment_rad"]) < 1e-6


def test_sampled_patch_gap_is_labelled_approximate_and_bounds_the_exact_gap():
    m = HandModel(load_spec(variant="Bc"))
    for f in ("index", "middle"):
        e = evaluate_pinch_v1(m, m.preset("pinch"), f)
        assert "APPROXIMATE" in e["patch_gap_sampled_note"]
        if e["patch_gap_exact"] and e["patch_gap_m"] > 0:
            assert e["patch_gap_sampled_m"] >= e["patch_gap_m"] - 1e-12
    # convergence: with the parallel pulp frames the sampled distance approaches the exact gap as sampling is refined
    fr = pulp_frames(0.001)
    S1, S2 = con.ContactSurface.from_config("thumb_pulp", "index"), con.ContactSurface.from_config("finger_pulp", "index")
    exact = contact_geometry(fr, "index", "pulp")["sel"]["c"]["gap_m"]
    errs = []
    old = dict(con.CFG["sampling"])
    try:
        for n in (5, 11, 41):
            con.CFG["sampling"].update(side_axial=n, side_angular=n | 1)
            p1, p2 = S1.sample(fr[("thumb", 2)]), S2.sample(fr[("index", 2)])
            errs.append(float(np.min(np.linalg.norm(p1[:, None] - p2[None], axis=2))) - exact)
    finally:
        con.CFG["sampling"].clear(); con.CFG["sampling"].update(old)
    assert all(e >= -1e-12 for e in errs) and errs[-1] <= errs[0] + 1e-12 and errs[-1] < 2e-5


def test_patch_constraints_match_patch_membership():
    """The solver's smooth patch constraints are >= 0 exactly when the evaluation reports the point on the patch."""
    from gesture_os.opposition_contact import patch_constraints
    half = con.CFG["patches"]["finger_pulp"]["phi_half_width"]
    for ang in (0.0, half - 1e-4, half + 1e-4, 1.2):
        sel = contact_geometry(pulp_frames(0.0, ang), "index", "pulp")["sel"]
        g = [v for v, _ in patch_constraints(sel["S"][1], sel["local"][1])]
        assert (min(g) >= 0) == sel["in_patch"][1]
    sel = contact_geometry(tip_frames(0.0), "index", "pulp")["sel"]          # pulp patches, cap contact -> violated
    assert min(v for v, _ in patch_constraints(sel["S"][0], sel["local"][0])) < 0


def test_v1_solver_feasible_flag_agrees_with_evaluation():
    m = HandModel(load_spec(variant="Bc"))
    b = opp.solver_bounds(m, "visualization", [-30, -30])
    r = solve_pinch_constrained_v1(m, "index", "pulp", bounds=b, seed=0, max_evals=1500)
    e = evaluate_pinch_v1(m, r["q"], "index", bounds=b)
    assert r["geometry"] == "contact-v1"
    assert r["feasible"] == e["passes_provisional_checks"]
    if r["feasible"]:
        assert e["contact_state"] == "allowed_contact"


def test_constraint_vector_signs_on_a_known_pose():
    m = HandModel()
    e = evaluate_pinch_v1(m, m.preset("open"), "index", _internal=True)
    g, labels, sc = constraint_vector_v1(e, "index", m.preset("open"), "R0")
    assert len(g) == len(labels) == len(sc)
    assert e["contact_state"] == "no_contact" and min(gi for gi, lab in zip(g, labels) if lab == "surface_contact") < 0
    ck = effective_checks_v1("tip")
    assert ck["patch_alignment"]["max_rad"] == pytest.approx(math.radians(45))


# ------------------------------------------------------------- M5: contact-v1/normal-opposition@1 (revision 6)
from gesture_os.opposition_contact import (normal_opposition, project_to_patch, nearest_patch_points,  # noqa: E402
                                           NORMAL_OPPOSITION_METRIC, PATCH_CENTRE_METRIC)


def _dense(S, f, n=161):
    old = dict(con.CFG["sampling"])
    try:
        con.CFG["sampling"].update(side_axial=n, side_angular=n, cap_polar=n, cap_azimuth=2 * n)
        return S.sample(f)
    finally:
        con.CFG["sampling"].clear(); con.CFG["sampling"].update(old)


def test_normal_opposition_zero_at_in_patch_contact():
    sel = contact_geometry(pulp_frames(0.0005, cross=0.6), "index", "pulp")["sel"]
    r = normal_opposition(sel)
    assert r["basis"] == "capsule_contact" and r["error_rad"] == pytest.approx(0.0, abs=1e-12)
    assert np.allclose(r["thumb_normal"], -r["target_normal"], atol=1e-12)
    assert r["patch_distance_m"] == pytest.approx(0.0005, abs=1e-12)


def test_normal_opposition_off_patch_matches_dense_brute_force():
    half = con.CFG["patches"]["finger_pulp"]["phi_half_width"]
    sel = contact_geometry(pulp_frames(0.001, half + math.radians(25)), "index", "pulp")["sel"]
    assert not sel["in_patch"][1]
    r = normal_opposition(sel)
    assert r["basis"] == "nearest_allowed_patch_points" and r["error_rad"] > math.radians(5)
    S1, S2 = sel["S"]; f1, f2 = sel["f"]
    P1 = _dense(S1, f1, 81)                                             # dense grid on patch 1, exact projection onto patch 2
    dmin = min(float(np.linalg.norm(project_to_patch(S2, f2, p)[0] - p)) for p in P1)
    assert r["patch_distance_m"] <= dmin + 1e-9                         # at least as close as the dense search
    assert r["patch_distance_m"] >= dmin - 1e-4                         # and agrees with it to grid resolution
    for p, n, S, f in ((r["thumb_point"], r["thumb_normal"], S1, f1), (r["target_point"], r["target_normal"], S2, f2)):
        q, nn = project_to_patch(S, f, p)
        assert np.allclose(q, p, atol=1e-12) and np.allclose(nn, n, atol=1e-12)    # points lie on their patches
        assert abs(np.linalg.norm(n) - 1) < 1e-12


def test_cap_normals_are_curved_surface_normals():
    fr = tip_frames(0.0)
    f = fr[("index", 2)]
    S = con.ContactSurface.from_config("finger_tip", "index")
    for x in (f.B + np.array([-0.01, 0.003, 0.002]), f.B + np.array([0.0, 0.02, 0.0])):
        p, n = project_to_patch(S, f, x)
        assert np.allclose(n, (p - f.B) / f.r, atol=1e-12)
        assert math.acos(min(1.0, float(np.dot(n, f.t)))) <= S.params["cone_half_angle"] + 1e-12
    # lateral offset beyond the caps: nearest cap points with non-opposed normals, error = analytic angle
    fr2 = tip_frames(0.0)
    g = fr2[("index", 2)]
    shift = np.array([0.0, 0.0, 0.03])
    fr2[("index", 2)] = _frame("index", 2, g.A + shift, g.B + shift, g.n)
    sel = contact_geometry(fr2, "index", "tip")["sel"]
    r = normal_opposition(sel)
    assert r["error_rad"] == pytest.approx(math.acos(max(-1, min(1, -float(np.dot(r["thumb_normal"], r["target_normal"]))))), abs=1e-12)


def test_projection_is_exact_against_dense_samples():
    rng = np.random.default_rng(3)
    fr = pulp_frames(0.0)
    for name, key in (("thumb_pulp", ("thumb", 2)), ("finger_tip", ("index", 2)), ("index_radial_proximal", ("index", 0))):
        S = con.ContactSurface.from_config(name, "index")
        f = fr[key]
        P = _dense(S, f, 61)
        for _ in range(10):
            x = f.B + rng.normal(0, 0.02, 3)
            p, _ = project_to_patch(S, f, x)
            assert np.linalg.norm(p - x) <= np.min(np.linalg.norm(P - x, axis=1)) + 1e-12


def test_metric_ids_and_revision_5_reproduction():
    m = HandModel(load_spec(variant="Bc"))
    q = m.preset("pinch")
    new = evaluate_pinch_v1(m, q, "index", checks={"alignment_check": {"metric": NORMAL_OPPOSITION_METRIC}})   # revision 6
    old = evaluate_pinch_v1(m, q, "index", checks={"alignment_check": {"metric": PATCH_CENTRE_METRIC}})        # revision 5
    assert opp.PARAMS["revision"] == 7
    assert new["alignment_check_metric"] == NORMAL_OPPOSITION_METRIC and "normal_opposition" in new["checks"]
    assert old["alignment_check_metric"] == PATCH_CENTRE_METRIC and "patch_alignment" in old["checks"]
    assert "normal_opposition" not in old["checks"] and "patch_alignment" not in new["checks"]
    assert new["patch_alignment_rad"] == old["patch_alignment_rad"]      # diagnostic kept identical
    for k in ("normal_opposition_error_rad", "normal_opposition_basis", "nearest_allowed_patch_distance_m"):
        assert k in new



# ------------------------------------------------- M6: revision 7 — geometric feasibility vs normal compatibility
def test_revision7_pass_fail_is_geometric_and_normals_are_flagged_diagnostics():
    m = HandModel(load_spec(variant="Bc"))
    q = m.preset("pinch")
    e = evaluate_pinch_v1(m, q, "index")
    assert e["alignment_check_metric"] == "none"
    assert "normal_opposition" not in e["checks"] and "patch_alignment" not in e["checks"]
    gf, nc = e["geometric_feasibility"], e["normal_compatibility"]
    for k in ("patch_membership", "patch_to_patch_gap_m", "excessive_penetration", "invalid_collision", "contact_location", "joint_boundary_dependence"):
        assert k in gf
    assert nc["independent_evidence_of_natural_contact"] is False
    assert nc["applicable"] == (nc["basis"] == "nearest_allowed_patch_points")
    assert (nc["within_placeholder"] is None) == (not nc["applicable"])


def test_normal_compatibility_not_informative_at_exact_on_patch_contact():
    """Exact on-patch capsule contact: normals opposed by construction -> flagged not applicable (tautological)."""
    sel = contact_geometry(pulp_frames(0.0005, cross=0.6), "index", "pulp")["sel"]
    r = normal_opposition(sel)
    assert r["basis"] == "capsule_contact" and r["error_rad"] == 0.0
    m = HandModel(load_spec(variant="Bc"))
    for f in ("index", "middle", "ring", "pinky"):
        e = evaluate_pinch_v1(m, m.preset("pinch"), f)
        if e["normal_compatibility"]["basis"] == "capsule_contact":
            assert not e["normal_compatibility"]["applicable"] and "NOT INFORMATIVE" in e["normal_compatibility"]["meaning"]
