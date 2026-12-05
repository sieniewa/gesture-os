# M13: owner-mediated outreach and bench readiness (index)

**Directive:** "Gesture OS — M12 Review / M13 Authorization".

- M12 is accepted as software, instrumentation and acquisition preparation.
- M13 priority: complete owner-mediated outreach and obtain real bench acquisition evidence.

**Status 2026-12-05:**

- Outreach is not yet sent (all DRAFT); no equipment exists; nothing was measured.
- M13 is **not** physical validation. Work was limited to what directly unblocks H0/H1 (directive §7) plus the approved
  interaction and statistics decisions.

| topic | document | code / data |
|---|---|---|
| Send-ready requests R1–R4 (loan, PiEEG quote with revision / clock topology / test points, other components, reviewer) and how to record outreach | `requests.md` | `research/m13/outreach_status.json`, `python/tools/m13_outreach.py` |
| Outreach states DRAFT → SENT → REPLIED → VERIFIED with evidence; confirmed cost only from verified quotes | `go-no-go.md` | `hgates.validate_outreach`, `hgates.confirmed_cost`, `hgates.h0_status` |
| H0–H4 go/no-go and the 10 deliverables | `go-no-go.md` | `hgates.sequence_status` |
| C1 bounded discrete steps (safety specification) | `c1-bounded-interaction.md` | `gesture_os/rt/bounded.py`, `ActionDispatcher(require_bounded=True)` |
| Per-restart inter-chip correction (research evaluator, optional, not hardware evidence) | `per-restart-correction.md` | `sync.per_restart_assessment` |
| E1 statistics revision 5 and DRAFT pre-registration protocols (U1, A1, P2) | `protocols.md` | `research/m13/e1_statistical_plan.json`, `gates_v2` (report `@6`) |

```bash
cd python
python tools/m13_outreach.py status                    # request states, open H0 items, confirmed cost
python tools/m13_outreach.py hash <saved copy>         # SHA-256 of evidence kept OUTSIDE the repository
python tools/m13_outreach.py record R1-loan SENT --on 2026-12-08 --channel email --by owner --evidence-file <path>
```
