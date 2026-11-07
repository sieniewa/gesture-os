def test_joint_counts(model):
    s = model.spec
    assert len(s.finger_joint_names) == 20
    assert s.wrist_joint_names == ["wrist_flex", "wrist_dev"]
    assert [j["index"] for j in s.raw["joints"]] == list(range(22))


def test_landmarks_mediapipe_order(model):
    names = model.spec.landmark_names
    assert len(names) == 21 and names[0] == "WRIST" and names[4] == "THUMB_TIP"
    assert names[8] == "INDEX_TIP"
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


def test_presets_complete_and_within_limits(model):
    lim = model.spec.limits
    for required in ("neutral", "open", "fist", "point", "pinch", "spread"):
        assert required in model.spec.presets
    for name, q in model.spec.presets.items():
        assert set(q) == set(model.joint_names), name
        for j, v in q.items():
            assert lim[j][0] - 1e-12 <= v <= lim[j][1] + 1e-12, (name, j, v)
    assert all(v == 0 for v in model.spec.presets["neutral"].values())
