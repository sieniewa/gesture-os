# M10 — acquisition verification, safety-review preparation, E1a readiness

Directive: "M9 Review / M10 Authorization". **Nothing purchased, borrowed or worn; no vendor contacted; no human testing.**
Recommendation: `go-no-go.md`. Handoff: `docs/handoffs/2026-12-04-M10-acquisition-verification.md`.

| # | required output | document | code / data |
|---|---|---|---|
| 1 | verified 12/16-ch acquisition-link options | `transport-capability.md` | `research/m10/transport_options.json`, `gesture_os/sensing/transport.py`, `tools/m10_transport.py` |
| 2 | vendor specifications and quotations | `transport-capability.md` (specs with sources), `vendor-rfq.md` (RFQ texts; quotations not yet requested) | – |
| 3 | purchase-cost comparison and budget alternatives | `cost-comparison.md` | `research/m10/e1a_costs.json`, `tools/m10_costs.py` |
| 4 | qualified reviewer requirements and safety checklist | `safety-review-package.md` | `research/m10/safety_checklist.json`, `gesture_os/sensing/safety_gate.py` (software wear gate) |
| 5 | pre-wear electrical verification plan | `pre-wear-verification.md` | – |
| 6 | monopolar reference and electrode-layout specification | `electrode-layout-spec.md` | `spec/emg_layouts/*.json`, `gesture_os/rt/layout.py`, recorder `emg-session@2` |
| 7 | E1a test-signal and bench protocol | `e1a-bench-protocol.md` | `research/m10/bench_gates.json`, `gesture_os/rt/bench.py`, `tools/m10_bench_analysis.py`, `docs/reports/m10-bench-synthetic.md` |
| 8 | re-donning and adaptive-calibration experiments | `calibration-experiments.md` | `gesture_os/sensing/calibration.py`, `tools/m10_calibration_study.py`, `docs/reports/m10-calibration-study.md` |
| 9 | E1 statistical acceptance evaluator with explicit assumptions | `e1-statistical-evaluation.md` | `research/m10/e1_statistical_plan.json`, `gesture_os/sensing/gates_v2.py` |
| 10 | revised interaction safeguards | `interaction-safeguards.md` | `gesture_os/rt/safeguards.py`, `interaction.py`, `actions.py`, `tools/m10_interaction_replay.py`, `docs/reports/m10-interaction-replay.md` |
| 11 | go/no-go recommendation | `go-no-go.md` | – |
| 12 | tests, documentation, CI, handoff | this index; handoff | `python/tests/test_m10_*.py` |
| – | data/privacy prerequisites before E1c (directive §7) | `data-privacy-e1c.md` | recorder participant/ethics checks, data manifests |
