"""Loader for the shared hand-model specification (spec/hand_model.json)."""
from __future__ import annotations
import copy, json, os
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
        """All non-optional joints: the canonical 20 plus any experimental variant joints (appended)."""
        return [j["name"] for j in self.raw["joints"] if not j["optional"]]

    @property
    def variant_id(self) -> str | None:
        return (self.raw.get("variant") or {}).get("variant_id")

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


def load_spec(path: str | os.PathLike | None = None, variant: str | dict | None = None) -> HandSpec:
    """Load the canonical spec, optionally merged with an EXPERIMENTAL variant overlay
    (a variant id under spec/variants/, a path, or an already-parsed dict)."""
    p = Path(path) if path else default_spec_path()
    with open(p, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if raw.get("schema") != "gesture-os/hand-model@1":
        raise ValueError(f"unsupported spec schema {raw.get('schema')!r}")
    if variant is not None:
        if isinstance(variant, dict):
            ov = variant
        else:
            vp = Path(variant)
            if not vp.suffix:
                vp = p.parent / "variants" / f"{variant}.json"
            with open(vp, "r", encoding="utf-8") as fh:
                ov = json.load(fh)
        raw = apply_variant(raw, ov)
    return HandSpec(raw)


def apply_variant(base: dict, ov: dict) -> dict:
    """Merge rule (mirrored in web/src/core/spec.ts):
    - add_joints are appended after the canonical 22 joints (canonical indices never change);
    - chain_overrides[name] replaces the listed fields of that chain;
    - every preset gets 0.0 for added joints unless preset_overrides sets it."""
    if ov.get("schema") != "gesture-os/hand-model-variant@1":
        raise ValueError(f"unsupported variant schema {ov.get('schema')!r}")
    raw = copy.deepcopy(base)
    n = len(raw["joints"])
    for k, j in enumerate(ov.get("add_joints", [])):
        raw["joints"].append({**j, "index": n + k})
    for ch in raw["chains"]:
        ch.update(copy.deepcopy(ov.get("chain_overrides", {}).get(ch["name"], {})))
    for pname, q in raw["presets"].items():
        for j in ov.get("add_joints", []):
            q.setdefault(j["name"], 0.0)
        q.update(ov.get("preset_overrides", {}).get(pname, {}))
    raw["variant"] = {k: ov[k] for k in ("variant_id", "label", "status", "description", "parameters") if k in ov}
    return raw
