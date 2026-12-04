"""M11 calibration timing/labelling and the truncated-hold window arithmetic."""
import sys
from pathlib import Path

import pytest

from gesture_os.sensing.calibration import calibration_time_s, label_calibration, QUICK_TARGET_S

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))


def test_calibration_time_counts_every_prompt_and_processing():
    # 8 classes x k=1 x (1.0 lead + 3 s hold + 1.5 rest) + 5 s instruction + 0.5 s processing
    assert calibration_time_s(8, 1, 3.0, 1.0, 1.5, 5.0, 0.5) == pytest.approx(49.5)
    assert calibration_time_s(8, 2, 3.0, 1.0, 1.5, 5.0, 0.5) == pytest.approx(93.5)


def test_label_quick_vs_extended():
    assert QUICK_TARGET_S == 60.0
    assert label_calibration(60.0) == "quick"
    assert label_calibration(60.01) == "extended"


def test_truncated_hold_windows():
    import m11_calibration_feasibility as M
    # 200 ms windows, 100 ms step, starting at 0.5 s: windows ending <= H
    assert [M.n_windows(h) for h in (2.0, 3.0, 5.0)] == [14, 24, 44]
