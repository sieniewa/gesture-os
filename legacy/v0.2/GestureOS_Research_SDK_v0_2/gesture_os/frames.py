"""Named rigid transforms. Reflections (hand parity) are not SE(3) transforms."""
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Transform:
    """T_target_from_source, meters, right-handed axes, rigid rotation."""
    source: str
    target: str
    matrix: np.ndarray

    def __post_init__(self):
        M = np.asarray(self.matrix, dtype=float)
        if M.shape != (4,4) or not np.isfinite(M).all():
            raise ValueError('transform must be a finite 4x4 matrix')
        if not np.allclose(M[3], [0,0,0,1], atol=1e-10):
            raise ValueError('invalid homogeneous bottom row')
        R = M[:3,:3]
        if not np.allclose(R.T@R, np.eye(3), atol=1e-6) or not np.isclose(np.linalg.det(R), 1, atol=1e-6):
            raise ValueError('rotation must be proper (no reflections, scaling, or skew)')
        object.__setattr__(self, 'matrix', M)

    def apply(self, xyz: np.ndarray):
        pts = np.asarray(xyz, dtype=float)
        if pts.shape[-1] != 3:
            raise ValueError('points must have a final dimension of 3')
        return pts @ self.matrix[:3,:3].T + self.matrix[:3,3]

    def inverse(self):
        return Transform(self.target, self.source, np.linalg.inv(self.matrix))

    def then(self, next_transform):
        if self.target != next_transform.source:
            raise ValueError(f'frame mismatch: {self.target} != {next_transform.source}')
        return Transform(self.source, next_transform.target,
                         next_transform.matrix @ self.matrix)
