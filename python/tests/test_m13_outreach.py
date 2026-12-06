"""M13 H0 outreach record: DRAFT/SENT/REPLIED/VERIFIED with evidence, dependency rule for the logic analyser, confirmed cost
only from verified written quotes, and the recording tool (evidence never committed)."""
import copy
import json
import sys
from pathlib import Path

import pytest

from gesture_os.sensing import hgates as H

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python/tools"))
import m13_outreach as T  # noqa: E402

REC = H.load(H.OUTREACH_STATUS)
EV = {"kind": "saved_copy_sha256", "ref": "owner archive", "sha256": "a" * 64}


def req(state, sent=None, reply=None, verified=None):
    return {"id": "R2-quote-pieeg", "state": state, "sent": sent, "reply": reply, "verified": verified}


def test_current_record_is_all_draft_and_h0_open():
    assert REC["schema"].endswith("@2") and all(r["state"] == "DRAFT" and r["sent"] is None and r["reply"] is None for r in REC["requests"])
    st = H.h0_status()
    assert not st["pass"] and st["requests_sent"] == [] and st["record_errors"] == [] and len(st["requests_draft"]) == 4
    assert {"H0.clock_topology", "H0.test_points", "H0.revision", "H0.reviewer_pathway"} <= set(st["open"])
    assert st["confirmed_cost"]["confirmed"] is False
    assert "NOT authorized" in REC["candidate"]["ceiling_status"] and REC["candidate"]["proposed_ceiling_usd"] == 1600
    assert REC["public_source_checks"][0]["PiEEG-16"].startswith("c4f0498")
    assert json.loads((ROOT / "research/m12/h0_procurement_status.json").read_text())["superseded_by"].startswith("research/m13/")


def test_state_needs_its_own_evidence_and_is_never_inferred():
    assert H.validate_outreach(req("SENT")) == ("DRAFT", ["R2-quote-pieeg: claimed SENT but SENT evidence incomplete (sent.on, sent.channel and sent.by required)"])
    sent = {"on": "2026-12-08", "channel": "email", "by": "owner", "evidence": EV}
    assert H.validate_outreach(req("SENT", sent)) == ("SENT", [])
    weak = {**sent, "evidence": {"kind": "owner_statement", "statement_on": "2026-12-08", "ref": "chat"}}
    assert H.validate_outreach(req("SENT", weak))[0] == "SENT"
    assert H.validate_outreach(req("SENT", {**sent, "by": "claude"}))[0] == "DRAFT"
    assert H.validate_outreach(req("SENT", {**sent, "by": "authorized_by_owner"}))[0] == "DRAFT"     # needs authorization_ref
    early = {"on": "2026-12-07", "summary": "x", "evidence": EV}
    st, e = H.validate_outreach(req("REPLIED", sent, early))
    assert st == "SENT" and "before sent.on" in e[0]
    rep = {"on": "2026-12-10", "summary": "revision V1.1", "evidence": EV}
    assert H.validate_outreach(req("REPLIED", sent, rep)) == ("REPLIED", [])
    assert H.validate_outreach(req("VERIFIED", sent, rep, {"on": "2026-12-11", "by": "owner"}))[0] == "REPLIED"
    assert H.validate_outreach(req("VERIFIED", sent, rep, {"on": "2026-12-11", "by": "owner", "items": ["Q1"]}))[0] == "VERIFIED"
    assert H.validate_outreach(req("DRAFT", sent))[1]                                                   # DRAFT with a sent record


def test_unsupported_claims_are_not_counted_and_block_h0():
    s = copy.deepcopy(REC)
    s["requests"][1]["state"] = "SENT"                                                                 # claimed, no evidence
    st = H.h0_status(s)
    assert st["requests_sent"] == [] and st["record_errors"] and st["states"]["R2-quote-pieeg"] == "DRAFT"
    for c in s["checklist"]:
        c["state"] = "CLOSED"
    assert not H.h0_status(s)["pass"]                                                                   # record errors block H0
    s["requests"][1]["state"] = "DRAFT"
    assert H.h0_status(s)["pass"]


def test_logic_analyser_cannot_close_before_test_points():
    s = copy.deepcopy(REC)
    for c in s["checklist"]:
        if c["id"] == "H0.logic_analyser":
            c["state"] = "CLOSED"
    st = H.h0_status(s)
    assert any("H0.logic_analyser closed while its prerequisite" in e for e in st["record_errors"])


def test_confirmed_cost_only_from_verified_written_quotes():
    s = copy.deepcopy(REC)
    s["quotes"] = [{"id": "Q-listing", "state": "VERIFIED", "written": False, "total_usd_incl_shipping_taxes": 500}]
    assert H.confirmed_cost(s)["confirmed"] is False
    s["quotes"] += [{"id": "Q-pieeg", "state": "REPLIED", "written": True, "total_usd_incl_shipping_taxes": 520}]
    assert H.confirmed_cost(s)["confirmed"] is False
    s["quotes"][1]["state"] = "VERIFIED"
    c = H.confirmed_cost(s)
    assert c["confirmed"] and c["total_usd"] == 520 and c["within_proposed_ceiling"] and "not an authorization" in c["note"]


def test_tool_records_owner_reported_events_and_refuses_evidence_in_the_repo(tmp_path, capsys):
    rec = tmp_path / "rec.json"
    rec.write_text(json.dumps(REC))
    inside = ROOT / "docs/m13/requests.md"
    with pytest.raises(SystemExit, match="outside the repository"):
        T.main(["record", "R2-quote-pieeg", "SENT", "--on", "2026-12-08", "--channel", "email", "--evidence-file", str(inside),
                "--record-file", str(rec)])
    with pytest.raises(SystemExit, match="evidence-file"):
        T.main(["record", "R2-quote-pieeg", "SENT", "--on", "2026-12-08", "--channel", "email", "--record-file", str(rec)])
    ev = tmp_path / "sent.txt"; ev.write_text("sent copy")
    T.main(["record", "R2-quote-pieeg", "SENT", "--on", "2026-12-08", "--channel", "email", "--evidence-file", str(ev),
            "--record-file", str(rec)])
    r = json.loads(rec.read_text())["requests"][1]
    assert r["state"] == "SENT" and r["sent"]["evidence"]["sha256"] == T.sha256_file(ev) and str(tmp_path) not in json.dumps(r)
    with pytest.raises(SystemExit, match="refused"):
        T.main(["record", "R2-quote-pieeg", "REPLIED", "--on", "2026-12-01", "--summary", "x", "--evidence-file", str(ev),
                "--record-file", str(rec)])
    assert json.loads(rec.read_text())["requests"][1]["state"] == "SENT"                              # refused entries are not written


def test_send_ready_texts_carry_the_m13_questions():
    t = (ROOT / "docs/m13/requests.md").read_text()
    assert "State of every request below: DRAFT" in t and "never marks a request as sent" in t
    for q in ("Clock topology", "CLKSEL", "CLK_EN", "START wiring", "Schematic", "Timing access", "Acquisition software",
              "Decode scale", "Protection and limitations", "no patient isolation", "Do not order a logic analyser"):
        assert q in t, q


def test_m14_outreach_package_keeps_the_questions_and_the_draft_rule():
    t = (ROOT / "docs/m14/outreach.md").read_text()
    assert "State of every request below: DRAFT" in t and "never marks a request as sent" in t
    for q in ("Clock topology", "CLKSEL", "CLK_EN", "START wiring", "Schematic", "Timing access", "Acquisition software",
              "Decode scale", "Protection and limitations", "no patient isolation", "Do not order a logic analyser",
              "not approved spending"):
        assert q in t, q
    rec = json.loads((ROOT / "research/m13/outreach_status.json").read_text())
    assert all(r["text"].startswith("docs/m14/outreach.md") and r["state"] == "DRAFT" for r in rec["requests"])
