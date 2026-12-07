"""M14 ADR-001: the intentional-interaction and command layers stay sensor-agnostic. They must not import (directly or
transitively) acquisition, EMG signal processing, timing or hand-model code, so a new sensor or decoder can feed them through
WindowDecision without changing them. Static import analysis only; behaviour is covered by the existing suites."""
import ast
from pathlib import Path

from gesture_os.rt import decision, e1b_gate, pipeline, safeguards

PKG = Path(__file__).resolve().parents[1] / "gesture_os"
INTERACTION_LAYER = ("rt.decision", "rt.interaction", "rt.bounded", "rt.actions", "rt.activation", "rt.e1b_gate", "rt.supervisor")
SENSOR_SPECIFIC = ("rt.pipeline", "rt.continuity", "rt.sources", "rt.pieeg_import", "rt.skew", "rt.sync", "rt.layout", "rt.release", "rt.recorder",
                   "rt.bench", "rt.safeguards", "sensing.emg_baseline", "sensing.rejection", "sensing.calibration", "kinematics",
                   "spec", "effective_axes", "thumb_variants")


def _imports(mod: str) -> set[str]:
    path = PKG / (mod.replace(".", "/") + ".py")
    pkg = mod.rsplit(".", 1)[0] if "." in mod else ""
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = pkg.split(".") if pkg else []
            base = base[:len(base) - (node.level - 1)] if node.level > 1 else base
            target = ".".join(base + ([node.module] if node.module else []))
            names = [target] if node.module else [".".join(base + [a.name]) for a in node.names]
            out |= {n for n in names if (PKG / (n.replace(".", "/") + ".py")).exists()}
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("gesture_os."):
            out.add(node.module[len("gesture_os."):])
    return out


def _closure(mod: str) -> set[str]:
    seen, todo = set(), [mod]
    while todo:
        m = todo.pop()
        for n in _imports(m) - seen:
            seen.add(n)
            todo.append(n)
    return seen


def test_interaction_layer_does_not_depend_on_a_sensing_technology():
    bad = {m: sorted(_closure(m) & set(SENSOR_SPECIFIC)) for m in INTERACTION_LAYER}
    assert all(not v for v in bad.values()), bad


def test_moved_definitions_are_re_exported_unchanged():
    assert pipeline.WindowDecision is decision.WindowDecision
    assert safeguards.e1b_permitted is e1b_gate.e1b_permitted
    assert safeguards.E1B_CHECKS is e1b_gate.E1B_CHECKS and safeguards.E1B_SCHEMA == "gesture-os/e1b-gate@1"
