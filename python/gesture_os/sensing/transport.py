"""M10 acquisition-link verification: payload arithmetic and evidence-based classification of transport options.

Rules (M10 directive):
- an ADC's maximum sample rate is never evidence that the complete board-to-host path carries the data;
- only path-level evidence counts; vendor documentation of the complete path makes an option a CANDIDATE,
  only a measured bench result makes it VERIFIED;
- the required rate is never reduced to fit an option.
"""
from __future__ import annotations

LEVEL_RANK = {"secondary": 0, "third_party_doc": 1, "vendor_spec": 2, "vendor_path_doc": 3, "measured_bench": 4}
STATUSES = ("NO-GO", "UNVERIFIED", "CANDIDATE", "VERIFIED")


def payload_bps(channels: int, rate_hz: float, bits: int = 24) -> float:
    """Raw sample payload in bit/s before framing/protocol overhead (16 x 24 bit x 2 kHz = 768 kbit/s)."""
    return float(channels) * float(rate_hz) * float(bits)


def best_path_level(option: dict) -> str | None:
    """Highest evidence level among PATH-scoped evidence; ADC/firmware/availability statements are ignored."""
    levels = [e["level"] for e in option.get("path_evidence", []) if e.get("scope") == "path"]
    return max(levels, key=LEVEL_RANK.__getitem__) if levels else None


def classify(option: dict, req: dict) -> dict:
    """Technical status of one option against the E1 requirement (procurement decisions are separate)."""
    reasons = []
    ch, rate = option.get("channels"), option.get("rate_hz")
    level = best_path_level(option)
    if option.get("availability") == "discontinued":
        reasons.append("not purchasable (discontinued)")
    if ch is not None and ch < req["channels_primary"]:
        reasons.append(f"{ch} channels < {req['channels_primary']} required")
    if rate is not None and level in ("vendor_path_doc", "measured_bench") and rate < req["min_rate_hz"]:
        reasons.append(f"documented path rate {rate} Hz < minimum {req['min_rate_hz']} Hz")
    if reasons:
        status = "NO-GO"
    elif level == "measured_bench" and rate is not None and rate >= req["min_rate_hz"] and option.get("bench_loss_ok") is True:
        status = "VERIFIED"
    elif level in ("vendor_path_doc", "measured_bench") and rate is not None and rate >= req["min_rate_hz"]:
        status = "CANDIDATE"
        reasons.append("vendor documents the complete path at this configuration; bench verification outstanding")
    else:
        status = "UNVERIFIED"
        reasons.append("rate at this channel count not established by path-level evidence" if rate is None or level is None
                       or LEVEL_RANK[level] < LEVEL_RANK["vendor_path_doc"] else "path evidence insufficient")
    return {"status": status, "path_evidence_level": level, "meets_target_rate": bool(rate and rate >= req["target_rate_hz"]),
            "payload_kbit_s": None if (ch is None or rate is None or option.get("bits") is None) else payload_bps(ch, rate, option["bits"]) / 1e3,
            "reasons": reasons}


def evaluate(doc: dict) -> dict:
    req = doc["requirements"]
    return {o["id"]: classify(o, req) for o in doc["options"]}
