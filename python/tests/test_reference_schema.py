import copy, json
from pathlib import Path
import pytest
from gesture_os.reference_schema import validate

EX = json.loads((Path(__file__).resolve().parents[2] / "docs/examples/reference_session_synthetic_R0.json").read_text())


def real(**over):
    d = copy.deepcopy(EX)
    d["reference_source"].update(kind="optical_mocap", evidence_level="R2", calibration={"uncertainty_m": 0.0008})
    d["consent"] = {"status": "granted", "form_version": "1.0", "retention_until": "2028-12-31", "allows_sharing": False}
    for t in d["trials"]:
        for f in t["frames"]:
            f["contact"]["method"] = "observed_video"
    d.update(over)
    return d


def test_example_is_valid():
    assert validate(EX) == []
    assert validate(real()) == []


def test_identifying_fields_rejected():
    d = real(); d["subject"]["date_of_birth"] = "1990-01-01"; d["session"]["name"] = "Jane"
    errs = validate(d)
    assert any("date_of_birth" in e for e in errs) and any("session.name" in e for e in errs)


def test_monocular_markerless_cannot_claim_R2():
    d = real(); d["reference_source"]["kind"] = "monocular_markerless"
    assert any("not permitted" in e for e in validate(d))


def test_consent_gates_trials():
    d = real(); d["consent"]["status"] = "withdrawn"
    assert any("consent.status = granted" in e for e in validate(d))
    s = copy.deepcopy(EX); s["consent"]["status"] = "granted"
    assert any("not_applicable_synthetic" in e for e in validate(s))


def test_validity_mask_and_missing_joints():
    d = real(); f = d["trials"][0]["frames"][0]
    f["landmarks"][4] = None                                   # thumb tip missing but still marked valid
    assert any("null/valid mismatch" in e for e in validate(d))
    f["landmark_valid"][4] = False
    assert validate(d) == []
    f["joint_angles"]["thumb_ip_flex"] = None                  # unobserved joints must be omitted, never null-filled
    assert any("must be a number" in e for e in validate(d))


def test_model_inferred_contact_is_not_R2_evidence():
    d = real(); d["trials"][0]["frames"][1]["contact"]["method"] = "inferred_from_model"
    assert any("cannot be part of R2" in e for e in validate(d))


def test_R2_requires_calibration_uncertainty_and_time_order():
    d = real(); d["reference_source"]["calibration"] = {}
    assert any("uncertainty_m" in e for e in validate(d))
    d = real(); d["trials"][0]["frames"][2]["t_ns"] = 0
    assert any("increasing" in e for e in validate(d))
