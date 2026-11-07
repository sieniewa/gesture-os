import json
import math
import numpy as np
import pytest
from gesture_os import metrics
from gesture_os.conventions import (finger_spread, signed_from_spread, convert_sequence, sequence_convention,
                                    SIGNED, LEGACY_SPREAD, SPREAD_SIGN)
from gesture_os.schema import PoseSequence, PoseFrame, Provenance


def tip_x_spacing(model, q, a, b):
    L = model.forward(q).landmarks
    return abs(L[a][0] - L[b][0])


def test_spec_declares_signed_convention(model):
    jc = model.spec.raw["joint_conventions"]
    assert jc["mcp_abd"] == SIGNED and jc["finger_spread"]["sign"] == SPREAD_SIGN
    for ch in model.spec.chains[1:]:
        assert ch["links"][0]["rotations"][0]["sign"] == 1


def test_open_has_zero_spread_and_spread_preset_spreads_outward(model):
    assert all(v == 0 for v in finger_spread(model.preset("open")).values())
    sp = finger_spread(model.preset("spread"))
    assert sp["index"] > 0 and sp["ring"] > 0 and sp["pinky"] > 0     # outward from the middle ray
    assert model.preset("spread")["index_mcp_abd"] < 0                 # stored signed value: index radial = negative
    assert tip_x_spacing(model, model.preset("spread"), 8, 20) > tip_x_spacing(model, model.preset("open"), 8, 20) + 0.02


@pytest.mark.parametrize("finger,tip,neighbor", [("index", 8, 12), ("ring", 16, 12), ("pinky", 20, 16)])
def test_positive_spread_moves_away_from_neighbor_toward_outside(model, finger, tip, neighbor):
    q = dict(model.preset("neutral"))
    q.update({k: v for k, v in signed_from_spread({finger: 0.25}).items() if v is not None})
    d0 = np.linalg.norm(model.forward(model.preset("neutral")).landmarks[tip] - model.forward(model.preset("neutral")).landmarks[neighbor])
    d1 = np.linalg.norm(model.forward(q).landmarks[tip] - model.forward(q).landmarks[neighbor])
    assert d1 > d0 + 0.005


def test_middle_spread_is_radial_positive(model):
    q = dict(model.preset("neutral"))
    q.update({k: v for k, v in signed_from_spread({"middle": 0.25}).items() if v is not None})
    assert model.forward(q).landmarks[12][0] > model.forward(model.preset("neutral")).landmarks[12][0]


def test_spread_roundtrip():
    q = {"index_mcp_abd": 0.1, "middle_mcp_abd": -0.2, "ring_mcp_abd": 0.3, "pinky_mcp_abd": None}
    back = signed_from_spread(finger_spread(q))
    assert back == {"index_mcp_abd": pytest.approx(0.1), "middle_mcp_abd": pytest.approx(-0.2),
                    "ring_mcp_abd": pytest.approx(0.3), "pinky_mcp_abd": None}


def _legacy_file():
    return {"schema": "gesture-os/pose-sequence@1", "units": {"length": "m", "angle": "rad", "time": "ns"},
            "handedness": "right", "model": {"id": "gos-handlab-kinematic", "version": "0.4.1"},
            "provenance": {"kind": "synthetic"},
            "frames": [{"t_ns": 0, "joints": {"index_mcp_abd": 0.2, "middle_mcp_abd": 0.05, "ring_mcp_abd": 0.1, "pinky_mcp_abd": None}}]}


def test_old_files_detected_and_converted_explicitly():
    d = _legacy_file()
    assert sequence_convention(d) == LEGACY_SPREAD
    c = convert_sequence(d, SIGNED)
    j = c["frames"][0]["joints"]
    assert j == {"index_mcp_abd": -0.2, "middle_mcp_abd": -0.05, "ring_mcp_abd": 0.1, "pinky_mcp_abd": None}
    assert c["joint_conventions"]["mcp_abd"] == SIGNED and "converted" in c["provenance"]["notes"]
    assert d["frames"][0]["joints"]["index_mcp_abd"] == 0.2            # input untouched
    assert convert_sequence(c, LEGACY_SPREAD)["frames"][0]["joints"] == d["frames"][0]["joints"]


def test_loading_old_file_keeps_values_but_records_convention():
    seq = PoseSequence.from_json(_legacy_file())
    assert seq.joint_conventions["mcp_abd"] == LEGACY_SPREAD
    assert seq.frames[0].joints["index_mcp_abd"] == 0.2                # not silently inverted


def test_evaluation_refuses_mixed_conventions(model):
    q = model.preset("open")
    a = PoseSequence(handedness="right", provenance=Provenance(kind="synthetic"), frames=[PoseFrame(t_ns=0, joints=q)])
    b = PoseSequence(handedness="right", provenance=Provenance(kind="synthetic"), frames=[PoseFrame(t_ns=0, joints=q)],
                     joint_conventions={"mcp_abd": LEGACY_SPREAD})
    with pytest.raises(ValueError, match="conventions differ"):
        metrics.evaluate_sequences(model, a, b)


# ------------------------------------------------------------------ M3a: all four fingers, both hands, neutral and splayed
RADIAL_WORLD_X = {"right": 1.0, "left": -1.0}
SPREAD_DIR = {"index": "radial", "middle": "radial", "ring": "ulnar", "pinky": "ulnar"}   # positive spread direction
TIPS = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}


@pytest.mark.parametrize("hand", ["right", "left"])
@pytest.mark.parametrize("finger", list(TIPS))
@pytest.mark.parametrize("start", ["neutral", "spread"])
def test_spread_and_signed_abduction_directions(model, hand, finger, start):
    base = model.preset(start)
    q_sp = dict(base); q_sp.update({k: v + base[k] for k, v in signed_from_spread({finger: 0.15}, hand).items() if v is not None})
    q_sg = dict(base, **{f"{finger}_mcp_abd": base[f"{finger}_mcp_abd"] + 0.15})
    L0 = model.forward(base, hand).landmarks[TIPS[finger]]
    dx_spread = (model.forward(q_sp, hand).landmarks[TIPS[finger]][0] - L0[0]) * RADIAL_WORLD_X[hand]   # + = radial
    dx_signed = (model.forward(q_sg, hand).landmarks[TIPS[finger]][0] - L0[0]) * RADIAL_WORLD_X[hand]
    assert dx_signed < -1e-3                                                       # stored +abd: ulnar for every finger
    assert (dx_spread > 1e-3) == (SPREAD_DIR[finger] == "radial")                  # +spread: outward (middle: radial)
    assert finger_spread(q_sp, hand)[finger] == pytest.approx(finger_spread(base, hand)[finger] + 0.15)


def test_spread_mapping_rejects_unknown_hand():
    with pytest.raises(ValueError):
        finger_spread({}, "both")
