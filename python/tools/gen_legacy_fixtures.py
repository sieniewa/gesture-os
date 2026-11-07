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


def build() -> str:
    r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(ARCHIVE)], input=json.dumps(cases()), capture_output=True, text=True, check=True)
    import hashlib
    kin = (ARCHIVE / "gesture_os/kinematics.py").read_bytes()
    return json.dumps({"schema": "gesture-os/legacy-v02-fixtures@1", "archive_kinematics_sha256": hashlib.sha256(kin).hexdigest(),
                       "frame": "legacy wrist frame: +X radial, +Y distal, +Z dorsal", "cases": json.loads(r.stdout)}, indent=0)


if __name__ == "__main__":
    txt = build()
    if "--check" in sys.argv:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from fixture_compare import same_json_text
        problems = ["missing"] if not OUT.exists() else same_json_text(OUT.read_text(), txt)
        sys.exit(0 if not problems else (print("STALE legacy fixtures:", problems) or 1))
    OUT.write_text(txt)
    print("wrote", OUT.relative_to(ROOT))
