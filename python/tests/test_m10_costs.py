"""M10 cost comparison: nothing purchased, quotes never counted as zero, EUR converted with an explicit assumption."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python" / "tools"))
import m10_costs  # noqa: E402

DOC = json.loads((ROOT / "research/m10/e1a_costs.json").read_text())
TRANSPORT = {o["id"] for o in json.loads((ROOT / "research/m10/transport_options.json").read_text())["options"]}


def test_proposal_status_and_traceability():
    assert "NOTHING PURCHASED" in DOC["status"] and "not an authorized spending ceiling" in DOC["planning_target_note"].lower()
    for k, it in DOC["items"].items():
        p = it["price"]
        assert p["type"] in DOC["price_types"], k
        if p["type"] in ("listing", "secondary"):
            assert p["source"].startswith("http"), k
        if p["type"] == "quote":
            assert p["low"] is None and p["high"] is None
        else:
            assert p["low"] <= p["high"]
    for c in DOC["configurations"]:
        assert c["transport_option"] in TRANSPORT
        assert all(k in DOC["items"] for s in c["stages"].values() for k in s)


def test_quotes_are_open_risks_not_zero():
    cfg = {c["id"]: c for c in DOC["configurations"]}
    t = m10_costs.config_totals(DOC, cfg["A-rent"])
    assert t["total"]["unpriced"] and t["total"]["vs_target"] == "open (quote needed)"
    b1 = m10_costs.config_totals(DOC, cfg["B1"])
    assert b1["total"]["unpriced"] == [] and b1["total"]["high"] <= DOC["planning_target_usd"]


def test_eur_uses_fx_range():
    cfg = next(c for c in DOC["configurations"] if c["id"] == "A-buy-biosemi")
    t = m10_costs.config_totals(DOC, cfg)
    fx = DOC["fx_assumption"]
    assert t["bench"]["low"] == round(18000 * fx["EUR_to_USD_low"]) and t["bench"]["high"] == round(18000 * fx["EUR_to_USD_high"])
    assert t["total"]["vs_target"] == "above target"


def test_generated_doc_matches():
    md = (ROOT / "docs/m10/cost-comparison.md").read_text()
    for c in DOC["configurations"]:
        s = m10_costs.config_totals(DOC, c)["total"]
        assert f"{s['low']:,}–{s['high']:,}" in md
