"""Gesture OS research-only, hardware-agnostic hand model and benchmark scaffold."""
from .kinematics import Geometry, forward_kinematics, palm_in_wrist
from .schema import HandPose, JOINT_NAMES, LANDMARK_NAMES, FINGERTIPS
from .metrics import evaluate_poses
__version__ = '0.2.0'
__all__ = ['Geometry', 'forward_kinematics', 'palm_in_wrist', 'HandPose', 'JOINT_NAMES', 'LANDMARK_NAMES', 'FINGERTIPS', 'evaluate_poses']
