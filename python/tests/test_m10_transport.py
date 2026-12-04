"""M10 acquisition-link verification: ADC rates never count as path evidence; nothing VERIFIED without a bench result."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.sensing import transport as T  # noqa: E402

DOC = json.loads((ROOT / "research/m10/transport_options.json").read_text())


def test_payload_arithmetic():
    assert T.payload_bps(16, 2000, 24) == 768_000           # directive figure
    assert T.payload_bps(12, 1000, 24) == 288_000


def test_documented_cyton_daisy_path_is_no_go():
    ev = T.evaluate(DOC)
    assert ev["openbci_cyton_daisy_rf"]["status"] == "NO-GO"
    assert any("125" in r for r in ev["openbci_cyton_daisy_rf"]["reasons"])
    assert ev["openbci_cyton_daisy_wifi"]["status"] == "NO-GO"      # discontinued
    assert ev["hackeeg_1board"]["status"] == "NO-GO"                # 8 channels


def test_adc_rate_alone_never_makes_a_candidate():
    o = copy.deepcopy(next(x for x in DOC["options"] if x["id"] == "pieeg16_native"))
    o["path_evidence"] = [e for e in o["path_evidence"] if e["scope"] == "adc"]
    assert T.classify(o, DOC["requirements"])["status"] == "UNVERIFIED"
    assert T.evaluate(DOC)["hackeeg_2board"]["status"] == "UNVERIFIED"   # stacking claim + single-CS firmware


def test_nothing_verified_without_bench_and_rate_never_relaxed():
    ev = T.evaluate(DOC)
    assert all(v["status"] != "VERIFIED" for v in ev.values())
    assert not any(e["level"] == "measured_bench" for o in DOC["options"] for e in o["path_evidence"])
    assert DOC["requirements"]["min_rate_hz"] == 1000 and DOC["requirements"]["target_rate_hz"] == 2000
    o = copy.deepcopy(next(x for x in DOC["options"] if x["id"] == "pieeg16_native"))
    o["path_evidence"].append({"scope": "path", "level": "measured_bench", "claim": "x", "source": "bench", "where": "-"})
    assert T.classify(o, DOC["requirements"])["status"] == "CANDIDATE"       # bench evidence without a loss verdict
    o["bench_loss_ok"] = True
    assert T.classify(o, DOC["requirements"])["status"] == "VERIFIED"
    o["rate_hz"] = 500
    assert T.classify(o, DOC["requirements"])["status"] == "NO-GO"


def test_rows_complete_and_sourced():
    need = ["hardware_revision", "firmware_software", "channels", "rate_hz", "link", "sustained_throughput", "packet_loss",
            "timestamping", "price", "availability", "evidence_quality", "decision"]
    for o in DOC["options"]:
        for k in need:
            assert k in o, (o["id"], k)
        assert o["evidence_quality"] in DOC["evidence_levels"]
        for e in o["path_evidence"]:
            assert e["source"].startswith("http") and e["level"] in DOC["evidence_levels"]
        assert o["price"]["source"].startswith("http")
        if o["price"]["type"] == "quote":
            assert o["price"]["low"] is None


def test_generated_doc_matches_data():
    md = (ROOT / "docs/m10/transport-capability.md").read_text()
    ev = T.evaluate(DOC)
    for o in DOC["options"]:
        assert o["name"] in md and f"**{ev[o['id']]['status']}**" in md
    assert "768 kbit/s" in md
