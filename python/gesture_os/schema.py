"""Canonical data schemas (JSON) for poses, sequences and comparisons.

Schemas:
  gesture-os/pose-sequence@1   — one stream of frames
  gesture-os/pose-comparison@1 — reference + prediction streams
Units are always metres / radians / nanoseconds. A joint value of ``null``
means *unavailable*; it is never silently replaced.
"""
from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from typing import Any

SEQ_SCHEMA = "gesture-os/pose-sequence@1"
CMP_SCHEMA = "gesture-os/pose-comparison@1"
UNITS = {"length": "m", "angle": "rad", "time": "ns"}
DATA_KINDS = ("synthetic", "real", "simulated", "interactive")
JOINT_STATUS = ("measured", "estimated", "unavailable", "ambiguous")


@dataclass
class Provenance:
    kind: str                       # synthetic | real | simulated | interactive
    source: str = ""
    sensing_modality: str = "none"  # e.g. emg, acoustic, ultrasound, eit, optical, imu, fused, none
    generator: str = ""
    created: str = ""
    notes: str = ""

    def __post_init__(self):
        if self.kind not in DATA_KINDS:
            raise ValueError(f"provenance.kind must be one of {DATA_KINDS}")


@dataclass
class PoseFrame:
    t_ns: int
    joints: dict[str, float | None]
    status: dict[str, str] = field(default_factory=dict)        # per-joint JOINT_STATUS (default measured if value else unavailable)
    uncertainty: dict[str, float] = field(default_factory=dict)  # per-joint 1-sigma, radians
    tracking_valid: bool = True
    root: dict | None = None                                      # {"position": [m], "quaternion_wxyz": [...]}
    landmarks: list | None = None                                 # optional raw (21,3) metres, null rows = missing

    def to_json(self) -> dict:
        d = {"t_ns": int(self.t_ns), "joints": self.joints, "tracking_valid": self.tracking_valid}
        if self.status: d["status"] = self.status
        if self.uncertainty: d["uncertainty"] = self.uncertainty
        if self.root: d["root"] = self.root
        if self.landmarks is not None: d["landmarks"] = self.landmarks
        return d

    @staticmethod
    def from_json(d: dict) -> "PoseFrame":
        if "t_ns" not in d or "joints" not in d:
            raise ValueError("frame requires t_ns and joints")
        for k, v in d["status"].items() if "status" in d else []:
            if v not in JOINT_STATUS:
                raise ValueError(f"invalid joint status {v!r} for {k}")
        return PoseFrame(t_ns=int(d["t_ns"]), joints=dict(d["joints"]), status=dict(d.get("status", {})),
                         uncertainty=dict(d.get("uncertainty", {})), tracking_valid=bool(d.get("tracking_valid", True)),
                         root=d.get("root"), landmarks=d.get("landmarks"))


@dataclass
class PoseSequence:
    handedness: str
    provenance: Provenance
    frames: list[PoseFrame]
    wrist_enabled: bool = False
    calibration: dict = field(default_factory=lambda: {"scale": 1.0})
    model: dict = field(default_factory=lambda: {"id": "gos-handlab-kinematic", "version": "0.5.0"})
    label: str = ""
    joint_conventions: dict = field(default_factory=lambda: {"mcp_abd": "signed_ulnar_positive"})
    participant_id: str | None = None   # for GOS-Bench-1 (proposed v1) participant-macro aggregation
    session_id: str | None = None

    def to_json(self) -> dict:
        extra = {k: v for k, v in (("participant_id", self.participant_id), ("session_id", self.session_id)) if v}
        return {"schema": SEQ_SCHEMA, "units": UNITS, "label": self.label, **extra, "handedness": self.handedness,
                "wrist_enabled": self.wrist_enabled, "model": self.model, "joint_conventions": self.joint_conventions,
                "calibration": self.calibration,
                "provenance": asdict(self.provenance), "frames": [f.to_json() for f in self.frames]}

    @staticmethod
    def from_json(d: dict) -> "PoseSequence":
        if d.get("schema") != SEQ_SCHEMA:
            raise ValueError(f"expected {SEQ_SCHEMA}, got {d.get('schema')!r}")
        if d.get("units", UNITS) != UNITS:
            raise ValueError(f"units must be {UNITS}")
        if d.get("handedness") not in ("left", "right"):
            raise ValueError("handedness must be left or right")
        from .conventions import sequence_convention
        return PoseSequence(handedness=d["handedness"], provenance=Provenance(**d["provenance"]),
                            joint_conventions={"mcp_abd": sequence_convention(d)},
                            frames=[PoseFrame.from_json(f) for f in d["frames"]],
                            wrist_enabled=bool(d.get("wrist_enabled", False)),
                            calibration=d.get("calibration", {"scale": 1.0}), model=d.get("model", {}),
                            label=d.get("label", ""), participant_id=d.get("participant_id"),
                            session_id=d.get("session_id"))


def comparison_to_json(reference: PoseSequence, prediction: PoseSequence, label: str = "") -> dict:
    return {"schema": CMP_SCHEMA, "units": UNITS, "label": label,
            "reference": reference.to_json(), "prediction": prediction.to_json()}


def load_json(path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        d = json.load(fh)
    if d.get("schema") == SEQ_SCHEMA:
        return PoseSequence.from_json(d)
    if d.get("schema") == CMP_SCHEMA:
        return PoseSequence.from_json(d["reference"]), PoseSequence.from_json(d["prediction"])
    raise ValueError(f"unknown schema {d.get('schema')!r}")


def save_json(obj, path) -> None:
    d = obj.to_json() if hasattr(obj, "to_json") else obj
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1)
