"""Dataset adapter interfaces. Adapters convert external formats to canonical PoseSequence."""
from __future__ import annotations
from typing import Protocol, runtime_checkable
import json

from .schema import PoseSequence, PoseFrame, Provenance, load_json


@runtime_checkable
class DatasetAdapter(Protocol):
    name: str
    def can_load(self, path: str) -> bool: ...
    def load(self, path: str) -> PoseSequence | tuple[PoseSequence, PoseSequence]: ...


class CanonicalJSONAdapter:
    name = "canonical-json"

    def can_load(self, path: str) -> bool:
        try:
            with open(path, encoding="utf-8") as fh:
                return str(json.load(fh).get("schema", "")).startswith("gesture-os/pose-")
        except Exception:
            return False

    def load(self, path: str):
        return load_json(path)


class MediaPipeLandmarkAdapter:
    """Landmark-only data (e.g. MediaPipe Hands, 21x3 per frame, JSON list of
    {"t_ns":..., "landmarks":[[x,y,z],...]}). Joint angles are NOT inferred
    (no inverse kinematics yet): every joint is marked 'unavailable'."""
    name = "mediapipe-landmarks"

    def __init__(self, joint_names: list[str], handedness="right", kind="real", source=""):
        self.joint_names, self.handedness, self.kind, self.source = joint_names, handedness, kind, source

    def can_load(self, path: str) -> bool:
        return path.endswith(".json")

    def load(self, path: str) -> PoseSequence:
        with open(path, encoding="utf-8") as fh:
            rows = json.load(fh)
        frames = []
        for r in rows:
            lm = r["landmarks"]
            if len(lm) != 21:
                raise ValueError("expected 21 landmarks per frame")
            frames.append(PoseFrame(t_ns=int(r["t_ns"]), joints={n: None for n in self.joint_names},
                                    status={n: "unavailable" for n in self.joint_names}, landmarks=lm))
        return PoseSequence(handedness=self.handedness, frames=frames,
                            provenance=Provenance(kind=self.kind, source=self.source or path,
                                                  notes="landmark-only; joint angles unavailable (no IK)"))


REGISTRY: list[type] = [CanonicalJSONAdapter, MediaPipeLandmarkAdapter]
