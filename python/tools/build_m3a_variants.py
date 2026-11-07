"""Write the axis-corrected M3a variants. Parameters are the M2 sweep values, unchanged, so that the ONLY difference to
spec/variants/B.json / E.json is the corrected CMC construction (gesture_os/thumb_variants.py)."""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.thumb_variants import build_overlay  # noqa: E402

D = math.radians
VARIANTS = {
    "Bc": build_overlay("Bc", D(40), D(60), D(60), mcp_abd=False, label="4-DOF, corrected CMC axes (M2 B parameters)",
                        description="Variant B re-implemented with the axis-corrected construction: elevation and pronation applied AFTER "
                                    "the CMC rotations (CMC flexion about the palm normal, abduction about the in-plane perpendicular axis)."),
    "Ec": build_overlay("Ec", D(40), D(60), D(60), mcp_abd=True, k_flex=1.0, label="5-DOF + coupled CMC rotation, corrected CMC axes (M2 E parameters)",
                        description="Variant E re-implemented with the axis-corrected construction; + thumb MCP abduction (x00) and axial rotation "
                                    "about the metacarpal coupled to CMC flexion (k_flex = 1.0, uncalibrated)."),
}
if __name__ == "__main__":
    for k, v in VARIANTS.items():
        (ROOT / f"spec/variants/{k}.json").write_text(json.dumps(v, indent=1))
        print("wrote", k)
