"""Tolerance-aware comparison of generated JSON fixtures (used by the --check modes).

Exact text comparison is brittle: finite differences (h = 1e-6) amplify last-bit floating-point differences between CPU
types (different BLAS/SIMD code paths on CI runners) about a million-fold, which can change the 12th printed decimal.
Structure, keys, strings, booleans and integers must match exactly; floats must agree within ABS_TOL (the parity tolerance).
"""
from __future__ import annotations
import json
import math

ABS_TOL = 1e-9
# acos-derived angles near 0 (normal-opposition error): d(acos)/dx is unbounded at x -> 1, so a last-bit difference of the dot
# product (1e-16) becomes ~1.5e-8 rad between CPU types. Same tolerance as the browser parity test for this field
# (web/tests/oppositionContact.test.ts). Values in the fixtures are unchanged; only the freshness comparison is tolerant.
ACOS_ANGLE_TOL = 1e-7
ACOS_ANGLE_KEYS = ("normal_opposition_error_rad", "normal_compatibility.error_rad")


def diff(a, b, path="$", tol=ABS_TOL, out=None, limit=5):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        if a != b:
            out.append(f"{path}: {a!r} != {b!r}")
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            if a != b:
                out.append(f"{path}: {a} != {b}")
            return out
        t = max(tol, ACOS_ANGLE_TOL) if path.endswith(ACOS_ANGLE_KEYS) else tol
        if not (math.isclose(a, b, rel_tol=0.0, abs_tol=t) or (math.isnan(a) and math.isnan(b))):
            out.append(f"{path}: {a!r} != {b!r} (|d| = {abs(a - b):.3g})")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} != {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diff(x, y, f"{path}[{i}]", tol, out, limit)
    elif isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            out.append(f"{path}: keys differ {sorted(set(a) ^ set(b))[:5]}")
        else:
            for k in a:
                diff(a[k], b[k], f"{path}.{k}", tol, out, limit)
    else:
        out.append(f"{path}: type {type(a).__name__} != {type(b).__name__}")
    return out


def same_json_text(committed: str, generated: str) -> list[str]:
    return diff(json.loads(committed), json.loads(generated))
