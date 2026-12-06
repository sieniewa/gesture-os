# Next physical milestone: G1 bench evidence (M14 physical part: H0 → H1)

**Status 2026-12-06:**

- **Not started.** Nothing sent, purchased, borrowed or measured.
- No independent review, no human sEMG recordings.
- External action dispatch disabled.
- The software and documents for it are ready. What remains is owner action, then real equipment.

## Goal

A real acquisition configuration classified **VERIFIED or failed**, with raw evidence:

- 12/16 channels × 1/2 kHz;
- timing, synchronization, continuity, noise, gain, dropouts and drift measured on the bench with phantoms;
- compared with the registered bench gates.

No body contact.

## Sequence and blockers

| step | what | blocker today | who | evidence that closes it |
|---|---|---|---|---|
| 1 | Send R1–R4 (`outreach.md`) | not sent | owner | SENT entries with evidence (`tools/m13_outreach.py`) |
| 2 | R2 answers: revision, clock topology, START wiring, test points, software, limits | no reply | PiEEG | REPLIED → VERIFIED entry; H0.revision, H0.clock_topology, H0.test_points closed |
| 3 | Loan answers (R1); borrowing preferred over buying | no reply | labs | REPLIED entries; `loans` record |
| 4 | Written itemized quotes incl. shipping and taxes (R2, R3) | none | suppliers | VERIFIED quotes → `confirmed_cost` |
| 5 | Logic analyser chosen against the requirements, **only if** test points are accessible | depends on step 2 | owner + engineering | H0.logic_analyser closed |
| 6 | Owner cost review against the planning figure (USD 1,600, not approved spending) | depends on step 4 | owner | H0.owner_cost_review |
| 7 | **Separate acquisition authorization** | not given | owner | `acquisition_authorization {by, date, ref}` |
| 8 | Bench: LA0, then T1–T14 at 12/16 ch × 1/2 kHz; timing steps 1–8 (per-restart criteria if COMMON_CLOCK_PHASE_VARIES); 30-min continuity; raw data kept outside the repo | depends on step 7 | owner (hands) + engineering (analysis) | H1 record: all gates, timing, scope label FULL_12CH/16CH, raw logs kept |
| 9 | Classify the configuration VERIFIED or failed. On failure: fallback F3 (single chip, REDUCED_SCOPE_8CH, never counts as 12/16) or F4 (borrowed research system) | – | engineering | go/no-go update |

**After H1, still before any body contact (H2):**

- a qualified independent reviewer for the exact configuration, with PiEEG-16 isolation assessed (S12.1);
- REF/BIAS and current paths reviewed;
- pre-wear verification;
- a human-signed approval record;
- the owner's separate body-contact authorization.

**The phantom bench is not sufficient.**

## Tools ready for step 8 (not evidence by themselves)

```bash
cd python
python tools/m11_bench_run.py plan                 # bench matrix plan (T1–T14, 4 configurations)
python tools/m11_bench_run.py import ...           # native PiEEG capture -> emg-session@2 (outside the repo)
python tools/m11_bench_run.py import-csv ...       # stock pieeg-server CSV -> emg-session@2 (no sequence numbers)
python tools/m11_bench_run.py analyze              # bench gates
python tools/m12_timing_sequence.py run --manifest runs.json   # timing steps 1–8 on logic-analyser captures
```

`sync.per_restart_assessment` (M13) evaluates the per-restart criteria if the clocks are shared but the phase varies.

## What does not count

- simulated or self-test runs (R0);
- passing unit tests or CI;
- replay studies;
- vendor claims not confirmed in writing (VERIFIED) or by measurement.
