"""Run the ARCHIVED v0.2 forward kinematics (legacy/v0.2, unmodified) in an isolated subprocess and store its outputs.

  python tools/gen_legacy_fixtures.py [--check]  -> spec/fixtures/legacy_v02_cases.json

The archived package is also called `gesture_os`, so it is never imported into this process.
"""
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "legacy/v0.2/GestureOS_Research_SDK_v0_2"
OUT = ROOT / "spec/fixtures/legacy_v02_cases.json"
WRIST_OUT = ROOT / "spec/fixtures/legacy_wrist_conversion.json"

RUNNER = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
from gesture_os.kinematics import forward_kinematics
cases = json.loads(sys.stdin.read())
for c in cases:
    c["landmarks_legacy_frame"] = forward_kinematics(np.array(c["q"]), c["wrist"], handedness=c["handedness"]).tolist()
print(json.dumps(cases))
'''


def cases():
    rng = np.random.default_rng(2026)
    out = [{"id": "zero:right", "q": [0.0] * 20, "wrist": [0.0, 0.0], "handedness": "right"},
           {"id": "zero:left", "q": [0.0] * 20, "wrist": [0.0, 0.0], "handedness": "left"}]
    for i in range(16):
        q = rng.uniform(-0.6, 1.2, 20).round(12).tolist()
        w = rng.uniform(-0.5, 0.5, 2).round(12).tolist() if i % 2 else [0.0, 0.0]
        out.append({"id": f"random:{i}", "q": q, "wrist": w, "handedness": "left" if i % 3 == 0 else "right"})
    for k in range(20):                                    # one joint at a time
        q = [0.0] * 20; q[k] = 0.5
        out.append({"id": f"single:q{k:02d}", "q": q, "wrist": [0.0, 0.0], "handedness": "right"})
    for name, w in (("wrist_flex", [0.5, 0.0]), ("wrist_dev", [0.0, 0.3])):
        out.append({"id": f"single:{name}", "q": [0.0] * 20, "wrist": w, "handedness": "right"})
    return out


def wrist_cases():
    out = []
    for hand in ("right", "left"):
        for flex in (-0.4, 0.0, 0.4):
            for dev in (-0.3, 0.0, 0.3):
                if flex == 0.0 and dev == 0.0:
                    continue
                out.append({"id": f"wrist:{hand}:flex{flex:+.1f}:dev{dev:+.1f}", "q": [0.0] * 20, "wrist": [flex, dev], "handedness": hand})
    return out


def build_wrist() -> str:
    """Original archived output AND the converted current-model result for each wrist case."""
    sys.path.insert(0, str(ROOT / "python"))
    from gesture_os import HandModel
    from gesture_os.legacy_v02 import legacy_to_current_points, legacy_q_to_current, WRIST_V02
    r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(ARCHIVE)], input=json.dumps(wrist_cases()), capture_output=True, text=True, check=True)
    cases = json.loads(r.stdout)
    m = HandModel()
    for c in cases:
        conv = legacy_q_to_current(c["q"], c["wrist"], c["handedness"])
        c["converted_joints"] = {"wrist_flex": conv["wrist_flex"], "wrist_dev": conv["wrist_dev"]}
        c["positive_legacy_deviation_means"] = WRIST_V02.anatomical_direction_of_positive_legacy_deviation(c["handedness"])
        c["original_in_current_frame"] = legacy_to_current_points(c["landmarks_legacy_frame"]).round(12).tolist()
        c["current_model_landmarks"] = m.forward({**m.preset("neutral"), **conv}, c["handedness"], wrist_enabled=True).landmarks.round(12).tolist()
    return json.dumps({"schema": "gesture-os/legacy-wrist-conversion-fixtures@1", "conversion": __import__("dataclasses").asdict(WRIST_V02),
                       "cases": cases}, indent=0)


def build() -> str:
    r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(ARCHIVE)], input=json.dumps(cases()), capture_output=True, text=True, check=True)
    import hashlib
    kin = (ARCHIVE / "gesture_os/kinematics.py").read_bytes()
    return json.dumps({"schema": "gesture-os/legacy-v02-fixtures@1", "archive_kinematics_sha256": hashlib.sha256(kin).hexdigest(),
                       "frame": "legacy wrist frame: +X radial, +Y distal, +Z dorsal", "cases": json.loads(r.stdout)}, indent=0)


if __name__ == "__main__":
    wtxt = build_wrist()
    if "--check" not in sys.argv:
        WRIST_OUT.write_text(wtxt)
        print("wrote", WRIST_OUT.relative_to(ROOT))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from fixture_compare import same_json_text
        wp = ["missing"] if not WRIST_OUT.exists() else same_json_text(WRIST_OUT.read_text(), wtxt)
        if wp:
            print("STALE wrist fixtures:", wp); sys.exit(1)
    txt = build()
    if "--check" in sys.argv:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from fixture_compare import same_json_text
        problems = ["missing"] if not OUT.exists() else same_json_text(OUT.read_text(), txt)
        sys.exit(0 if not problems else (print("STALE legacy fixtures:", problems) or 1))
    OUT.write_text(txt)
    print("wrote", OUT.relative_to(ROOT))
