"""M12 §6 session-separability gate (no classifier fallback for continuous control) and the re-reading of stored M11b
release / unknown-gesture results against the revision-4 screening and provisional gates."""
import json
import sys
from pathlib import Path

from gesture_os.rt.interaction import InteractionConfig, InteractionManager
from gesture_os.rt.pipeline import WindowDecision

ROOT = Path(__file__).resolve().parents[2]
HOP_NS = 50_000_000
SEP = {"separable": True, "threshold": 1.0, "clutch_q": 2.0, "rest_q": 0.5}
NONSEP = {"separable": False, "threshold": None, "clutch_q": 0.4, "rest_q": 0.6}


def drive(im, seq, k0=0):
    out = []
    for j, lab in enumerate(seq):
        out += im.update(WindowDecision(lab, 0.99, (k0 + j) * HOP_NS, 0, {}))
    return out, k0 + len(seq)


def armed(require=True, cal=None):
    cfg = InteractionConfig(activation_label="hand_open", clutch_label="hand_close", confirm_windows=3,
                            gesture_actions={"index_extension": "scroll_down"}, require_release_detector=require)
    im = InteractionManager(cfg)
    if cal is not None:
        im.set_release_detector(cal)
    _, k = drive(im, ["rest"] * 10 + ["hand_open"] * 10 + ["rest"] * 20)
    assert im.state == "ARMED"
    return im, k


def test_default_reproduces_m11b_clutch_without_a_detector():
    im, k = armed(require=False)
    out, _ = drive(im, ["hand_close"] * 5, k)
    assert any(c.kind == "start_continuous" for c in out) and im.state == "ENGAGED" and im.continuous_control_available


def test_gate_refuses_the_clutch_without_a_separable_detector_but_keeps_discrete_gestures():
    for cal in (None, NONSEP):
        im, k = armed(cal=cal)
        assert not im.continuous_control_available
        out, k = drive(im, ["hand_close"] * 8, k)
        assert not any(c.kind == "start_continuous" for c in out) and im.state == "ARMED"
        assert sum(e[1].startswith("clutch_refused") for e in im.events) == 1        # logged once per clutch attempt
        out, _ = drive(im, ["rest"] * 2 + ["index_extension"] * 3, k)
        assert [c.name for c in out if c.kind == "action"] == ["scroll_down"]        # discrete gestures unaffected


def test_separable_detector_allows_the_clutch_and_its_withdrawal_stops_at_once():
    im, k = armed(cal=SEP)
    out, k = drive(im, ["hand_close"] * 4, k)
    assert any(c.kind == "start_continuous" for c in out) and im.state == "ENGAGED"
    t = k * HOP_NS - 20_000_000
    out = im.set_release_detector(NONSEP, t)
    assert [c.kind for c in out] == ["stop", "state"] and out[0].t_window_end_device_ns == t and im.state == "ARMED"
    assert im.log[-1]["why"].startswith("release detector not separable")
    out, k = drive(im, ["hand_close"] * 4 + ["rest"] + ["hand_close"] * 4, k)       # no restart, not even after a quiet window
    assert not any(c.kind == "start_continuous" for c in out)
    im.set_release_detector(SEP, k * HOP_NS)
    out, _ = drive(im, ["rest"] + ["hand_close"] * 4, k)
    assert any(c.kind == "start_continuous" for c in out)


def test_installing_a_separable_detector_while_engaged_changes_nothing_and_stops_stay_available():
    im, k = armed(cal=SEP)
    _, k = drive(im, ["hand_close"] * 4, k)
    assert im.set_release_detector(SEP, k * HOP_NS) == [] and im.state == "ENGAGED"
    out, _ = drive(im, ["rest"], k)                                                  # classifier stop path still works
    assert [c.kind for c in out][:1] == ["stop"] and im.state == "ARMED"
    im2, k2 = armed(cal=SEP)
    _, k2 = drive(im2, ["hand_close"] * 4, k2)
    assert [c.kind for c in im2.external_release(k2 * HOP_NS)] == ["stop", "state"]


def test_stored_m11b_results_fail_every_revision_4_screen_and_the_output_is_fresh(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "python/tools"))
    import m12_stored_evaluation as M
    out = M.analyse()
    S = out["summary"]
    assert not S["release_any_strict_census_pass"] and not S["release_any_premature_level_met"]
    assert not S["unknown_any_u1_screening_pass"] and not S["unknown_any_intended_success_ge_95"]
    assert not any(r["u1_creditable"] for r in out["unknown"])
    assert S["release_lowest_premature_upper_per_min"]["rate_ci"][1] > 3.0
    sel = next(r for r in out["release"] if r["group"] == "heldout_P11-20" and r["day"] == "same_day" and r["arm"] == "classifier_only")
    assert sel["releases"] == 77 and sel["premature_stops"] == 57 and sel["sessions_not_separable"] == 3
    d2 = next(r for r in S["tradeoff_heldout_same_day"] if "D2" in r["system"])
    lead = next(r for r in S["tradeoff_heldout_same_day"] if "M11 leading" in r["system"])
    assert d2["accidental_per_armed_episode"] < lead["accidental_per_armed_episode"]
    assert d2["intended_episode_success"] < lead["intended_episode_success"]          # the trade-off, not a free lunch
    stored = json.loads((ROOT / "web/samples/m12_stored_evaluation.json").read_text())
    assert stored == json.loads(json.dumps(out))                                     # committed output matches the inputs
    assert (ROOT / "docs/reports/m12-stored-results-vs-r4.md").read_text() == M.report(out)
