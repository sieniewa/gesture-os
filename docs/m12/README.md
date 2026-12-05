# M12: physical acquisition preparation (index)

**Directive:** "Gesture OS — M11b Review / M12 Authorization".

- M11b is accepted.
- M12 authorizes:
  - acquisition preparation;
  - hardware timing verification when equipment becomes available;
  - receiver-independent safety research;
  - improved activation and release experiments.
- Not authorized: purchases, body-contact recordings, live external actions, relaxing any safety requirement.

**Status 2026-12-05:**

- No equipment exists or was used, and nothing was sent to anyone.
- All results are software, simulation (R0) or a re-reading of stored replay outputs.

| topic | document | code / data |
|---|---|---|
| H0 procurement, loan, reviewer status (drafts vs sent), budget, alternatives | `procurement-status.md`, `requests.md` | `research/m12/h0_procurement_status.json`, `gesture_os/sensing/hgates.py` |
| Gate sequence H0–H4 | `go-no-go.md` | `research/m12/hardware_gates.json`, `hgates.sequence_status` |
| Inter-chip timing: sync architecture, 8-step sequence, fallbacks F1–F5, channel-scope labels | `timing-sync.md` | `gesture_os/rt/sync.py`, `research/m12/timing_sequence.json`, `python/tools/m12_timing_sequence.py` |
| Logic-analyser resolvability (DRDY, START, CS, SPI) and LA0 acceptance test | `docs/reports/m12-logic-analyser-requirements.md` | `sync.analyser_requirements`, `sync.la0_acceptance` |
| Safety addendum S12.1–S12.4 (patient isolation assessed independently) | `go-no-go.md` §3 | `research/m12/safety_checklist_addendum.json` |
| E1 statistics revision 4 (A1 pooled, P2 claim types, A6 strict, U1 screening, PS1) | `e1-statistics-r4.md` | `research/m12/e1_statistical_plan.json`, `gesture_os/sensing/gates_v2.py` |
| Session-separability gate, release / premature stops, unknown trade-off, clutch redesign (PROPOSED) | `release-and-unknown.md` | `InteractionConfig.require_release_detector`, `python/tools/m12_stored_evaluation.py` |
| Reports | `docs/reports/m12-timing-sequence-selftest.md`, `m12-logic-analyser-requirements.md`, `m12-stored-results-vs-r4.md` | `web/samples/m12_*.json` |

```bash
cd python
python tools/m12_timing_sequence.py selftest       # 5 simulated timing scenarios (R0)
python tools/m12_timing_sequence.py requirements   # logic-analyser requirements + idealised decode sweep
python tools/m12_timing_sequence.py run --manifest runs.json   # real captures, once equipment exists
python tools/m12_stored_evaluation.py              # stored M11b outputs vs revision-4 gates (no new study)
```
