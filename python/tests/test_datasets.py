"""External dataset adapters (M4): RGB-HJK (R1, MediaPipe interior angles) and BHaM (marker mocap + OpenSim IK).
Uses small committed CC BY 4.0 subsets (tests/data/*.json); the full datasets are not in the repository."""
import json
import math
from pathlib import Path
import numpy as np
import pytest

from gesture_os import HandModel
from gesture_os.datasets import rgbhjk_v1 as R          # historical M4 adapter (PRE_SEMANTIC_AUDIT) regression
from gesture_os.datasets import bham as B
from gesture_os.reference_schema import validate

DATA = Path(__file__).parent / "data"


@pytest.fixture(scope="module")
def rg():
    return json.loads((DATA / "rgbhjk_subset.json").read_text())


def test_rgbhjk_parse_units_gaps_and_semantics(rg):
    fr = R.rows_from_table(rg["header"], [tuple(r) for r in rg["rows"]])
    gaps = [f for f in fr if not f["angles_rad"]]
    act = [f for f in fr if f["angles_rad"]]
    assert len(gaps) >= 1 and len(act) == 40 and len(fr) == len(rg["rows"])                        # all-NaN rest rows kept as explicit gaps
    assert all(len(f["angles_rad"]) == 11 for f in act)
    assert all(0 <= v <= math.pi for f in act for v in f["angles_rad"].values())       # degrees -> radians
    assert all(isinstance(f["t_ns"], int) for f in fr) and fr[0]["t_ns"] < fr[-1]["t_ns"]
    assert act[0]["repetition"] == (act[0]["grasp_id"] - 1) % 5 + 1
    with pytest.raises(ValueError):
        R.rows_from_table(rg["header"][:-1], [])
    bad = list(rg["rows"][40]); bad[rg["header"].index("Index_PIP")] = 190.0
    with pytest.raises(ValueError):
        R.rows_from_table(rg["header"], [tuple(bad)])


def test_rgbhjk_reference_session_is_R1_and_valid(rg):
    fr = R.rows_from_table(rg["header"], [tuple(r) for r in rg["rows"]])
    s = R.to_reference_session("01", fr, "raw")
    assert validate(s) == []
    assert s["reference_source"]["evidence_level"] == "R1" and s["reference_source"]["licence"] == "CC BY 4.0"
    for t in s["trials"]:
        for f in t["frames"]:
            assert "joint_angles" not in f                               # observed angles are NOT GOS joint angles
            assert set(f["derived_angles"]) <= set(R.COLUMNS)
    assert s["interpretation"]["I2_block_to_grasp"]["status"] == "UNVERIFIED"
    s["trials"][0]["frames"][0]["derived_angles"]["Index_DIP"] = 1.0  # undefined observable must be rejected
    assert any("derived_angle_definitions" in p for p in validate(s))


def test_interior_angle_observation_model_is_mirror_invariant_and_planar_hinge_exact():
    m = HandModel()
    q = dict(m.preset("pinch"))
    a, b = R.interior_angles(m.forward(q, "right").landmarks), R.interior_angles(m.forward(q, "left").landmarks)
    assert np.allclose(a, b, atol=1e-12)
    for pip in (0.0, 0.4, 1.2):
        L = m.forward(dict(m.preset("neutral"), index_pip_flex=pip), "right").landmarks
        assert R.interior_angles(L)[R.COLUMNS.index("Index_PIP")] == pytest.approx(math.pi - pip, abs=1e-9)


def test_angle_fitter_recovers_identifiable_joints_and_never_invents_dip():
    m = HandModel()
    true = {**m.preset("neutral"), **R.ASSUMPTIONS, "thumb_mcp_flex": 0.5, "thumb_ip_flex": 0.7, "index_pip_flex": 0.9,
            "middle_pip_flex": 1.1, "ring_mcp_flex": 0.8, "index_dip_flex": 0.6}
    obs = dict(zip(R.COLUMNS, R.interior_angles(m.forward(true, "right").landmarks)))
    af = R.AngleFitter(m)
    r = af.fit(obs)
    for j in ("thumb_mcp_flex", "thumb_ip_flex", "index_pip_flex", "middle_pip_flex", "ring_mcp_flex"):
        assert r["q"][j] == pytest.approx(true[j], abs=math.radians(0.5)), j
        assert r["identifiable"][j]
    assert not (r["identifiable"]["thumb_cmc_flex"] and r["identifiable"]["thumb_cmc_abd"])   # 1 scalar, 2 DOF
    assert max(abs(v) for v in r["residual_rad"].values()) < math.radians(0.2)
    assert all(v is None for v in r["unobserved"].values()) and "index_dip_flex" in r["unobserved"]
    pose = af.full_pose(r)
    assert pose["index_dip_flex"] is None
    res = m.forward(pose, "right")
    assert not res.valid[8] and res.valid[7]                           # fingertip invalid, PIP->DIP landmark valid


def test_angle_fitter_on_real_subset_reports_residuals(rg):
    fr = [f for f in R.rows_from_table(rg["header"], [tuple(r) for r in rg["rows"]]) if f["angles_rad"]]
    af = R.AngleFitter(HandModel())
    x0 = None
    for f in fr[::10]:
        r = af.fit(f["angles_rad"], x0)
        x0 = [r["q"][j] for j in R.FIT_JOINTS]
        assert set(r["residual_rad"]) == set(f["angles_rad"])
        assert all(math.isfinite(v) for v in r["residual_rad"].values())


@pytest.fixture(scope="module")
def bh():
    return json.loads((DATA / "bham_subset.json").read_text())


def test_bham_tables_units_minimisation_and_session(bh):
    ik = B.ik_table(np.array(bh["ik"], float), bh["ik_columns"])
    assert set(B.LABEL_COMPARABLE) <= set(ik["coords_rad"])
    assert np.nanmax(np.abs(ik["coords_rad"]["cmc_flexion"])) < math.pi                # deg -> rad
    mk = B.marker_table(np.array([[np.nan if v is None else v for v in r] for r in bh["traj"]], float), bh["traj_columns"], bh["markers"])
    assert len(mk["markers_m"]) == 48 and np.nanmax(np.abs(mk["markers_m"]["2Dist"])) < 5.0          # mm -> m
    attrs = {"Handedness": "Right", "HandLength_cm": 17.6, "HandWidth_cm": 8.3, "Race": "x", "Sex": "y", "Age_yrs": 20, "MRI_Date": "z"}
    kept = B.keep_participant_attrs(attrs)
    assert set(kept) == {"Handedness", "HandLength_cm", "HandWidth_cm"}
    s = B.to_reference_session("B002", bh["task"], ik, attrs)
    assert validate(s) == []
    assert s["trials"][0]["task"] == "thumb_opposition"
    assert all("joint_angles" not in f for f in s["trials"][0]["frames"])
    assert all(v["status"] == "LABEL-COMPARABLE, AXES DIFFER" for v in s["derived_angle_definitions"].values())
    blob = json.dumps(s)
    assert "Race" not in blob and "MRI_Date" not in blob and "Age_yrs" not in blob
    summ = B.summarise_task(ik, mk)
    assert "hand_marker_gap_fraction" in summ and summ["n_frames"] == 60
