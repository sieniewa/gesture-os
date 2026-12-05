"""M13 §2 per-restart correction research evaluator. R0 SOFTWARE CHECKS ONLY: the DRDY edges below are generated, so these
tests show the decision logic, not any property of PiEEG-16 hardware. No correction is ever applied."""
import numpy as np

from gesture_os.rt.sync import per_restart_assessment, sim_drdy_edges

FS = 1000.0
CV = {"verified": True, "method": "probe", "evidence_ref": "LA capture of both CLK pins (hypothetical)"}


def restart(i, phase_us, seconds=600.0, ppm=0.0, val_err_us=5.0, read=True, drop=False, raw=True):
    a = sim_drdy_edges(FS, seconds)
    b = sim_drdy_edges(FS, seconds, phase_us=phase_us, ppm=ppm)
    idx = np.arange(len(b))
    if drop:
        idx = np.delete(idx, 100)
    return {"restart": i, "duration_s": seconds, "drdy_a_ns": a, "drdy_b_ns": b,
            "read_b_ns": (b + 30_000) if read else None, "sample_index": idx,
            "validation_delay_us": [phase_us + val_err_us, phase_us - val_err_us], "validation_method": "common test sine (hypothetical)",
            "raw_preserved": {"uncorrected_timestamps": raw, "raw_values": raw}}


SYNC = {"verdict": "COMMON_CLOCK_PHASE_VARIES", "start_relation": {"spread_us": 410.0}}


def test_all_criteria_met_gives_a_proposal_never_an_applied_correction():
    r = per_restart_assessment(FS, SYNC, CV, [restart(i, p) for i, p in enumerate((120.0, 530.0, 870.0))])
    assert r["status"] == "PROPOSE_FOR_APPROVAL", r["failed"]
    assert r["applied"] is False and "never applied automatically" in r["statement"]
    assert [round(x["phase_us"]) for x in r["restarts"]] == [120, 530, 870]


def test_separate_clocks_fail_the_sync_gate_and_synchronized_is_not_applicable():
    assert per_restart_assessment(FS, {"verdict": "SEPARATE_CLOCKS"}, CV, [])["status"] == "FAIL_SYNC_GATE"
    assert per_restart_assessment(FS, {"verdict": "SYNCHRONIZED"}, CV, [])["status"] == "NOT_APPLICABLE"
    assert per_restart_assessment(FS, {"verdict": "INDETERMINATE"}, CV, [])["status"] == "NOT_PROPOSABLE"


def test_each_missing_prerequisite_blocks_the_proposal():
    ok = [restart(i, p) for i, p in enumerate((120.0, 530.0, 870.0))]
    cases = {
        "1_shared_clock_verified_independently": dict(cv={"verified": True, "method": "drdy_frequency"}),
        "2_restarts_and_sustained": dict(rs=ok[:2]),
        "3_sampling_offset_vs_readout": dict(rs=ok[:2] + [restart(2, 870.0, read=False)]),
        "6_within_recording_stability": dict(rs=ok[:2] + [restart(2, 870.0, ppm=0.5)]),
        "7_independent_validation": dict(rs=ok[:2] + [restart(2, 870.0, val_err_us=80.0)]),
        "8_raw_preserved_no_concealed_dropouts": dict(rs=ok[:2] + [restart(2, 870.0, drop=True)]),
    }
    for crit, kw in cases.items():
        r = per_restart_assessment(FS, SYNC, kw.get("cv", CV), kw.get("rs", ok))
        assert r["status"] == "NOT_PROPOSABLE" and crit in r["failed"], (crit, r["failed"])
    r = per_restart_assessment(FS, SYNC, CV, ok[:2] + [restart(2, 870.0, seconds=120.0)])
    assert "2_restarts_and_sustained" in r["failed"]
