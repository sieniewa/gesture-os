"""Regression against the ARCHIVED v0.2 code (outputs captured by tools/gen_legacy_fixtures.py in an isolated process)."""
import hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
import pytest
from gesture_os import HandModel
from gesture_os.spec import load_spec
from gesture_os.legacy_v02 import (forward_current_frame, legacy_to_current_points, legacy_q_to_current, NON_EQUIVALENT, S)

ROOT = Path(__file__).resolve().parents[2]
FX = json.loads((ROOT / "spec/fixtures/legacy_v02_cases.json").read_text())
CASES = FX["cases"]


def test_archive_untouched_and_fixtures_fresh():
    sums = (ROOT / "legacy/v0.2/SHA256SUMS").read_text().splitlines()
    for line in sums:
        digest, rel = line.split(maxsplit=1)
        f = ROOT / "legacy/v0.2" / rel
        assert f.exists(), (f"archive file missing from checkout: {rel} (the archived SDK has its own .gitignore; "
                            "archive files must be committed with `git add -f`)")
        assert hashlib.sha256(f.read_bytes()).hexdigest() == digest, rel
    r = subprocess.run([sys.executable, str(ROOT / "python/tools/gen_legacy_fixtures.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_conversion_is_an_explicit_reflection():
    assert np.linalg.det(S) == -1


@pytest.mark.parametrize("c", CASES, ids=[c["id"] for c in CASES])
def test_reimplementation_matches_archived_code(c):
    want = legacy_to_current_points(c["landmarks_legacy_frame"])
    got = forward_current_frame(c["q"], c["wrist"], c["handedness"])
    assert np.abs(got - want).max() < 1e-12


@pytest.mark.parametrize("c", CASES, ids=[c["id"] for c in CASES])
def test_current_canonical_model_vs_legacy(model, c):
    want = legacy_to_current_points(c["landmarks_legacy_frame"])
    q = {**model.preset("neutral"), **legacy_q_to_current(c["q"], c["wrist"], c["handedness"])}
    wrist_on = any(abs(v) > 0 for v in c["wrist"])
    got = model.forward(q, c["handedness"], wrist_enabled=wrist_on).landmarks
    same = [0, 1, 2] + list(range(5, 21))                     # wrist, thumb CMC/MCP, all long fingers
    assert np.abs(got[same] - want[same]).max() < 1e-12
    thumb_distal_moved = abs(c["q"][2]) > 0 or abs(c["q"][3]) > 0
    d = np.abs(got[[3, 4]] - want[[3, 4]]).max()
    if thumb_distal_moved:
        assert d > 1e-4                                      # documented non-equivalence: different MCP/IP hinge axes
    else:
        assert d < 1e-12


@pytest.mark.parametrize("c", CASES, ids=[c["id"] for c in CASES])
def test_L02_overlay_reproduces_legacy_in_current_interpreter(c):
    m = HandModel(load_spec(variant="L02"))
    want = legacy_to_current_points(c["landmarks_legacy_frame"])
    q = {**m.preset("neutral"), **legacy_q_to_current(c["q"], c["wrist"], c["handedness"])}
    got = m.forward(q, c["handedness"], wrist_enabled=any(abs(v) > 0 for v in c["wrist"])).landmarks
    assert np.abs(got - want).max() < 1e-12


def test_semantic_differences_are_explicit(model):
    """Legacy q00 ('CMC abduction') moves the thumb in the palm plane = current CMC flexion; wrist deviation flips sign."""
    assert NON_EQUIVALENT == ["thumb_mcp_flex", "thumb_ip_flex"]
    m = legacy_q_to_current([0.3] + [0.0] * 19, [0.0, 0.2])
    assert m["thumb_cmc_flex"] == 0.3 and m["thumb_cmc_abd"] == 0.0 and m["wrist_dev"] == -0.2
    assert legacy_q_to_current([0.0] * 20, [0.0, 0.2], "left")["wrist_dev"] == 0.2   # legacy left: +dev is radial
    c = next(c for c in CASES if c["id"] == "single:q00")
    p = legacy_to_current_points(c["landmarks_legacy_frame"])
    z = next(c for c in CASES if c["id"] == "zero:right")
    p0 = legacy_to_current_points(z["landmarks_legacy_frame"])
    assert abs(p[4][2] - p0[4][2]) < 1e-12                    # legacy q00 keeps the thumb in its plane (no Z motion)
    d = next(c for c in CASES if c["id"] == "single:wrist_dev")
    assert legacy_to_current_points(d["landmarks_legacy_frame"])[9][0] < p0[9][0]   # legacy +dev = ulnar (-X)
