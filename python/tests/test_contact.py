"""M3b contact-surface tests on hand-built synthetic geometry (known answers) and on the hand model."""
import json, math
from pathlib import Path
import numpy as np
import pytest
from gesture_os import HandModel
from gesture_os.spec import load_spec
from gesture_os.contact import (BoneFrame, ContactSurface, capsule_contact, contact_from_frames, evaluate_contact, CFG)

R_T, R_F = 0.0085, 0.0068          # thumb distal and index distal capsule radii (spec/opposition.json)
X, Y, Z = np.eye(3)


def bone(chain, link, A, B, n, r):
    A, B = np.array(A, float), np.array(B, float)
    t = (B - A) / np.linalg.norm(B - A)
    n = np.array(n, float); n = n - (n @ t) * t; n /= np.linalg.norm(n)
    return BoneFrame(chain, link, A, B, r, t, n, np.cross(t, n))


def frames(target_distal, thumb_distal=None, extra=None):
    """Thumb/target links 0 and 1 parked far away so that the distal bones decide the contact."""
    far = lambda ch, k, r: bone(ch, k, [1 + k, 1, 1], [1 + k, 1.02, 1], Z, r)
    f = {("thumb", 0): far("thumb", 0, 0.01), ("thumb", 1): far("thumb", 1, 0.009),
         ("index", 0): bone("index", 0, [-1, -1, -1], [-1, -0.96, -1], Z, 0.0085), ("index", 1): bone("index", 1, [-2, -1, -1], [-2, -0.97, -1], Z, 0.0075)}
    f[("thumb", 2)] = thumb_distal or bone("thumb", 2, [0, 0, 0], [0, 0.026, 0], X, R_T)      # thumb pad faces +X
    f[("index", 2)] = target_distal
    f.update(extra or {})
    return f


def side_by_side(offset, target_n):
    return bone("index", 2, [offset, 0.002, 0], [offset, 0.022, 0], target_n, R_F)


def test_permitted_pulp_contact():
    r = contact_from_frames(frames(side_by_side(R_T + R_F, -X)), "index", "pulp")
    assert r["contact_state"] == "allowed_contact"
    p = r["permitted_pairs"][0]
    assert p["thumb_point_in_patch"] and p["target_point_in_patch"] and abs(p["capsule_gap_m"]) < 1e-12
    assert p["thumb_normal_vs_patch_center_rad"] < 1e-9 and p["target_normal_vs_patch_center_rad"] < 1e-9
    assert p["patch_min_distance_m"] < 0.0015                      # sampled patch-to-patch distance (resolution-limited)


def test_contact_at_wrong_anatomical_surface():
    r = contact_from_frames(frames(side_by_side(R_T + R_F, Z)), "index", "pulp")   # finger pad faces away (dorsal contact)
    assert r["contact_state"] == "wrong_surface"
    p = r["permitted_pairs"][0]
    assert p["thumb_point_in_patch"] and not p["target_point_in_patch"]
    assert abs(math.degrees(p["target_contact_local"]["phi_rad"])) == pytest.approx(90, abs=1e-6)


def test_no_contact():
    r = contact_from_frames(frames(side_by_side(R_T + R_F + 0.010, -X)), "index", "pulp")
    assert r["contact_state"] == "no_contact" and r["participating_segments"] == []


def test_excessive_interpenetration():
    r = contact_from_frames(frames(side_by_side(R_T + R_F - 0.005, -X)), "index", "pulp")
    assert r["contact_state"] == "excessive_penetration" and r["excessive_interpenetration"]
    ok = contact_from_frames(frames(side_by_side(R_T + R_F - 0.001, -X)), "index", "pulp")
    assert ok["contact_state"] == "allowed_contact"                # mild overlap within tolerance (soft tissue)


def test_pinch_types_have_different_valid_regions():
    side = frames(side_by_side(R_T + R_F, -X))
    assert contact_from_frames(side, "index", "tip")["contact_state"] == "wrong_surface"      # side contact is not tip contact
    L = 0.026 + R_T + R_F
    tip_target = bone("index", 2, [0, L + 0.02, 0], [0, L, 0], X, R_F)                     # pointing back at the thumb tip
    tips = frames(tip_target)
    r = contact_from_frames(tips, "index", "tip")
    assert r["contact_state"] == "allowed_contact"
    assert r["permitted_pairs"][0]["thumb_contact_local"]["region"] == "distal_cap"
    assert contact_from_frames(tips, "index", "pulp")["contact_state"] == "wrong_surface"


def test_lateral_contact_on_radial_side_of_index_proximal():
    # index proximal phalanx along +Y with palmar n = +Z, so b = t x n = +X is its radial side; the thumb pad faces -X onto it
    prox = bone("index", 0, [0, 0, 0], [0, 0.04, 0], Z, 0.0085)
    thumb = bone("thumb", 2, [0.0085 + R_T, 0.01, 0], [0.0085 + R_T, 0.036, 0], -X, R_T)
    f = frames(bone("index", 2, [-1, -1, 1], [-1, -0.98, 1], Z, R_F), thumb, {("index", 0): prox})
    r = contact_from_frames(f, "index", "lateral")
    assert r["contact_state"] == "allowed_contact"
    hit = [p for p in r["permitted_pairs"] if p["target_patch"] == "index_radial_proximal"][0]
    assert hit["target_point_in_patch"] and math.degrees(hit["target_contact_local"]["phi_rad"]) == pytest.approx(90, abs=1e-6)
    pal = frames(bone("index", 2, [-1, -1, 1], [-1, -0.98, 1], Z, R_F),
                 bone("thumb", 2, [0, 0.01, 0.0085 + R_T], [0, 0.036, 0.0085 + R_T], -Z, R_T),
                 {("index", 0): prox})                                                    # thumb on the PALMAR side instead
    assert contact_from_frames(pal, "index", "lateral")["contact_state"] == "wrong_surface"


def test_capsule_contact_exact():
    a = bone("thumb", 2, [0, 0, 0], [0, 1, 0], X, 0.1)
    b = bone("index", 2, [1, 0.5, -1], [1, 0.5, 1], X, 0.2)
    c = capsule_contact(a, b)
    assert c["gap_m"] == pytest.approx(1 - 0.3) and c["s1"] == pytest.approx(0.5) and c["s2"] == pytest.approx(0.5)
    assert np.allclose(c["dir"], X) and np.allclose(c["point1"], [0.1, 0.5, 0])


def test_surface_local_and_contains_cap_and_side():
    f = bone("index", 2, [0, 0, 0], [0, 0.02, 0], Z, 0.007)
    cap = ContactSurface.from_config("finger_tip", "index")
    pulp = ContactSurface.from_config("finger_pulp", "index")
    tipdir = np.array([0, 1.0, 0])
    loc = cap.local(f, 1.0, tipdir)
    assert loc["region"] == "distal_cap" and cap.contains(loc) and not pulp.contains(loc)
    loc2 = pulp.local(f, 0.6, np.array([0, 0, 1.0]))
    assert loc2["region"] == "side" and pulp.contains(loc2) and loc2["phi_rad"] == pytest.approx(0)
    assert not pulp.contains(pulp.local(f, 0.1, np.array([0, 0, 1.0])))                  # outside the axial range


@pytest.fixture(scope="module")
def m3a():
    return json.loads((Path(__file__).resolve().parents[2] / "web/samples/m3a_study.json").read_text())


@pytest.mark.parametrize("vid", ["Bc", "Ec"])
def test_model_level_left_hand_reflection(m3a, vid):
    m = HandModel(load_spec(variant=vid))
    q = m3a["results"]["constrained"]["baseline"][vid]["index"]["best"]["q"]
    r, l = evaluate_contact(m, q, "index", "pulp", "right"), evaluate_contact(m, q, "index", "pulp", "left")
    assert r["contact_state"] == l["contact_state"] and r["nearest_bone_pair"] == l["nearest_bone_pair"]
    pr, pl = np.array(r["diagnostics"]["contact_point_wrist_relative_m"]), np.array(l["diagnostics"]["contact_point_wrist_relative_m"])
    assert np.allclose(pl, pr * [-1, 1, 1], atol=1e-15)
    assert r["provenance"] == "inferred_from_geometry_model"


def test_model_bone_frames_orthonormal_and_n_palmar(model):
    from gesture_os.contact import bone_frame
    q = model.preset("neutral")
    L = model.forward(q).landmarks
    for ch in ("index", "ring"):
        for k in range(3):
            f = bone_frame(model, q, L, ch, k)
            assert abs(f.t @ f.n) < 1e-9 and abs(np.linalg.det(np.column_stack([f.n, f.t, f.b]))) == pytest.approx(1, abs=1e-9)
            assert f.n[2] > 0.99                                                           # palmar at neutral
