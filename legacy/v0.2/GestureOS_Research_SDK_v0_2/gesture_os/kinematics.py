"""Simplified 20 hand + 2 wrist DOF analytical forward kinematics.

Research reference geometry only; not a validated anatomical model. 21 landmark
ordering matches MediaPipe indexing. All lengths in meters, angles in radians.

Canonical geometry is right-hand-like. Left-hand coordinates reflect the lateral
x-axis before the wrist rotation. Reflection is an anatomical parity operation,
not a proper SE(3) frame transform. Wrist frame +y is distal and +z dorsal here.
"""
from dataclasses import dataclass, field
import numpy as np
from .schema import FINGER_NAMES
from .frames import Transform

def rx(angle):
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[1,0,0],[0,c,-s],[0,s,c]])

def rz(angle):
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])

@dataclass
class Geometry:
    """Illustrative dimensions. Replace with per-person calibrated geometry."""
    palm_offset_m: float = 0.060
    mcp_positions_m: dict = field(default_factory=lambda: {
        'index':  (0.026, 0.028, 0.0),
        'middle': (0.008, 0.037, 0.0),
        'ring':   (-0.011,0.032, 0.0),
        'little': (-0.029,0.021, 0.0),
    })
    segment_lengths_m: dict = field(default_factory=lambda: {
        'thumb':  (0.036, 0.027, 0.026),
        'index':  (0.047, 0.027, 0.020),
        'middle': (0.052, 0.030, 0.021),
        'ring':   (0.048, 0.028, 0.020),
        'little': (0.038, 0.021, 0.018),
    })
    thumb_cmc_m: tuple = (0.033, -0.025, -0.003)
    thumb_base_direction_m: tuple = (0.030, 0.021, 0.0)
    natural_splay_rad: dict = field(default_factory=lambda: {
        'index': -0.10, 'middle': -0.025, 'ring': 0.04, 'little': 0.12,
    })

    def __post_init__(self):
        if self.palm_offset_m <= 0 or any(len(v) != 3 for v in self.segment_lengths_m.values()):
            raise ValueError('invalid geometry')
        if any(x <= 0 for v in self.segment_lengths_m.values() for x in v):
            raise ValueError('segment lengths must be positive')
        if set(self.segment_lengths_m) != set(FINGER_NAMES):
            raise ValueError('segment lengths must describe all five fingers')

def palm_in_wrist(wrist_angles_rad=None, geometry=None):
    """Proper wrist-from-palm SE(3), with palm origin 60mm distal from wrist.

    wrist_angles_rad = [flexion, radial/ulnar deviation]. This reference model
    defines palm rotation as Rz(deviation) @ Rx(-flexion); anatomy should later
    calibrate individual joint axes and limits.
    """
    geometry = geometry or Geometry()
    angles = np.zeros(2) if wrist_angles_rad is None else np.asarray(wrist_angles_rad, dtype=float)
    if angles.shape != (2,) or not np.isfinite(angles).all():
        raise ValueError('wrist_angles_rad must contain two finite values')
    R = rz(angles[1]) @ rx(-angles[0])
    M = np.eye(4)
    M[:3,:3] = R
    M[:3,3] = R @ np.array([0.,geometry.palm_offset_m,0.])
    return Transform('palm', 'wrist', M)

def forward_kinematics(q_rad, wrist_angles_rad=None, geometry=None, handedness='right'):
    """Return 21x3 wrist-relative landmarks. A simulated FK output, not sensor data.

    q layout for each finger (4 values):
      thumb: CMC abduction, CMC flexion, MCP flexion, IP flexion
      digits: MCP flexion, MCP abduction, PIP flexion, DIP flexion
    Positive flexion moves toward palmar (-z). +abduction rotates about +z.
    """
    geometry = geometry or Geometry()
    q = np.asarray(q_rad, dtype=float)
    if q.shape != (20,) or not np.isfinite(q).all():
        raise ValueError('q_rad must contain 20 finite angles')
    if handedness not in ('left', 'right'):
        raise ValueError('handedness must be left or right')
    p = np.zeros((21,3), dtype=float)
    p[0] = [0, -geometry.palm_offset_m, 0]  # anatomical wrist in palm frame
    # Thumb landmarks 1..4. The CMC landmark is the anchor.
    p[1] = np.asarray(geometry.thumb_cmc_m, dtype=float)
    direction = np.asarray(geometry.thumb_base_direction_m, dtype=float)
    base_angle = np.arctan2(-direction[0], direction[1])
    Rt = rz(base_angle + q[0]) @ rx(-q[1])
    first, second, third = geometry.segment_lengths_m['thumb']
    p[2] = p[1] + Rt @ [0,first,0]
    Rt = Rt @ rx(-q[2]); p[3] = p[2] + Rt @ [0,second,0]
    Rt = Rt @ rx(-q[3]); p[4] = p[3] + Rt @ [0,third,0]
    for k, finger in enumerate(('index', 'middle', 'ring', 'little')):
        j = 4 + k*4
        i = 5 + 4*k
        p[i] = np.asarray(geometry.mcp_positions_m[finger], dtype=float)
        s1, s2, s3 = geometry.segment_lengths_m[finger]
        R = rz(geometry.natural_splay_rad[finger] + q[j+1]) @ rx(-q[j])
        p[i+1] = p[i] + R @ [0,s1,0]
        R = R @ rx(-q[j+2]); p[i+2] = p[i+1] + R @ [0,s2,0]
        R = R @ rx(-q[j+3]); p[i+3] = p[i+2] + R @ [0,s3,0]
    # Mirror canonical geometry before applying proper wrist-from-palm transform.
    if handedness == 'left':
        p[:,0] *= -1
    T = palm_in_wrist(wrist_angles_rad, geometry)
    return T.apply(p)
