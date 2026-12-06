# M14: strategic vision and physical execution (index)

**Directive:** "Gesture OS — Strategic Vision & M14 Engineering Directive".

- Priorities: P0 real-world execution, P1 architecture, P2 product discovery, P3 research planning.
- Engineering prepares; the owner acts. Engineering never contacts anyone.

**Status 2026-12-06:**

- No hardware purchased or borrowed. No written vendor quotations. No physical acquisition measurements.
- No independent electrical-safety review. No human sEMG recordings.
- External action dispatch disabled; default-deny unchanged.
- Outreach R1–R4: all **DRAFT** (`research/m13/outreach_status.json`).
- The documents and the small code change below are **not physical progress**. Passing tests are not physical progress.

| topic | document | code / data |
|---|---|---|
| Product vision, principles, smallest V1 (hypothesis) | `vision.md` | – |
| Architecture audit and minimal interface changes (ADR-001): six layers mapped to existing code; interaction layer kept sensor-agnostic; deferred gaps Q1/S1/S2/P1/M1 | `adr-001-platform-interfaces.md` | `rt/decision.py`, `rt/e1b_gate.py`, `tests/test_m14_layering.py` |
| Product generations G0–G5 with measurable exit criteria (no dates) | `generations.md` | `ROADMAP.md` (generations section) |
| Send-ready outreach R1–R4, recipients and channels, owner checklist | `outreach.md` | `research/m13/outreach_status.json`, `tools/m13_outreach.py` |
| Next physical milestone (H0 → H1) and its blockers | `physical-milestone.md` | `tools/m11_bench_run.py`, `tools/m12_timing_sequence.py` |
| Research directions RD1–RD5 (the directive's R1–R5) | `research-program.md` | – |
| Product experiments: semantic operations, Workflows A/B/C, sensor-free pilot (specifications only) | `product-experiments.md` | – |
| Initial business strategy (validated / hypothesis / speculative) | `business-strategy.md` | – |
| Prioritized decisions and biggest risks | `decisions-and-risks.md` | – |

**Naming:** research directions are **RD1–RD5**, because R1–R4 are the outreach requests and R0/R1/R2 are evidence levels.

```bash
cd python
python tools/m13_outreach.py status                    # request states, open H0 items, confirmed cost
python -m pytest -q tests/test_m14_layering.py         # interaction layer must not import sensor-specific modules
```
