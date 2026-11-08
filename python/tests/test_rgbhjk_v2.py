"""RGB-HJK adapter v2 (M5 semantic audit): verbatim originals, included-angle observation model, masks, no inference of
unobservable joints, observation-space MCP comparison. Uses the committed CC BY 4.0 subset."""
import json
import math
from pathlib import Path
import numpy as np
import pytest

from gesture_os import HandModel
from gesture_os.datasets import rgbhjk as R
from gesture_os.reference_schema import validate

DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def rg():
    return json.loads((DATA / "rgbhjk_subset.json").read_text())


@pytest.fixture(scope="module")
def frames(rg):
    return R.rows_from_table(rg["header"], [tuple(r) for r in rg["rows"]])


def test_originals_kept_verbatim_with_ids_and_masks(rg, frames):
    h = rg["header"]
    for row, f in zip([r for r in rg["rows"] if r[0] is not None], frames):
        assert f["source_trial_id"] == row[h.index("Trial_ID")] and f["source_grasp_id"] == row[h.index("Grasp_ID")]
        for c in R.COLUMNS:
            v = row[h.index(c)]
            assert f["valid"][c] == (v is not None)
            if v is not None:
                assert f[R.QUANTITY][c] == v                       # exact original value, no rounding
                assert f["angles_rad"][c] == pytest.approx(math.radians(v), abs=1e-15)
    assert R.ADAPTER_VERSION == "rgbhjk-adapter@3" and R.QUANTITY == "included_angle_3d_deg"
    assert all(f["observed_block_id"] == f["source_trial_id"] and f["paper_literal_alternative"]["grasp_category"] == f["source_grasp_id"] for f in frames)
    assert R.INTERPRETATION["I1_status_owner"]["status"] == "PROVISIONAL_INTERNAL_MAPPING"


def test_interpretation_flags_conflict_and_unresolved_names():
    assert R.INTERPRETATION["I1_ids"]["status"] == "CONFLICT_RESOLVED_BY_DATA"
    assert "grasp category" in R.INTERPRETATION["I1_ids"]["publication_table5"]
    assert R.INTERPRETATION["I2_block_names"]["status"] == "UNRESOLVED"
    assert R.INTERPRETATION["I3_angle_definition"]["status"] == "CONFIRMED_BY_PUBLICATION"
    assert set(R.TRIPLETS) == set(R.COLUMNS)


def test_session_keeps_originals_masks_and_no_joint_angles(frames):
    s = R.to_reference_session("01", frames, "raw", {c: 0.02 for c in R.COLUMNS})
    assert validate(s) == []
    f0 = s["trials"][0]["frames"][0]
    assert set(f0[R.QUANTITY]) == {c for c, ok in f0["derived_angle_valid"].items() if ok}
    assert all("joint_angles" not in f for t in s["trials"] for f in t["frames"])
    assert all(t["task"] == "custom" and t["task_label_status"] == "UNRESOLVED" for t in s["trials"])
    assert s["derived_angle_definitions"]["Index_MCP"]["landmark_triplet"] == [0, 5, 6]
    assert s["derived_angle_definitions"]["Index_MCP"]["uncertainty_rad"] == 0.02
    f0["derived_angle_valid"]["Index_MCP"] = not f0["derived_angle_valid"]["Index_MCP"]
    assert any("disagrees" in p for p in validate(s))


def test_planar_identity_and_mcp_is_not_a_flexion_angle():
    m = HandModel()
    im = R.IncludedAngleModel(m)
    # planar joints: included = pi - |q| exactly (identity, both signs)
    for q in (-0.2, 0.0, 0.7):
        L = m.forward(dict(m.preset("neutral"), index_pip_flex=q), "right").landmarks
        assert R.included_angles(L)[R.COLUMNS.index("Index_PIP")] == pytest.approx(math.pi - abs(q), abs=1e-9)
    # MCP: neutral value differs from 180 deg (palm geometry) and is the maximum over flexion at abduction 0
    grid = np.radians(np.arange(-40, 90.1, 1.0))
    y = im.mcp_curve("index", grid)
    assert abs(math.degrees(grid[int(np.argmax(y))])) < 1.0
    assert math.degrees(y.max()) < 179.0
    # +q and -q give (nearly) the same included angle: the flexion sign is not observable
    assert abs(im.mcp_curve("index", np.radians([20.0]))[0] - im.mcp_curve("index", np.radians([-20.0]))[0]) < math.radians(1.0)
    # abduction changes the included angle: one scalar mixes two DOF
    assert abs(im.mcp_curve("index", np.radians([20.0]), math.radians(10))[0] - im.mcp_curve("index", np.radians([20.0]))[0]) > math.radians(0.5)


def test_conditional_mcp_flex_is_labelled_and_reports_unreachable():
    im = R.IncludedAngleModel(HandModel())
    hi = im.conditional_mcp_flex("index", math.radians(179.5))
    assert hi["reachable_with_zero_abduction"] is False and hi["roots_rad"] == []
    mid = im.conditional_mcp_flex("index", math.radians(120))
    assert mid["reachable_with_zero_abduction"] and len(mid["roots_rad"]) == 2      # +/- flexion roots


def test_not_inferred_joints_are_listed():
    for j in ("thumb_cmc_flex", "thumb_cmc_abd", "index_mcp_abd", "index_dip_flex"):
        assert j in R.NOT_INFERRED
