# M13 go/no-go: H0–H4 after owner-mediated outreach

**Status 2026-12-05:**

- **No outreach has occurred.** R1–R4 are DRAFT: engineering cannot send email, and the owner has not recorded any sending.
- Nothing has been purchased, borrowed or quoted, and nothing has been worn.
- **No physical equipment exists or was measured.**
- M13 is therefore **not** physical validation. Everything below is software, specification or R0 checks.

Restrictions in force:

- no purchases without explicit owner approval;
- no body contact without an independent safety decision;
- no enabled external actions;
- no promotion of sEMG as the final Full tracking modality.

GOS-Hand-1 is unchanged. USD 1,600 including shipping and taxes is a **proposed spending ceiling, not authorized
expenditure**.

## Summary

| gate | verdict | what blocks it | who unblocks it |
|---|---|---|---|
| **H0** procurement readiness | **OPEN** (9 of 10 checklist items open) | R1–R4 not sent. Missing: loan answer; written itemized quotes with shipping and taxes; exact revision in writing; **clock topology** (oscillator, CLK pins, CLKSEL, CLK_EN, START wiring); **accessible test points** (DRDY, CS, START, SCLK) confirmed; substitution check; reviewer pathway; logic analyser chosen against the requirements (depends on the test points); owner cost review | owner sends R1–R4 and records SENT / REPLIED / VERIFIED |
| **H1** phantom bench | **BLOCKED** | H0; a separate owner acquisition authorization; equipment; LA0; T1–T14 at 12/16 ch × 1/2 kHz; timing steps 1–8; raw data kept; the configuration classified VERIFIED or failed | owner, then bench |
| **H2** electrical safety | **BLOCKED** | H1 at the worn configuration; a qualified reviewer for that exact configuration; PiEEG-16 isolation assessed (S12.1); REF/BIAS and current paths reviewed; pre-wear verification; documented authorization; separate owner approval. Passing the phantom bench is not sufficient | reviewer, then owner |
| **H3** human E1a | **NO-GO** | H2; commands disabled | – |
| **H4** E1b shadow | **NO-GO** | H3; observation plan (statistics revision 5) registered before data; default-deny; dispatcher disabled or dry_run | – |
| **External actions** | **NO-GO** | a separately reviewed E1b gate (`safeguards.e1b_permitted`). C1 being bounded does not change this | not reachable in M13 |

`hgates.sequence_status({"h0": load(OUTREACH_STATUS)})` gives first blocker = H0 and `external_actions.permitted = false`.
`safety_gate.wear_permitted = false`, `safeguards.e1b_permitted = false`, and the dispatcher stays `disabled`.

## The 10 M13 deliverables

| # | deliverable | status | evidence |
|---|---|---|---|
| 1 | actual outreach and reply status | **all DRAFT; nothing sent, no replies** | `research/m13/outreach_status.json`; `python tools/m13_outreach.py status` |
| 2 | confirmed purchase/loan options and final cost | **none**: no quote, no loan, `confirmed_cost.confirmed = false` | same record (`quotes: []`, `loans: []`) |
| 3 | hardware revision and clock topology | **not clarified**. Public sources were re-checked and are unchanged; the answer must come from R2 or the bench | `public_source_checks` in the record |
| 4 | reviewer availability | **unknown** (R4 not sent) | R4 DRAFT |
| 5 | physical T1–T14 | **not performed**: no equipment | – |
| 6 | updated H0–H4 go/no-go | this document | `hgates.sequence_status` |
| 7 | C1 bounded-interaction safety specification | **done** (software, R0 tests) | `c1-bounded-interaction.md`, `rt/bounded.py` |
| 8 | per-restart correction study (optional) | **evaluator ready; no data**. Separate from hardware evidence | `per-restart-correction.md`, `sync.per_restart_assessment` |
| 9 | pre-registered U1, A1, P2 protocols | **DRAFT protocols + statistics revision 5**; the owner registers | `protocols.md`, `research/m13/e1_statistical_plan.json` |
| 10 | tests, CI, reproducibility | see the handoff | `docs/handoffs/2026-12-05-M13-bench-outreach.md` |

## What changes the verdict next

1. **Owner sends R1–R4** (`requests.md`) or authorizes sending, then records each step:
   - `python tools/m13_outreach.py record R2-quote-pieeg SENT --on YYYY-MM-DD --channel email --by owner --evidence-file <copy kept outside the repo>`
   - Recording SENT requires evidence: the SHA-256 of a saved copy (kept outside the repository), or the owner's dated
     statement.
   - REPLIED and VERIFIED follow the same way. A quote counts towards cost only when VERIFIED.
2. **R2 answers on clock topology and test points** decide:
   - whether a logic analyser is useful at all (no test-point access means no analyser purchase);
   - which sync path applies: SYNCHRONIZED → constant skew; COMMON_CLOCK_PHASE_VARIES → per-restart research;
     SEPARATE_CLOCKS → fallback F3 or F4.
3. **Owner cost review** against the itemized, verified total, then a **separate acquisition authorization**. Only then H1.

## Interaction and statistics decisions implemented (software only)

- **C1** bounded discrete steps: the default E1b research strategy (APPROVED). See `c1-bounded-interaction.md`.
- **C0, C2–C4** status as in the directive:
  - C0: not enabled.
  - C2: investigation only.
  - C3: only after renewed activation; C1 never resumes automatically.
  - C4: optional research.
- **Per-restart correction:** research authorized; the evaluator only proposes and never applies.
- **Statistics revision 5:**
  - U1: three families, cluster-aware, background exposure, frequency sensitivity, co-primary intended success.
  - P2: population-pooled primary with the full report.
  - A1: equal thirds.
  - Revision 4 is unchanged.
