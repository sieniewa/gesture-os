# M9 — sEMG + IMU research-rig design and procurement readiness (index)

**Nothing has been purchased. GOS-Hand-1 is unchanged (model 0.5.0).** sEMG is not declared the winner for continuous 20-DOF
tracking. Active acoustic sensing remains the fallback; a ring remains conditional.

| # | deliverable | where |
|---|---|---|
| 1 | E1 hardware and acquisition requirements | `hardware-requirements.md` |
| 2 | Candidate research-rig designs (A off-the-shelf research system, B open ADS1299 board, C custom) | `rig-designs.md` |
| 3 | Safety and power architecture | `safety-power.md` |
| 4 | Proposed component list and cost bands (not purchased) | `bom.md` (generated from `research/m9/bom.json` by `tools/m9_bom.py`) |
| 5 | Data acquisition and synchronisation specification | `acquisition-sync-spec.md` (implemented in `gesture_os/rt/recorder.py`, `streams.py`) |
| 6 | E1a/E1b/E1c protocols | `e1-protocols.md` |
| 7 | Real-time software architecture | `realtime-architecture.md` (code: `gesture_os/rt/`, `tools/m9_live_view.py`, `tools/m9_rt_replay.py`) |
| 8 | Benchmark audit and dataset provenance | `docs/reports/m9-grabmyo-audit.md`, `spec/data_manifests/`, `gesture_os/data_provenance.py` |
| 9 | Test and acceptance-gate specification | `acceptance-gates.md`, `research/m9/acceptance_gates.json`, `gesture_os/sensing/gates.py` |
| 10 | Risks, alternatives, decision needed | `risks-decision.md` |

Handoff: `docs/handoffs/2026-12-03-M9-semg-rig-design.md`.
