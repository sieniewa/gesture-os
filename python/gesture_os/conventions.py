"""Joint-angle conventions and EXPLICIT conversions (never applied silently).

Canonical since model 0.5.0: MCP abduction is the legacy v0.2 signed lateral rotation
("signed_ulnar_positive": positive -> toward the little finger, every long finger).
Model <= 0.4.x stored "spread_away_from_middle" (index and middle radial-positive).
finger_spread is the derived anatomical view: spread_f = SPREAD_SIGN[f] * q_mcp_abd_f.
"""
from __future__ import annotations
import copy

SIGNED = "signed_ulnar_positive"
LEGACY_SPREAD = "spread_away_from_middle"     # semantics written by model 0.3.0 - 0.4.x
SPREAD_SIGN = {"index": -1, "middle": -1, "ring": 1, "pinky": 1}
FINGERS = list(SPREAD_SIGN)


def finger_spread(q: dict, handedness: str = "right") -> dict[str, float | None]:
    """Anatomical outward spread per finger (rad) from canonical signed MCP abduction.
    Explicit left/right mapping: stored joint angles are handedness-independent (the left hand is a reflection of the
    canonical right hand), so the SAME sign table applies to both hands; `handedness` is validated, not used to flip signs.
    In world coordinates: right hand +X = radial, left hand -X = radial. Middle finger: + = radial, - = ulnar."""
    if handedness not in ("right", "left"):
        raise ValueError("handedness must be right or left")
    out = {}
    for f, s in SPREAD_SIGN.items():
        v = q.get(f"{f}_mcp_abd")
        out[f] = None if v is None else s * float(v)
    return out


def signed_from_spread(spread: dict, handedness: str = "right") -> dict[str, float | None]:
    """Canonical signed MCP abduction from per-finger spread values (keys: finger names). Same table for both hands."""
    if handedness not in ("right", "left"):
        raise ValueError("handedness must be right or left")
    return {f"{f}_mcp_abd": (None if spread.get(f) is None else SPREAD_SIGN[f] * float(spread[f])) for f in FINGERS}


def sequence_convention(seq_json: dict) -> str:
    """Convention of a pose-sequence JSON: explicit field, else inferred from model version (<0.5 -> legacy spread)."""
    jc = (seq_json.get("joint_conventions") or {}).get("mcp_abd")
    if jc:
        return jc
    ver = str((seq_json.get("model") or {}).get("version", "0.5.0"))
    major_minor = tuple(int(x) for x in ver.split(".")[:2])
    return LEGACY_SPREAD if major_minor < (0, 5) else SIGNED


def convert_sequence(seq_json: dict, to: str = SIGNED) -> dict:
    """Return a COPY of a pose-sequence JSON converted to `to`. Index and middle MCP abduction change sign between the
    two conventions; ring and little are identical. Records the conversion in provenance.notes."""
    src = sequence_convention(seq_json)
    out = copy.deepcopy(seq_json)
    out.setdefault("joint_conventions", {})["mcp_abd"] = to
    if src == to:
        return out
    if {src, to} != {SIGNED, LEGACY_SPREAD}:
        raise ValueError(f"unknown conversion {src} -> {to}")
    for fr in out["frames"]:
        for f in ("index", "middle"):
            k = f"{f}_mcp_abd"
            if fr["joints"].get(k) is not None:
                fr["joints"][k] = -fr["joints"][k]
    prov = out.setdefault("provenance", {})
    prov["notes"] = (prov.get("notes", "") + f" [converted mcp_abd {src} -> {to} by gesture_os.conventions]").strip()
    return out
