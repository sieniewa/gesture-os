# M11 — B1 acquisition verification, phantom-bench readiness, activation safety

Directive: "M10 Review / M11 Authorization". **Nothing purchased, borrowed, quoted or worn. No vendor, laboratory or
reviewer contacted. No human testing. External commands disabled.**
Recommendation: `go-no-go.md` (E1a, body contact and external commands decided separately).
Handoff: `docs/handoffs/2026-12-04-M11-b1-bench-readiness.md`.

## Acceptance criteria (directive §8)

| # | criterion | status | document | code / data |
|---|---|---|---|---|
| 1 | B1-min package + verified quote | **PARTIAL.** Package itemized from supplier listings (USD 700–1,205 required); bench-only (B1-bench) and wear (B1-wear) configurations separated. **No quote**: requesting one is an owner action (PP1); board revision unconfirmed (PP2) | `b1-min-purchase-request.md` | `research/m11/b1min_package.json` |
| 2 | borrowing feasibility | **PARTIAL.** Routes L1–L4 assessed, request text ready. **BLOCKED** on the owner contacting laboratories (PP6) | `borrowing-feasibility.md` | – |
| 3 | hardware/firmware/software compatibility | **DOCUMENTED** from source and vendor docs (20 caveats, each linked to a bench test). Not measured | `compatibility.md` | `research/m11/pieeg_native_path.json` |
| 4 | reviewer + pathway | **PARTIAL.** Requirements, candidate categories, M11 checklist addendum S11.1–S11.6. **No reviewer identified** (owner action; no identity invented) | `safety-review-pathway.md` | `research/m11/safety_checklist_addendum.json`, `gesture_os/sensing/safety_gate.py` |
| 5 | phantom-bench protocol | **READY** (4 configurations, T1–T14, gates, stop rule); simulated self-test (R0) passes | `phantom-bench-protocol.md` | `research/m11/bench_matrix.json`, `bench/pieeg_capture/`, `gesture_os/rt/pieeg_import.py`, `tools/m11_bench_run.py`, `docs/reports/m11-bench-selftest.md` |
| 6 | hardware T1–T11 (T1–T14) results, if authorized | **BLOCKED: not authorized, no hardware.** No result exists. B1 stays CANDIDATE | – | – |
| 7 | activation safeguard comparison | **DONE in replay** (A–D, dev-frozen selection, held-out evaluation). Not E1 evidence; thresholds need E1b continuous recordings (protocol ready, BLOCKED on body contact) | `e1b-activation-protocol.md` | `gesture_os/rt/activation.py`, `interaction.py`, `tools/m11_activation_study.py`, `docs/reports/m11-activation-study.md` |
| 8 | calibrated unknown-gesture and rest rejection | **DONE in replay.** Out-of-fold thresholds realize roughly the nominal FRR; unknown gestures and held-out rest are **not solved** | `go-no-go.md` §3 | `gesture_os/sensing/rejection.py`, `rt/safeguards.py` (RestEnergyGate), `tools/m11_rejection_study.py`, `docs/reports/m11-rejection-study.md` |
| 9 | updated calibration feasibility | **DONE in replay.** Total time incl. prompts and processing; k = 1/2/3 × cal-only/weighted; quality estimation uninformative. **P2 NOT DEMONSTRATED** | `go-no-go.md` §3 | `gesture_os/sensing/calibration.py`, `tools/m11_calibration_feasibility.py`, `docs/reports/m11-calibration-feasibility.md` |
| 10 | PiEEG licence audit | **DONE** (engineering audit, not legal advice): pieeg-core AGPL-3.0-or-later; SDK repo without a licence | `pieeg-license-audit.md` | `research/m11/software_licenses.json` |
| 11 | Python/browser tests + actual CI status | see the handoff (results as run) | handoff | `python/tests/test_m11_*.py` |
| 12 | go/no-go: E1a and, separately, body contact | E1a: **GO on readiness, BLOCKED on procurement.** Body contact: **NO-GO.** External commands: **NO-GO** | `go-no-go.md` | – |

Also in M11:
- statistical plan revision 2 (§6, two-sided 95 % APPROVED): `e1-statistics-r2.md`, `research/m11/e1_statistical_plan.json`,
  `gesture_os/sensing/gates_v2.py`;
- REF/BIAS placement left UNDECIDED (candidates only, decided by the reviewer, S11.4): `spec/emg_layouts/*.json`.
