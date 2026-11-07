"""Canonical GOS-Hand-1 data structures. Units: m, rad, ns; no fabricated measurements."""
from dataclasses import dataclass, field
from typing import Literal
import numpy as np

FINGER_NAMES = ('thumb', 'index', 'middle', 'ring', 'little')
JOINT_NAMES = tuple(f'{f}_{j}' for f in FINGER_NAMES for j in (
    ('cmc_abduction', 'cmc_flexion', 'mcp_flexion', 'ip_flexion') if f == 'thumb' else
    ('mcp_flexion', 'mcp_abduction', 'pip_flexion', 'dip_flexion')))
LANDMARK_NAMES = (
    'wrist', 'thumb_cmc', 'thumb_mcp', 'thumb_ip', 'thumb_tip',
    'index_mcp', 'index_pip', 'index_dip', 'index_tip',
    'middle_mcp', 'middle_pip', 'middle_dip', 'middle_tip',
    'ring_mcp', 'ring_pip', 'ring_dip', 'ring_tip',
    'little_mcp', 'little_pip', 'little_dip', 'little_tip',
)
FINGERTIPS = (4, 8, 12, 16, 20)
Provenance = Literal['measured', 'derived', 'inferred', 'ambiguous', 'unavailable']

@dataclass
class HandPose:
    """One canonical pose sample.

    `frame` names the actual coordinate frame of the landmarks; it is never
    inferred from dataset origin. Unknown positions must be NaN and marked invalid.
    Confidence is NOT calibrated by default and is not interpreted as probability.
    """
    timestamp_ns: int
    handedness: Literal['left', 'right']
    frame: str
    landmarks_m: np.ndarray
    landmark_valid: np.ndarray
    joint_angles_rad: np.ndarray = field(default_factory=lambda: np.full(20, np.nan))
    joint_valid: np.ndarray = field(default_factory=lambda: np.zeros(20, dtype=bool))
    source: str = 'unspecified'
    provenance: Provenance = 'inferred'
    calibration_id: str | None = None
    joint_uncertainty_rad: np.ndarray | None = None
    landmark_uncertainty_m: np.ndarray | None = None

    def __post_init__(self):
        self.landmarks_m = np.asarray(self.landmarks_m, dtype=float)
        self.landmark_valid = np.asarray(self.landmark_valid, dtype=bool)
        self.joint_angles_rad = np.asarray(self.joint_angles_rad, dtype=float)
        self.joint_valid = np.asarray(self.joint_valid, dtype=bool)
        if self.landmarks_m.shape != (21, 3):
            raise ValueError('landmarks_m must be shape (21, 3)')
        if self.landmark_valid.shape != (21,) or self.joint_valid.shape != (20,):
            raise ValueError('validity arrays must have shape (21,) and (20,)')
        if self.joint_angles_rad.shape != (20,):
            raise ValueError('joint_angles_rad must be shape (20,)')
        if not isinstance(self.timestamp_ns, (int, np.integer)) or self.timestamp_ns < 0:
            raise ValueError('timestamp_ns must be a nonnegative integer')
        if self.handedness not in ('left', 'right') or not self.frame:
            raise ValueError('valid handedness and explicit frame are required')
        if self.provenance not in ('measured', 'derived', 'inferred', 'ambiguous', 'unavailable'):
            raise ValueError('unsupported provenance')
        if np.any(~np.isfinite(self.landmarks_m[self.landmark_valid])):
            raise ValueError('valid landmarks must be finite')
        if np.any(~np.isfinite(self.joint_angles_rad[self.joint_valid])):
            raise ValueError('valid angles must be finite')
        if np.any(np.isfinite(self.landmarks_m[~self.landmark_valid])):
            raise ValueError('invalid landmarks must be NaN (not fabricated zeros)')
        if np.any(np.isfinite(self.joint_angles_rad[~self.joint_valid])):
            raise ValueError('invalid joint angles must be NaN')
        if self.joint_uncertainty_rad is not None:
            self.joint_uncertainty_rad = np.asarray(self.joint_uncertainty_rad, dtype=float)
            if self.joint_uncertainty_rad.shape != (20,):
                raise ValueError('joint uncertainty shape must be (20,)')
        if self.landmark_uncertainty_m is not None:
            self.landmark_uncertainty_m = np.asarray(self.landmark_uncertainty_m, dtype=float)
            if self.landmark_uncertainty_m.shape != (21,):
                raise ValueError('landmark uncertainty shape must be (21,)')

    @classmethod
    def all_valid(cls, timestamp_ns: int, handedness: str, frame: str,
                  landmarks_m: np.ndarray, joint_angles_rad: np.ndarray,
                  source: str = 'synthetic', provenance: Provenance = 'derived'):
        return cls(timestamp_ns=timestamp_ns, handedness=handedness,
                   frame=frame, landmarks_m=landmarks_m,
                   landmark_valid=np.ones(21, dtype=bool),
                   joint_angles_rad=joint_angles_rad,
                   joint_valid=np.ones(20, dtype=bool), source=source,
                   provenance=provenance)
