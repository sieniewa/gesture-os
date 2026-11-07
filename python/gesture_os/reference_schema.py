"""Versioned reference-data schema `gesture-os/reference-session@1` (M3b) and validator.

Purpose: hold EXTERNAL observations (landmarks, geometry measurements, contact observations, joint angles) for model
fitting and validation, with explicit evidence level, uncertainty, validity masks, coordinate calibration and consent.
Data minimisation: no names, contact details, birth dates, addresses, images of faces or free-text identifiers.

Frames may carry `joint_angles` (GOS-Hand-1 joint values, rad) and/or `derived_angles` (other angle observables, e.g.
landmark interior angles of an external estimator), each name defined in the top-level `derived_angle_definitions` (M4).
Trials of an `external_dataset` may use hand = "unknown" when the source does not state it (M4).

Evidence levels (owner decision, M3b):
  R0 synthetic model poses          -> numerical/software correctness only
  R1 real video / external estimators -> qualitative plausibility and estimator agreement
  R2 independently measured, calibrated anatomical data -> quantitative validation within measurement uncertainty
"""
from __future__ import annotations
import math

SCHEMA = "gesture-os/reference-session@1"
EVIDENCE = ("R0", "R1", "R2")
SOURCE_KINDS = {"synthetic": ("R0",), "monocular_markerless": ("R1",), "multiview_markerless": ("R1", "R2"),
                "optical_mocap": ("R1", "R2"), "goniometer": ("R1", "R2"), "caliper": ("R2",), "manual_annotation": ("R1",),
                "external_dataset": ("R1", "R2")}
TASKS = ("neutral", "relaxed", "finger_flexion", "finger_spread", "thumb_radial_abduction", "thumb_palmar_abduction",
         "thumb_opposition", "pinch_pulp", "pinch_tip", "pinch_lateral", "custom")
CONTACT_TYPES = ("none", "pulp", "tip", "lateral", "other")
CONTACT_METHODS = ("observed_video", "observed_sensor", "self_report", "protocol_instruction", "inferred_from_model")
CONSENT = ("granted", "pending", "withdrawn", "not_applicable_synthetic")
FORBIDDEN_KEYS = {"first_name", "last_name", "full_name", "email", "phone", "address", "date_of_birth", "dob",
                  "birthdate", "face_image", "photo", "national_id", "ssn", "ip_address"}


def _walk(d, path="$"):
    if isinstance(d, dict):
        for k, v in d.items():
            yield path, k, v
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from _walk(v, f"{path}[{i}]")


def validate(d: dict) -> list[str]:
    """Return a list of problems (empty = valid)."""
    e = []
    if d.get("schema") != SCHEMA:
        return [f"schema must be {SCHEMA}"]
    for path, k, _ in _walk(d):
        if str(k).lower() in FORBIDDEN_KEYS:
            e.append(f"{path}.{k}: identifying field not allowed (data minimisation)")
    for blk in ("session", "subject", "consent"):
        if "name" in (d.get(blk) or {}):
            e.append(f"$.{blk}.name: identifying field not allowed (data minimisation)")
    if d.get("units") != {"length": "m", "angle": "rad", "time": "ns"}:
        e.append("units must be m / rad / ns")
    s = d.get("session", {})
    for k in ("session_id", "participant_code", "protocol_version"):
        if not s.get(k):
            e.append(f"session.{k} required")
    src = d.get("reference_source", {})
    kind, lvl = src.get("kind"), src.get("evidence_level")
    if kind not in SOURCE_KINDS:
        e.append(f"reference_source.kind must be one of {sorted(SOURCE_KINDS)}")
    elif lvl not in SOURCE_KINDS[kind]:
        e.append(f"evidence_level {lvl!r} not permitted for source kind {kind!r} (allowed: {SOURCE_KINDS[kind]})")
    if lvl == "R2" and not src.get("calibration", {}).get("uncertainty_m"):
        e.append("R2 data requires reference_source.calibration.uncertainty_m")
    cf = src.get("coordinate_frame", {})
    if not cf.get("description") or cf.get("handedness_of_axes") not in ("right-handed",):
        e.append("reference_source.coordinate_frame needs a description and right-handed axes")
    c = d.get("consent", {})
    if c.get("status") not in CONSENT:
        e.append(f"consent.status must be one of {CONSENT}")
    if kind == "synthetic" and c.get("status") != "not_applicable_synthetic":
        e.append("synthetic data must use consent.status = not_applicable_synthetic")
    if kind != "synthetic" and c.get("status") != "granted" and d.get("trials"):
        e.append("trials may only be stored with consent.status = granted (withdrawn/pending data must be removed)")
    if kind != "synthetic" and not (c.get("form_version") and c.get("retention_until") and "allows_sharing" in c):
        e.append("consent needs form_version, retention_until and allows_sharing")
    for g in d.get("geometry_measurements", []):
        if not (g.get("value_m", 0) > 0 and g.get("uncertainty_m", -1) >= 0 and g.get("method") and g.get("hand") in ("left", "right")):
            e.append(f"geometry measurement {g.get('name')!r} needs value_m > 0, uncertainty_m >= 0, method, hand")
    for ti, t in enumerate(d.get("trials", [])):
        p = f"trials[{ti}]"
        if t.get("task") not in TASKS:
            e.append(f"{p}.task must be one of {TASKS}")
        hands = ("left", "right", "unknown") if kind == "external_dataset" else ("left", "right")
        if t.get("hand") not in hands or t.get("effort") not in ("comfortable", "maximal", "not_applicable"):
            e.append(f"{p}: hand {'|'.join(hands)} and effort comfortable|maximal|not_applicable required")
        last = -math.inf
        for fi, f in enumerate(t.get("frames", [])):
            fp = f"{p}.frames[{fi}]"
            if not isinstance(f.get("t_ns"), int) or f["t_ns"] <= last:
                e.append(f"{fp}.t_ns must be an increasing integer")
            last = f.get("t_ns", last)
            lms, valid = f.get("landmarks"), f.get("landmark_valid")
            if lms is not None:
                if len(lms) != 21 or valid is None or len(valid) != 21:
                    e.append(f"{fp}: landmarks and landmark_valid must have 21 entries")
                else:
                    for i, (row, ok) in enumerate(zip(lms, valid)):
                        if (row is None) == bool(ok) or (row is not None and len(row) != 3):
                            e.append(f"{fp}: landmark {i} null/valid mismatch or not 3D")
            for j, v in (f.get("joint_angles") or {}).items():
                if not isinstance(v, (int, float)):
                    e.append(f"{fp}.joint_angles.{j} must be a number (omit unobserved joints; never fill in)")
            for j, v in (f.get("derived_angles") or {}).items():
                if not isinstance(v, (int, float)) or not math.isfinite(v):
                    e.append(f"{fp}.derived_angles.{j} must be a finite number (omit unobserved values; never fill in)")
                elif j not in (d.get("derived_angle_definitions") or {}):
                    e.append(f"{fp}.derived_angles.{j} has no entry in derived_angle_definitions")
            for j, v in (f.get("derived_angle_valid") or {}).items():
                if not isinstance(v, bool):
                    e.append(f"{fp}.derived_angle_valid.{j} must be a boolean")
                elif v != (j in (f.get("derived_angles") or {})):
                    e.append(f"{fp}.derived_angle_valid.{j} disagrees with the presence of derived_angles.{j}")
            ct = f.get("contact")
            if ct:
                if ct.get("type") not in CONTACT_TYPES or ct.get("method") not in CONTACT_METHODS:
                    e.append(f"{fp}.contact: type in {CONTACT_TYPES}, method in {CONTACT_METHODS}")
                if not (0.0 <= float(ct.get("confidence", -1)) <= 1.0):
                    e.append(f"{fp}.contact.confidence must be in [0, 1]")
                if ct.get("method") == "inferred_from_model" and lvl == "R2":
                    e.append(f"{fp}.contact: model-inferred contact cannot be part of R2 evidence")
    return e
