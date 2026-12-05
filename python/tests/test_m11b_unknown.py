"""M11b unknown-gesture handling: background class (B), open-set scorers (C), release-confirmed commands (synthetic, R0)."""
import numpy as np
import pytest

from gesture_os.rt.interaction import InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import WindowDecision
from gesture_os.rt.safeguards import OpenSetModel
from gesture_os.sensing import rejection as RJ

HOP_NS = 50_000_000


def clusters(rng, spec, n=300, d=6, sd=1.0):
    X, y = [], []
    for name, m in spec.items():
        X.append(rng.normal(np.asarray(m, float), sd, (n, d))); y += [name] * n
    return np.concatenate(X), np.array(y)


def vec(i, a=4.0, d=6):
    v = np.zeros(d); v[i] = a
    return v


def test_pooled_scorer_equals_m10_open_set_model():
    rng = np.random.default_rng(0)
    X, y = clusters(rng, {"rest": vec(0, 0), "a": vec(0), "b": vec(1)})
    Xt = rng.normal(0, 3, (50, 6))
    assert np.allclose(RJ.OpenSetScorer("pooled").fit(X, y).distance(Xt), OpenSetModel().fit(X, y).distance(Xt))


@pytest.mark.parametrize("kind", ["pooled", "class", "knn"])
def test_open_set_rejects_an_unseen_far_category_at_calibrated_frr(kind):
    rng = np.random.default_rng(1)
    X, y = clusters(rng, {"rest": vec(0, 0), "a": vec(0), "b": vec(1)})
    groups = np.tile(np.repeat([1, 2, 3], 100), 3)
    oof = np.empty(len(X))
    for g in (1, 2, 3):
        te = groups == g
        oof[te] = RJ.OpenSetScorer(kind).fit(X[~te], y[~te]).distance(X[te])
    tau = RJ.calibrate_upper(oof, y, 0.05)
    s = RJ.OpenSetScorer(kind).fit(X, y)
    Xk, yk = clusters(rng, {"a": vec(0), "b": vec(1)}, n=1000)
    assert 0.02 < np.mean(s.distance(Xk) > tau) < 0.10                  # realized FRR near nominal 5 %
    Xu = rng.normal(vec(2, 8.0), 1.0, (1000, 6))                        # a category never seen in training
    assert np.mean(s.distance(Xu) > tau) > 0.95


def test_knn_handles_a_bimodal_class_that_a_single_mean_cannot():
    rng = np.random.default_rng(2)
    a = np.concatenate([rng.normal(vec(0, 6.0), 0.7, (300, 6)), rng.normal(vec(0, -6.0), 0.7, (300, 6))])
    X = np.concatenate([a, rng.normal(vec(1, 6.0), 0.7, (600, 6))])
    y = np.array(["a"] * 600 + ["b"] * 600)
    between = rng.normal(np.zeros(6), 0.7, (200, 6))                    # between the two modes of "a": near its mean
    pool, knn = RJ.OpenSetScorer("pooled").fit(X, y), RJ.OpenSetScorer("knn").fit(X, y)
    # relative to points on the modes: the single class mean sees the gap as MORE typical, kNN as less typical
    assert np.median(pool.distance(between)) / np.median(pool.distance(a)) < 1.0
    assert np.median(knn.distance(between)) / np.median(knn.distance(a)) > 1.3


def test_open_set_kind_is_validated():
    with pytest.raises(ValueError):
        RJ.OpenSetScorer("svm")


def test_background_model_flags_seen_unknown_and_labels_with_vocabulary():
    rng = np.random.default_rng(3)
    X, y = clusters(rng, {"rest": vec(0, 0), "a": vec(0), "b": vec(1), "unk:u1": vec(2), "unk:u2": vec(3)})
    m = RJ.BackgroundModel().fit(X, y)
    Xu = rng.normal(vec(2), 1.0, (500, 6))
    Xk = rng.normal(vec(0), 1.0, (500, 6))
    su, sk = m.scores(Xu), m.scores(Xk)
    assert set(np.unique(su["label"])) <= {"rest", "a", "b"}           # never an 'unk:' label
    assert np.median(su["background"]) > 0 > np.median(sk["background"])
    assert np.mean(sk["label"] == "a") > 0.95
    with pytest.raises(ValueError):
        RJ.BackgroundModel().fit(X[~np.char.startswith(y.astype(str), "unk:")], y[~np.char.startswith(y.astype(str), "unk:")])


# ----------------------------------------------------------------------------- release-confirmed commands
def manager(mode="release", **kw):
    cfg = InteractionConfig(activation_label="hand_open", clutch_label="hand_close", gesture_actions={"wrist_flexion": "volume_down"},
                            confirm_windows=5, auto_disarm_after_actions=1, command_confirmation=mode, **kw)
    return InteractionManager(cfg)


def drive(im, labels, k0=0):
    cmds = []
    for k, lab in enumerate(labels):
        for c in im.update(WindowDecision(lab, 0.99, (k0 + k) * HOP_NS, 0, {})):
            cmds.append((k0 + k, c.kind, c.name))
    return cmds


def armed(mode="release", **kw):
    im = manager(mode, **kw)
    drive(im, ["rest"] * 10 + ["hand_open"] * 10 + ["rest"] * 25)          # refractory 0.8 s passes during the rest
    assert im.state == "ARMED"
    return im


def test_release_confirmation_fires_on_release_only():
    im = armed()
    c = drive(im, ["wrist_flexion"] * 12 + ["rest"] * 3, k0=45)
    acts = [k for k, kind, _ in c if kind == "action"]
    assert acts == [45 + 12]                                              # first quiet window after the brief hold
    assert any(e.startswith("pending:wrist_flexion") for _, e in im.events)
    assert im.state == "DISARMED"                                          # one-shot


def test_release_confirmation_cancels_prolonged_hold_and_locks_out_until_quiet():
    im = armed()
    c = drive(im, ["wrist_flexion"] * 60 + ["rest"] * 3, k0=45)          # 3 s hold >> 1.5 s after confirmation
    assert not [x for x in c if x[1] == "action"]
    assert any(e == "cancelled:held too long" for _, e in im.events)


def test_release_confirmation_cancels_when_another_gesture_follows():
    im = armed()
    c = drive(im, ["wrist_flexion"] * 8 + ["lateral_prehension"] * 5 + ["rest"] * 3, k0=45)
    assert not [x for x in c if x[1] == "action"]
    assert any(e == "cancelled:other gesture before release" for _, e in im.events)


def test_release_confirmation_tolerates_transition_windows():
    im = armed()
    c = drive(im, ["wrist_flexion"] * 8 + ["wrist_extension"] * 2 + ["rest"] * 3, k0=45)
    assert [x for x in c if x[1] == "action"]


def test_default_mode_unchanged_and_clutch_not_release_confirmed():
    im = armed("none")
    c = drive(im, ["wrist_flexion"] * 6, k0=45)
    assert [k for k, kind, _ in c if kind == "action"] == [45 + 4]        # issued on the 5th confirmation window
    im = armed()
    c = drive(im, ["hand_close"] * 8 + ["rest"], k0=45)
    kinds = [kind for _, kind, _ in c]
    assert "start_continuous" in kinds and "stop" in kinds


def test_unknown_confirmation_mode_rejected():
    with pytest.raises(ValueError):
        manager("double")


def test_gesture_confirmation_needs_release_then_open_hand_within_window():
    im = armed("gesture")
    c = drive(im, ["wrist_flexion"] * 10 + ["rest"] * 4 + ["hand_open"] * 4 + ["rest"] * 3, k0=45)
    acts = [k for k, kind, _ in c if kind == "action"]
    assert acts == [45 + 10 + 4 + 2]                                      # third confirmation window
    assert any(e.startswith("awaiting_confirmation") for _, e in im.events)


def test_gesture_confirmation_cancels_without_confirmation():
    im = armed("gesture")
    c = drive(im, ["wrist_flexion"] * 10 + ["rest"] * 50, k0=45)         # 2.5 s of rest, no confirmation
    assert not [x for x in c if x[1] == "action"]
    assert any(e == "cancelled:no confirmation" for _, e in im.events)


def test_gesture_confirmation_cancels_on_other_movement():
    im = armed("gesture")
    c = drive(im, ["wrist_flexion"] * 10 + ["rest"] * 2 + ["lateral_prehension"] * 6 + ["hand_open"] * 4, k0=45)
    assert not [x for x in c if x[1] == "action"]
    assert any(e == "cancelled:other gesture instead of confirmation" for _, e in im.events)


# ----------------------------------------------------------------------------- study tool (no GRABMyo data needed)
def _tool():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python/tools"))
    import m11b_unknown_study as U
    return U


def test_category_folds_partition_the_unknown_categories():
    U = _tool()
    flat = [g for f in U.FOLDS for g in f]
    assert sorted(flat) == sorted(U.UNKNOWN) and len(set(flat)) == len(flat) == 9
    assert not (set(U.UNKNOWN) & set(U.GESTURES))                        # unknown categories are never vocabulary
    assert U.groups_of(2, 0, 3) == ("unseen",) and U.groups_of(3, 0, 3) == ("seen",) and U.groups_of(3, 0, 1) == ("unseen", "seen")


def test_unseen_categories_never_enter_training_and_open_set_uses_vocabulary_only():
    U = _tool()
    rng = np.random.default_rng(5)
    F = {}
    for s in (2, 3):
        for i, g in enumerate(list(U.GESTURES) + list(U.UNKNOWN)):
            for t in range(1, 8):
                F[(s, g, t)] = rng.normal(vec(i % 6, 3.0 + i), 1.0, (12, 6))
    b = U.fit_bundle(F, {"vocab": {2: ((1, 2, 3), 1.0)}, "bg": {2: ((1, 2, 3), 1.0)}})
    for f, m in enumerate(b.bg):
        labels = {str(c) for c in m.lda_.classes_}
        assert not any(U.unk_label(g) in labels for g in U.FOLDS[f])                       # unseen in this fold
        assert all(U.unk_label(g) in labels for g in U.UNKNOWN if g not in U.FOLDS[f])
    assert all(not str(c).startswith("unk:") for c in b.lda.classes_)                       # vocabulary model and C scorers
    assert set(map(str, b.lda.classes_)) == set(U.GESTURES.values())


def test_combined_systems_are_fixed_by_design_and_fold_dependence_is_marked():
    U = _tool()
    sel = U.m11_selection()
    S = {s["name"]: s for s in U.systems("knn", sel)}
    assert S["A+BC:knn+release (combined D1)"]["confirmation"] == "release"
    assert S["A+BC:knn+gesture (combined D2)"]["intended"] == "intended_gconfirm"
    assert S["A+B"]["fold_dependent"] and S["A+BC:knn"]["fold_dependent"] and not S["A+C:knn"]["fold_dependent"]
    assert S["D+post0.9 (M10 control)"]["fam"] == "D" and S["A+post0.9 (M11 leading)"]["method"] == "post0.9"


def test_stored_study_is_shadow_only_frozen_first_and_report_reproducible(tmp_path, monkeypatch):
    import json
    U = _tool()
    o = json.loads(U.OUT_PATH.read_text())
    sel = json.loads(U.SEL_PATH.read_text())
    assert o["executed_external_actions"] == 0 and "NOT E1 evidence" in o["evidence"]
    assert sel["frozen_utc"] <= o["generated_utc"] and sel["participants"] == list(range(1, 11))
    assert o["selection"]["c_star"] == sel["c_star"]
    monkeypatch.setattr(U, "REPORT", tmp_path / "r.md")
    U.report(o)
    assert (tmp_path / "r.md").read_text() == U.REPORT.__class__(U.ROOT / "docs/reports/m11b-unknown-study.md").read_text()
