"""M10: monopolar electrode layouts + software montages, emg-session@2 raw/sequence recording, body-contact wear gate."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.rt import layout as L  # noqa: E402
from gesture_os.rt.pipeline import Montage  # noqa: E402
from gesture_os.rt.recorder import SessionRecorder, read_session  # noqa: E402
from gesture_os.rt.streams import Block, StreamInfo  # noqa: E402
from gesture_os.sensing.emg_baseline import common_average, longitudinal_bipolar  # noqa: E402
from gesture_os.sensing import safety_gate as SG  # noqa: E402

G12 = L.load_layout("grabmyo-wrist12-v1")
E16 = L.load_layout("two-ring16-exp-v1")
PLACEMENT = {"layout_id": "grabmyo-wrist12-v1", "recorded_as": "monopolar", "arm": "left", "electrode_type": "dry_stainless",
             "skin_prep": "alcohol", "circumference_mm": 158.0, "ring_axial_from_ulnar_styloid_mm": [25.0, 45.0],
             "electrode1_landmark": "volar_midline", "index_direction": "toward_ulnar",
             "reference": {"site": "olecranon", "electrode_type": "gel_AgAgCl"}, "bias": {"site": "lateral_epicondyle", "electrode_type": "gel_AgAgCl"},
             "donning_index": 2}


def test_layouts_match_grabmyo_and_extension():
    assert L.electrodes(G12) == [f"W{i}" for i in range(1, 13)] and G12["ring_spacing_mm"] == 20.0
    assert "PRIMARY" in G12["status"] and "EXPERIMENTAL" in E16["status"] and len(L.electrodes(E16)) == 16
    g = L.geometry(G12, 160.0)
    assert abs(g["arc_spacing_mm"] - 160 / 6) < 1e-12 and g["chord_spacing_mm"] < g["arc_spacing_mm"]
    bad = copy.deepcopy(G12); bad["recorded_as"] = "bipolar"
    with pytest.raises(ValueError):
        L.validate_layout(bad)


def test_derivations_equal_reference_implementations():
    x = np.random.default_rng(0).normal(size=(500, 12))
    M, lab = L.derivation(G12, "bipolar_longitudinal")
    assert lab[0] == "W1-W7" and lab[5] == "W6-W12"                                  # GRABMyo pairs
    assert np.allclose(L.LayoutMontage(G12, "bipolar_longitudinal").apply(x), longitudinal_bipolar(x[:, :6], x[:, 6:]))
    assert np.allclose(L.LayoutMontage(G12, "car_ring").apply(x), Montage("car", [list(range(6)), list(range(6, 12))]).apply(x))
    assert np.allclose(L.LayoutMontage(G12, "car_all").apply(x), common_average(x))
    assert np.allclose(L.LayoutMontage(G12, "monopolar").apply(x), x)
    T, tl = L.derivation(E16, "bipolar_transverse")
    assert T.shape == (16, 16) and tl[7] == "E8-E1" and np.allclose(T.sum(1), 0)       # circular neighbours, zero DC gain
    for kind in ("car_ring", "car_all", "bipolar_longitudinal", "bipolar_transverse"):
        assert np.allclose(L.derivation(G12, kind)[0] @ np.ones(12), 0)                # common-mode rejected


def test_placement_validation():
    assert L.validate_placement(PLACEMENT) == []
    for k, v in (("recorded_as", "bipolar"), ("electrode_type", "foam"), ("ring_axial_from_ulnar_styloid_mm", [25.0, 60.0]),
                 ("bias", {"site": "olecranon", "electrode_type": "gel"})):
        p = dict(PLACEMENT, **{k: v})
        assert L.validate_placement(p), k
    p = dict(PLACEMENT); p.pop("reference")
    assert any("reference" in e for e in L.validate_placement(p))


def meta(**kw):
    m = {"session_id": "E1a-bench-001", "participant_code": "PHANTOM-01", "consent_form_version": "n/a-phantom", "data_environment": "product",
         "contact": "phantom", "device": {"class": "PiEEG-16", "config_id": "B1-r0"}, "montage": PLACEMENT, "protocol": "E1a-bench"}
    m.update(kw)
    return m


def test_recorder_raw_counts_and_sample_sequence(tmp_path):
    info = [StreamInfo("emg", "emg", 12, 2000.0, "uV", tuple(L.electrodes(G12)), dtype="int32", scale_to_units=0.02235)]
    rec = SessionRecorder(tmp_path / "s", meta(), info)
    rng = np.random.default_rng(1)
    raw = rng.integers(-2**23, 2**23, size=(400, 12))
    seq = np.r_[np.arange(0, 200), np.arange(203, 403)]                                  # 3 samples lost upstream
    rec.write(Block("emg", raw[:200], 0, 2000.0, 10, seq=0, sample_seq=seq[:200]))
    rec.write(Block("emg", raw[200:], 100_000_000, 2000.0, 20, seq=1, sample_seq=seq[200:]))
    with pytest.raises(TypeError):
        rec.write(Block("emg", raw[:10].astype(float), 0, 2000.0, 30, seq=2, sample_seq=np.arange(10)))
    with pytest.raises(ValueError):
        rec.write(Block("emg", raw[:10], 0, 2000.0, 30, seq=2))                       # sequence numbers dropped mid-stream
    rec.close()
    s = read_session(tmp_path / "s")
    e = s["streams"]["emg"]
    assert np.array_equal(e["x"], raw) and e["x"].dtype == np.int32                     # exact raw counts
    assert np.allclose(e["x_units"], raw * 0.02235) and int(np.diff(e["sample_seq"]).max()) == 4
    assert e["rx"].shape == (2, 3) and s["meta"]["montage"]["reference"]["site"] == "olecranon"


def test_recorder_rejects_wrong_channels_and_bad_placement(tmp_path):
    with pytest.raises(ValueError):
        SessionRecorder(tmp_path / "a", meta(), [StreamInfo("emg", "emg", 16, 2000.0, "uV")])
    with pytest.raises(ValueError):
        SessionRecorder(tmp_path / "b", meta(montage=dict(PLACEMENT, recorded_as="bipolar")), [StreamInfo("emg", "emg", 12, 2000.0, "uV")])
    with pytest.raises(ValueError):
        SessionRecorder(tmp_path / "c", meta(contact="skin"), [StreamInfo("emg", "emg", 12, 2000.0, "uV")])


def full_signoff(config="B1-r0"):
    ck = SG.load_checklist()
    return {"reviewer": {"name": "<reviewer>", "organisation": "<org>", "qualification": "<q>", "independence_statement": "<s>"},
            "signed_by_human": True, "report_ref": {"file": "report.pdf", "sha256": "0" * 64}, "date": "2027-01-10", "valid_until": "2027-06-30",
            "scope": {"device_config_id": config}, "conditions": [], "items": {i["id"]: {"status": "pass"} for i in ck["items"]},
            "body_contact_authorization": {"by": "<owner>", "date": "2027-01-11", "ref": "<ref>"}}


def test_wear_gate_blocks_body_contact_without_complete_human_signoff(tmp_path):
    ck = SG.load_checklist()
    assert "not a certification" in ck["status"].lower() or "nothing here is a certification" in ck["status"].lower()
    assert set(ck["areas"]) == {f"S{i}" for i in range(1, 13)} and all(i["area"] in ck["areas"] for i in ck["items"])   # S12: M12 addendum
    assert ck["signoff_template"]["signed_by_human"] is False                         # template never pre-signed
    assert SG.wear_permitted(None, "B1-r0")[0] is False
    assert SG.wear_permitted(ck["signoff_template"], "B1-r0")[0] is False
    so = full_signoff()
    assert SG.wear_permitted(so, "B1-r0", today="2027-02-01") == (True, [])
    assert not SG.wear_permitted(so, "B1-r1", today="2027-02-01")[0]                    # config changed -> void
    assert not SG.wear_permitted(so, "B1-r0", today="2027-07-01")[0]                    # expired
    s2 = copy.deepcopy(so); s2["signed_by_human"] = False
    assert not SG.wear_permitted(s2, "B1-r0", today="2027-02-01")[0]
    s3 = copy.deepcopy(so); s3["items"]["S3.1"] = {"status": "not_applicable"}
    assert any("S3.1" in r for r in SG.wear_permitted(s3, "B1-r0", today="2027-02-01")[1])
    s4 = copy.deepcopy(so); s4["body_contact_authorization"]["ref"] = None
    assert not SG.wear_permitted(s4, "B1-r0", today="2027-02-01")[0]
    info = [StreamInfo("emg", "emg", 12, 2000.0, "uV")]
    with pytest.raises(PermissionError):
        SessionRecorder(tmp_path / "body", meta(contact="body", participant_code="DEV-01"), info)
    with pytest.raises(PermissionError):                                                 # expired in real time is also refused
        SessionRecorder(tmp_path / "body2", meta(contact="body", participant_code="DEV-01", safety_signoff=dict(so, valid_until="2000-01-01")), info)
