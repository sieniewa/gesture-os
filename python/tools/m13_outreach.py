"""M13 H0 outreach record: show status, hash an evidence file, record an owner-reported transition.

The engineering side cannot send messages and never invents a transition. `record` is run only to write down what the
OWNER reports (or provides evidence for); it validates the entry (gesture_os.sensing.hgates.validate_outreach) and refuses
evidence files inside the repository, so sent copies, replies and third-party addresses are never committed.

    python tools/m13_outreach.py status
    python tools/m13_outreach.py hash /path/outside/repo/sent-R2.pdf
    python tools/m13_outreach.py record R2-quote-pieeg SENT --on 2026-12-08 --channel email --by owner \\
        --evidence-file /path/outside/repo/sent-R2.pdf --ref "owner mail archive"
    python tools/m13_outreach.py record R2-quote-pieeg SENT --on 2026-12-08 --channel email --by owner \\
        --statement-on 2026-12-08 --ref "owner statement in the Claude Code session"      # weak evidence, labelled
    python tools/m13_outreach.py record R2-quote-pieeg REPLIED --on 2026-12-10 --summary "revision V1.1; ..." --evidence-file ...
    python tools/m13_outreach.py record R2-quote-pieeg VERIFIED --on 2026-12-11 --by owner --items "Q1 revision" "Q2 clock"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from gesture_os.sensing import hgates as H  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def evidence(a) -> dict:
    if a.evidence_file:
        f = Path(a.evidence_file).resolve()
        if ROOT in f.parents:
            raise SystemExit("evidence files stay with the owner, outside the repository (third-party data is never committed)")
        return {"kind": "saved_copy_sha256", "ref": a.ref or f.name, "sha256": sha256_file(f)}
    if a.statement_on:
        return {"kind": "owner_statement", "statement_on": a.statement_on, "ref": a.ref or "owner statement"}
    raise SystemExit("give --evidence-file (preferred) or --statement-on with --ref")


def record(rec: dict, a) -> dict:
    r = next((x for x in rec["requests"] if x["id"] == a.request), None)
    if r is None:
        raise SystemExit(f"unknown request {a.request}")
    new = json.loads(json.dumps(r))
    if a.state == "SENT":
        new["sent"] = {"on": a.on, "channel": a.channel, "by": a.by, "evidence": evidence(a)}
        if a.authorization_ref:
            new["sent"]["authorization_ref"] = a.authorization_ref
    elif a.state == "REPLIED":
        new["reply"] = {"on": a.on, "summary": a.summary, "evidence": evidence(a)}
    elif a.state == "VERIFIED":
        new["verified"] = {"on": a.on, "by": a.by, "items": a.items}
    new["state"] = a.state
    st, errs = H.validate_outreach(new)
    if errs or st != a.state:
        raise SystemExit("refused: " + "; ".join(errs or [f"evidence supports only {st}"]))
    r.clear(); r.update(new)
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    h = sub.add_parser("hash"); h.add_argument("file")
    r = sub.add_parser("record")
    r.add_argument("request"); r.add_argument("state", choices=["SENT", "REPLIED", "VERIFIED"])
    r.add_argument("--on", required=True); r.add_argument("--channel"); r.add_argument("--by", default="owner")
    r.add_argument("--authorization-ref"); r.add_argument("--summary"); r.add_argument("--items", nargs="+")
    r.add_argument("--evidence-file"); r.add_argument("--statement-on"); r.add_argument("--ref")
    r.add_argument("--record-file", default=str(H.OUTREACH_STATUS))
    a = ap.parse_args(argv)
    if a.cmd == "hash":
        print(sha256_file(Path(a.file)))
        return
    path = Path(getattr(a, "record_file", H.OUTREACH_STATUS))
    rec = json.loads(path.read_text())
    if a.cmd == "record":
        rec = record(rec, a)
        path.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    st = H.h0_status(rec)
    for req in rec["requests"]:
        print(f"{req['id']:16s} {st['states'][req['id']]:9s} {req['recipient_role']}")
    print("open checklist items:", ", ".join(st["open"]) or "none")
    print("record errors:", st["record_errors"] or "none")
    print("confirmed cost:", st["confirmed_cost"])


if __name__ == "__main__":
    main()
