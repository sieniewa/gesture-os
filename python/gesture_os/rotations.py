"""Elementary rotations. Convention: right-handed, active rotations, radians."""
from __future__ import annotations
import math
import numpy as np


def rot(axis: str, a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=float)
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=float)
    if axis == "z":
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=float)
    raise ValueError(axis)


def basis_from(rest_y, z_hint) -> np.ndarray:
    """Orthonormal basis with columns (x, y, z): y = rest_y, z = Gram-Schmidt(z_hint), x = y × z."""
    y = np.asarray(rest_y, dtype=float)
    y = y / np.linalg.norm(y)
    zh = np.asarray(z_hint, dtype=float)
    z = zh - np.dot(zh, y) * y
    z = z / np.linalg.norm(z)
    x = np.cross(y, z)
    return np.column_stack([x, y, z])


def quat_to_matrix(q) -> np.ndarray:
    """Quaternion [w, x, y, z] (normalized internally) to rotation matrix."""
    w, x, y, z = (float(v) for v in q)
    n = math.sqrt(w * w + x * x + y * y + z * z)
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


MIRROR_X = np.diag([1.0, 1.0, 1.0])
MIRROR_X[0, 0] = -1.0
