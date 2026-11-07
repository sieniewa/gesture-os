import numpy as np
import pytest
from gesture_os.schema import HandPose
from gesture_os.kinematics import forward_kinematics
from gesture_os.metrics import evaluate_poses
from gesture_os.demo import generate

def test_perfect_metric():
    a,b=generate(n=3)
    result=evaluate_poses(a,a)
    assert result['mpjpe_mm']['mean'] == 0
    assert result['joint_angle_mae_deg']['mean'] == 0
    assert result['coverage']['joints_fraction'] == 1

def test_no_cross_frame_comparison():
    a,b=generate(n=2)
    b[0].frame='unregistered_optical_world'
    with pytest.raises(ValueError,match='frame mismatch'): evaluate_poses(a,b)

def test_missing_values_are_masked():
    a,b=generate(n=2)
    b[0].landmark_valid[8]=False
    b[0].landmarks_m[8]=np.nan
    out=evaluate_poses(a,b)
    assert out['mpjpe_mm']['n']==41
    assert out['coverage']['landmarks_fraction']==41/42

def test_invalid_zero_is_rejected():
    p=np.zeros((21,3))
    valid=np.zeros(21,dtype=bool)
    with pytest.raises(ValueError,match='invalid landmarks'): HandPose(1,'right','wrist',p,valid)

def test_empty_results_not_falsely_passed():
    assert evaluate_poses([],[])['status']=='no_valid_comparisons'
