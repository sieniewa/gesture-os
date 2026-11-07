"""Loader for the shared hand-model specification (spec/hand_model.json)."""
from __future__ import annotations
import json, os
from dataclasses import dataclass
from pathlib import Path

SPEC_ENV = "GOS_SPEC_PATH"


def default_spec_path() -> Path:
    env = os.environ.get(SPEC_ENV)
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "spec" / "hand_model.json"
        if cand.exists():
            return cand
    raise FileNotFoundError("spec/hand_model.json not found; set GOS_SPEC_PATH")


@dataclass(frozen=True)
class HandSpec:
    raw: dict

    @property
    def joint_names(self) -> list[str]:
        return [j["name"] for j in self.raw["joints"]]

    @property
    def finger_joint_names(self) -> list[str]:
        return [j["name"] for j in self.raw["joints"] if not j["optional"]]

    @property
    def wrist_joint_names(self) -> list[str]:
        return [j["name"] for j in self.raw["joints"] if j["optional"]]

    @property
    def visualization_bounds(self) -> dict[str, tuple[float, float]]:
        """Legacy UI slider limits. NOT anatomical range of motion."""
        return {j["name"]: tuple(j["visualization_bounds"]) for j in self.raw["joints"]}

    # Backwards-compatible alias; deliberately points at *visualization* bounds only.
    limits = visualization_bounds

    @property
    def anatomical_bounds(self) -> dict[str, tuple[float, float] | None]:
        """Calibrated anatomical ROM. Currently UNDECIDED -> every entry is None."""
        return {j["name"]: (tuple(j["anatomical_bounds"]) if j["anatomical_bounds"] else None) for j in self.raw["joints"]}

    @property
    def legacy_ids(self) -> dict[str, str]:
        return {j["name"]: j["legacy_id"] for j in self.raw["joints"]}

    @property
    def landmark_names(self) -> list[str]:
        return [l["name"] for l in self.raw["landmarks"]]

    @property
    def chains(self) -> list[dict]:
        return self.raw["chains"]

    @property
    def edges(self) -> list[tuple[int, int]]:
        return [tuple(e) for e in self.raw["skeleton_edges"]]

    @property
    def fingertips(self) -> list[int]:
        return list(self.raw["fingertips"])

    @property
    def presets(self) -> dict[str, dict[str, float]]:
        return self.raw["presets"]


def load_spec(path: str | os.PathLike | None = None) -> HandSpec:
    p = Path(path) if path else default_spec_path()
    with open(p, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if raw.get("schema") != "gesture-os/hand-model@1":
        raise ValueError(f"unsupported spec schema {raw.get('schema')!r}")
    return HandSpec(raw)
