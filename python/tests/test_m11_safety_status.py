"""M11 safety status guards: reference/bias placement stays UNDECIDED (candidates only), the wear gate stays closed without a
human-signed review, and the M11 checklist addendum is part of the wear checklist."""
import json
from pathlib import Path

from gesture_os.sensing import safety_gate

ROOT = Path(__file__).resolve().parents[2]


def wear_layouts():
    for p in sorted((ROOT / "spec/emg_layouts").glob("*.json")):
        lay = json.loads(p.read_text())
        if lay.get("kind") != "phantom":
            yield p.name, lay


def test_reference_and_bias_placement_not_approved():
    names = []
    for name, lay in wear_layouts():
        names.append(name)
        for part in ("reference", "bias"):
            el = lay[part]
            assert el["site"].startswith("UNDECIDED"), (name, part)
            assert "S11.4" in el.get("placement_status", ""), (name, part)
    assert names


def test_wear_gate_closed_without_signoff_and_addendum_loaded():
    ck = safety_gate.load_checklist()
    assert "S11" in ck["areas"]
    assert {f"S11.{i}" for i in range(1, 7)} <= {it["id"] for it in ck["items"]}
    ok, reasons = safety_gate.wear_permitted(None, "any-device-config")
    assert ok is False and reasons
