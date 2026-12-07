"""M14a audit finding D: revision-5 clustered intervals (U1, P2) are labelled APPROXIMATE; values unchanged; report @7.

R0 tests on synthetic result files (no participant data exists)."""
import copy

from test_m13_stats_r5 import PLAN4, obs5, results5, run

from gesture_os.sensing import gates_v2
from gesture_os.sensing.gates_v2 import CLUSTERED_INTERVAL_STATUS, REPORT_SCHEMA_R4, REPORT_SCHEMA_R5, REPORT_SCHEMA_R5_1


def test_clustered_intervals_are_labelled_approximate_with_unchanged_values():
    miss = {"DEV01": (5, 6), "DEV02": (4, 5), "DEV03": (25, 20), "DEV04": (3, 4), "DEV05": (6, 5)}
    rep, g = run(obs5(), results5(obs5(), p2_miss=miss))
    assert rep["schema"] == REPORT_SCHEMA_R5_1 == "gesture-os/e1-gate-report@7" and REPORT_SCHEMA_R5 == "gesture-os/e1-gate-report@6"
    u = g["U1-unknown-screening"]
    assert u["interval_method"]["status"] == "APPROXIMATE" and u["interval_method"]["coverage_demonstrated"] is False
    aw = g["P2-after-redonning"]["revision5"]["participant_aware_pooled"]
    assert aw["interval_method"]["status"] == "APPROXIMATE" and "conservative)" not in aw["method"]
    assert "APPROXIMATE" in aw["method"]
    # the numbers are the revision-5 numbers: same design effect, same bound as the @6 computation
    rep0, g0 = run(obs5(), results5(obs5()))
    u0 = g0["U1-unknown-screening"]
    assert abs(u0["cluster_adjustment"]["deff"] - 3.95) < 1e-9 and u0["zero_event_episodes_needed_with_deff"] == 1182


def test_label_text_points_to_the_proposed_coverage_study_and_revision_4_is_untouched():
    assert "docs/m14a/clustered-intervals.md" in CLUSTERED_INTERVAL_STATUS["use"]
    s = copy.deepcopy(CLUSTERED_INTERVAL_STATUS)
    assert s["status"] == "APPROXIMATE" and len(s["why"]) == 3
    o4 = obs5()
    rep4, g4 = run(o4, results5(o4), plan=PLAN4)
    assert rep4["schema"] == REPORT_SCHEMA_R4 and "interval_method" not in g4["U1-unknown-screening"]
    assert gates_v2.REPORT_SCHEMA_R4 == "gesture-os/e1-gate-report@5"
