"""M11: software-licence registry, AGPL isolation policy, B1-min package and native-path record consistency."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIC = json.loads((ROOT / "research/m11/software_licenses.json").read_text())
PKG = json.loads((ROOT / "research/m11/b1min_package.json").read_text())
NAT = json.loads((ROOT / "research/m11/pieeg_native_path.json").read_text())
MODES = {"separate_process", "modification", "redistribution", "incorporation"}


def test_registry_complete():
    ids = set()
    for c in LIC["components"]:
        assert c["id"] not in ids
        ids.add(c["id"])
        for k in ("version", "source", "license", "role", "use_in_gesture_os", "obligations"):
            assert c.get(k), (c["id"], k)
        assert set(c["obligations"]) == MODES, c["id"]
    assert {"pieeg-core", "pieeg-server", "PiEEG-16-sdk", "capture-tool"} <= ids
    core = next(c for c in LIC["components"] if c["id"] == "pieeg-core")
    assert core["license"] == "AGPL-3.0-or-later" and "commercial" in core["commercial_option"].lower()
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in core["artifact_sha256"].values())
    rust = LIC["rust_dependencies_of_pieeg_core"]["items"]
    assert len(rust) == 29 and not any("GPL" in r["license"] for r in rust)


def test_no_agpl_import_in_gesture_os():
    """Policy rule 1: pieeg_core (AGPL) is never imported by the gesture_os package or the browser app."""
    pat = re.compile(r"^\s*(import|from)\s+pieeg_core|require\(['\"]pieeg|import\s+.*['\"]pieeg", re.M)
    offenders = [str(p) for d in ("python/gesture_os", "web/src") for p in (ROOT / d).rglob("*")
                 if p.suffix in (".py", ".ts", ".tsx", ".js") and pat.search(p.read_text(errors="ignore"))]
    assert offenders == []


def test_capture_tool_is_the_only_pieeg_core_user():
    users = [p.relative_to(ROOT).as_posix() for d in ("python", "bench", "legacy", "research", "spec") for p in (ROOT / d).rglob("*.py")
             if re.search(r"^\s*(import|from)\s+pieeg_core", p.read_text(errors="ignore"), re.M)]
    assert users == ["bench/pieeg_capture/pieeg_capture.py"]


def test_b1min_package_totals_and_split():
    b = PKG["configurations"]["B1-bench"]
    w = PKG["configurations"]["B1-wear"]
    assert b["requested"] is True and w["requested"] is False
    assert set(b["device_config"]["contact_permitted"]) == {"none", "phantom"}
    lo = sum(i["price"]["low"] or 0 for i in b["items"] if i["required"])
    hi = sum(i["price"]["high"] or 0 for i in b["items"] if i["required"])
    assert (lo, hi) == (b["total_required"]["low"], b["total_required"]["high"]) == (700, 1205)
    assert "NOT" in w["purpose"] and "wear_permitted" in w["purpose"]
    assert "not sent" in PKG["status"].lower() and "nothing purchased" in PKG["status"].lower()
    st = {p["id"]: p["status"] for p in PKG["pre_payment_checklist"]}
    assert set(st) == {f"PP{i}" for i in range(1, 8)} and st["PP2"] == "OPEN" and st["PP7"] == "OPEN"


def test_native_path_caveats_map_to_bench_tests():
    matrix = json.loads((ROOT / "research/m11/bench_matrix.json").read_text())
    tests = {t["id"] for t in matrix["tests"]}
    for c in NAT["caveats"]:
        assert c["evidence"] and all(e["source"].startswith("https://") for e in c["evidence"])
        assert set(c["bench_tests"]) <= tests, c["id"]
    assert NAT["native_path"]["channels_supported"] == [8, 16, 24]       # no 12-channel mode (C4)
    assert "CANDIDATE" in NAT["status"]
