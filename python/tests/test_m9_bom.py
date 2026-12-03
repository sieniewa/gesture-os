"""M9 proposed BOM: nothing purchased, every price traceable or flagged as estimate/quote, generated doc consistent."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
import m9_bom  # noqa: E402

BOM = json.loads((ROOT / "research/m9/bom.json").read_text())


def test_bom_is_proposal_and_traceable():
    assert "NOTHING PURCHASED" in BOM["status"]
    for i in BOM["items"]:
        p = i["price"]
        assert p["type"] in BOM["price_types"], i["item"]
        assert i["design"] in set(BOM["designs"]) | {"ALL"}
        if p["type"] in ("listing", "from_price"):
            assert p.get("source", "").startswith("http"), i["item"]
        if p["type"] == "quote":
            assert p["low"] is None and p["high"] is None
        else:
            assert p["low"] is not None and p["low"] <= p["high"]
    for r in BOM["rejected_options"]:
        assert r["reason"] and r["source"].startswith("http")


def test_unpriced_items_are_reported_not_zeroed():
    t = m9_bom.totals(BOM)
    assert "High-rate streaming link (>= 1 kHz for 16 ch)" in t["B"]["unpriced"]
    assert all(v["low"] <= v["high"] for v in t.values())


def test_generated_doc_matches_data():
    t = m9_bom.totals(BOM)
    md = (ROOT / "docs/m9/bom.md").read_text()
    for d, v in t.items():
        assert f"{v['low']:,}–{v['high']:,}" in md
