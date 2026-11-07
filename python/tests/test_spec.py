import math
import pytest

LEGACY_ORDER = (["thumb_cmc_abd", "thumb_cmc_flex", "thumb_mcp_flex", "thumb_ip_flex"]
                + [f"{f}_{j}" for f in ("index", "middle", "ring", "pinky") for j in ("mcp_flex", "mcp_abd", "pip_flex", "dip_flex")])


def test_joint_order_matches_approved_legacy_q_ids(model):
    s = model.spec
    assert s.finger_joint_names == LEGACY_ORDER
    assert s.wrist_joint_names == ["wrist_flex", "wrist_dev"]
    ids = s.legacy_ids
    assert [ids[n] for n in LEGACY_ORDER] == [f"q{i:02d}" for i in range(20)]
    assert ids["wrist_flex"] == "w00" and ids["wrist_dev"] == "w01"
    assert [j["index"] for j in s.raw["joints"]] == list(range(22))


def test_landmarks_mediapipe_order(model):
    names = model.spec.landmark_names
    assert len(names) == 21 and names[0] == "WRIST" and names[4] == "THUMB_TIP" and names[8] == "INDEX_TIP"
    assert [names[i] for i in model.spec.fingertips] == ["THUMB_TIP", "INDEX_TIP", "MIDDLE_TIP", "RING_TIP", "PINKY_TIP"]


def test_chains_cover_all_landmarks_once(model):
    seen = [0]
    for ch in model.spec.chains:
        seen.append(ch["base_landmark"])
        seen += [lk["landmark"] for lk in ch["links"]]
    assert sorted(seen) == list(range(21))


def test_every_finger_joint_used_once(model):
    used = [r["joint"] for ch in model.spec.chains for lk in ch["links"] for r in lk["rotations"]]
    assert sorted(used) == sorted(model.spec.finger_joint_names)


@pytest.mark.parametrize("chain,lengths", [("thumb", [0.036, 0.027, 0.026]), ("index", [0.047, 0.027, 0.020]),
                                           ("middle", [0.052, 0.030, 0.021]), ("ring", [0.048, 0.028, 0.020]),
                                           ("pinky", [0.038, 0.021, 0.018])])
def test_legacy_segment_lengths(model, chain, lengths):
    ch = next(c for c in model.spec.chains if c["name"] == chain)
    assert [lk["length"] for lk in ch["links"]] == lengths


def test_legacy_converted_base_positions(model):
    expected = {"thumb": [0.033, 0.035, 0.003], "index": [0.026, 0.088, 0.0], "middle": [0.008, 0.097, 0.0],
                "ring": [-0.011, 0.092, 0.0], "pinky": [-0.029, 0.081, 0.0]}
    for ch in model.spec.chains:
        assert ch["base_position"] == expected[ch["name"]]
    assert next(c for c in model.spec.chains if c["name"] == "thumb")["rest_y"] == [0.030, 0.021, 0.0]


def test_bounds_separated_and_anatomical_undecided(model):
    for j in model.spec.raw["joints"]:
        assert j["anatomical_bounds"] is None, j["name"]          # UNDECIDED, never substituted
        assert len(j["visualization_bounds"]) == 2
    vb = model.spec.visualization_bounds
    deg = lambda n: tuple(round(math.degrees(v), 3) for v in vb[n])
    assert deg("thumb_cmc_abd") == (-65, 65) and deg("thumb_cmc_flex") == (-45, 75)
    assert deg("index_mcp_flex") == (0, 105) and deg("pinky_dip_flex") == (0, 90) and deg("wrist_dev") == (-30, 30)
    assert model.spec.limits == model.spec.visualization_bounds    # alias is visualization-only


def test_presets_complete_and_within_visualization_bounds(model):
    lim = model.spec.visualization_bounds
    for required in ("neutral", "open", "fist", "point", "pinch", "spread"):
        assert required in model.spec.presets
    for name, q in model.spec.presets.items():
        assert set(q) == set(model.joint_names), name
        for j, v in q.items():
            assert lim[j][0] - 1e-12 <= v <= lim[j][1] + 1e-12, (name, j, v)
    assert all(v == 0 for v in model.spec.presets["neutral"].values())


def test_ring_undecided(model):
    r = model.spec.raw["ring"]
    assert r["status"] == "UNDECIDED" and r["wearing_finger"] is None and r["physical_origin"] is None
    assert "ring_mount" not in model.spec.raw
