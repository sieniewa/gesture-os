"""Phase-A workflow (tools/phase_a.py) on synthetic detections: no MediaPipe, no recording. Checks storage outside the
repository, note parsing, quality/occlusion reporting, fit/observability, Hand Lab export and the A/B comparison."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as Rot

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
import phase_a as PA  # noqa: E402
from gesture_os import HandModel  # noqa: E402
from gesture_os.schema import PoseSequence  # noqa: E402


def fake_detections(seed=0, n=90, drop=(30, 40), offset=0.0):
    m = HandModel(); rng = np.random.default_rng(seed)
    Rc = Rot.random(random_state=seed).as_matrix()
    out = []
    for i in range(n):
        name = ("open", "pinch", "fist")[i // 30]
        q = m.preset(name)
        q = {k: (v + offset if (v is not None and k.endswith("pip_flex")) else v) for k, v in q.items()}
        L = np.array(m.forward(q, "right").landmarks, float)
        W = (L - L.mean(0)) @ Rc.T + rng.normal(0, 0.002, L.shape)
        d = {"t_s": i / 30.0, "image_landmarks": None, "world_landmarks": None, "handedness": None, "score": None}
        if not (drop[0] <= i < drop[1]):
            d.update(world_landmarks=W.tolist(), image_landmarks=[[*p, 0.0] for p in (W[:, :2] + 0.5).tolist()], handedness="right", score=0.95)
        out.append(d)
    return out


NOTES = "open 1 0 0:00.9   # first\npulp_pinch_index 1 1.0 1.9\nfinger_flexion 1 2.0 2.95\n"


def test_parse_notes_and_validation():
    ann = PA.parse_notes(NOTES)
    assert [a["task"] for a in ann] == ["open", "pulp_pinch_index", "finger_flexion"] and ann[0]["end_s"] == pytest.approx(0.9)
    with pytest.raises(ValueError):
        PA.parse_notes("unknown_task 1 0 1")
    with pytest.raises(ValueError):
        PA.parse_notes("open 1 0 2\nrelaxed 1 1 3")          # overlap


def test_refuses_storage_inside_repository():
    with pytest.raises(SystemExit):
        PA.sdir(ROOT / "tmp_private", "A")


def test_status_pending(tmp_path, capsys):
    PA.main(["--private-root", str(tmp_path), "status"])
    assert "PHASE-A PENDING" in capsys.readouterr().out


def run_session(root, s, seed, offset=0.0):
    vid = root / f"{s}.mp4"; vid.write_bytes(b"not a real video")
    PA.main(["--private-root", str(root), "init", "--session", s, "--video", str(vid), "--hand", "right", "--scale-mm", "100", "--locked"])
    notes = root / f"{s}.txt"; notes.write_text(NOTES)
    PA.main(["--private-root", str(root), "annotate", "--session", s, "--notes", str(notes)])
    (root / s / "detections.json").write_text(json.dumps(fake_detections(seed, offset=offset)))
    PA.main(["--private-root", str(root), "process", "--session", s, "--fit-every", "6"])
    return root / s


def test_process_and_compare(tmp_path):
    da = run_session(tmp_path, "A", 0)
    db = run_session(tmp_path, "B", 1, offset=math.radians(10))
    q = json.loads((da / "quality.json").read_text())
    assert q["frames_with_hand"] == 80 and q["per_task"]["pulp_pinch_index"]["valid_fraction"] < 0.8
    assert any("low detection" in f for f in q["per_task"]["pulp_pinch_index"]["flags"])          # the dropout lands in this window
    ft = json.loads((da / "fit.json").read_text())
    assert ft["landmark_rmse_mm"] < 10 and "unobservable_joints" in ft
    seq = PoseSequence.from_json(json.loads((da / "handlab_sequence.json").read_text()))
    assert seq.provenance.kind == "real" and len(seq.frames) == ft["frames"]
    for j in ft["unobservable_joints"]:
        assert all(f.joints[j] is None for f in seq.frames)
    PA.main(["--private-root", str(tmp_path), "compare", "--a", "A", "--b", "B"])
    c = json.loads((tmp_path / "compare_A_B.json").read_text())
    assert c["evidence_level"] == "R1" and "finger_flexion" in c["per_task"]
    assert "report.md" in [p.name for p in da.iterdir()]
