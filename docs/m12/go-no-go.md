# M12 go/no-go: hardware gates H0–H4, E1a and E1b

**Status: recommendation to the project owner and the architect.**

- Nothing has been purchased, borrowed, quoted or worn.
- No supplier, laboratory or reviewer has been contacted. All four requests are DRAFT.
- No person was tested, and **no physical equipment has been used**. Every result in M12 is software, simulation (R0) or a
  re-reading of stored replay outputs (R1 at best).
- A "GO" is a request for an owner decision, not an authorization.

Not authorized (directive M12): purchases, body-contact recordings, live external actions, or any relaxation of the approved
safety requirements. GOS-Hand-1 is unchanged. sEMG is not promoted as the final modality.

## Summary

| gate | verdict now | what blocks it | who unblocks it |
|---|---|---|---|
| **H0** procurement readiness | **OPEN** | loan answer; written itemized quotes incl. shipping and taxes; exact PiEEG-16 revision in writing; owner cost review against 1,600 USD; candidate independent electrical-safety reviewer; logic analyser chosen against the requirements (none selected) | owner |
| **H1** phantom bench (E1a bench part) | **BLOCKED** | H0; a separate owner acquisition authorization; equipment; T1–T14 at 12/16 ch × 1/2 kHz; timing steps 1–8 incl. LA0 | owner, then bench |
| **H2** electrical safety | **BLOCKED** | H1 at the configuration to be worn; independent reviewer sign-off on M10 + M11 + M12 checklists incl. **S12.1** (independent assessment of PiEEG-16's missing patient isolation); V0–V9; REF/BIAS decided by the reviewer; owner body-contact authorization | reviewer, then owner |
| **H3** human E1a | **NO-GO** | H2; commands disabled | – |
| **H4** E1b shadow | **NO-GO** | H3; observation plan (statistics revision 4) registered before data; default-deny; dispatcher disabled or dry_run | – |
| **External actions** | **NO-GO** | a further reviewed gate (`safeguards.e1b_permitted`) outside H0–H4; U1 not passed (replay: no system); A6 not demonstrated; premature stops 8–47/min in replay | not reachable in M12 |

Evaluator: `gesture_os.sensing.hgates.sequence_status`. Today: first blocker H0, `external_actions.permitted = false`.
`safety_gate.wear_permitted = false`, `safeguards.e1b_permitted = false`, and the dispatcher stays `disabled`.

## 1. H0 → H1: what must happen before any measurement

1. **Owner sends** R1–R4 (`requests.md`) and records `sent_on` and `channel` (`research/m12/h0_procurement_status.json`).
2. **Before payment:**
   - written itemized quotes;
   - the exact revision confirmed;
   - the loan answered;
   - the substitution checklist filled;
   - a reviewer pathway identified;
   - an analyser that meets `docs/reports/m12-logic-analyser-requirements.md`.
3. **Separate owner acquisition authorization.** A passing H0 is not one, and neither is a purchase.

## 2. H1: phantom bench, including timing

- **Bench matrix:** T1–T14 (`research/m11/bench_matrix.json`) at 12 and 16 channels × 1 and 2 kHz. Raw logs and raw timing
  are kept.
- **Timing sequence:** steps 1–8 (`research/m12/timing_sequence.json`, `docs/m12/timing-sync.md`).
  1. **Clock relation.**
  2. **START/DRDY relation.**
  3. **Conversion vs readout,** measured independently.
  4. **Fixed skew.**
  5. **Stability** across rates and restarts.
  6. **Documented correction**, with raw timing kept. Correction is permitted only when the sync verdict is SYNCHRONIZED and
     LA0 passed.
  7. **Corrected residual** p99 ≤ 50 µs.
  8. **Sustained recording,** drops and drift.
- **What the PiEEG-16 source shows** (pieeg-core 0ff3003): CLK_EN = 0 on both chips, and the chips are started by separate
  START opcodes. If the clocks are shared (undocumented), the inter-chip phase is expected to change at every restart, so a
  constant correction may be invalid. Only the bench decides. Sequential SPI readout does not imply sequential ADC
  acquisition, and vice versa.
- **Channel scope:**
  - FULL_16CH or FULL_12CH counts towards the requirement.
  - REDUCED_SCOPE_8CH (fallback F3) never counts towards the 12/16-channel requirement.
- **Fallbacks if B1 timing fails:**
  - F2: hardware clock/START sync, only if documented and reviewer-approved; no board modification is authorized.
  - F3: single chip, reduced scope.
  - F4: borrowed research system. This is the preferred alternative if B1 fails.
  - F5: 2 × HackEEG, not approved without its own sync proof.

## 3. H2: electrical safety

- Passing data-acquisition tests is not human-use approval. The wear gate never reads bench results (tested).
- New addendum S12.1–S12.4 (`research/m12/safety_checklist_addendum.json`):
  - S12.1: independent patient-isolation assessment;
  - S12.2: instruments and USB disconnected when worn;
  - S12.3: worn configuration = bench configuration, including the scope label;
  - S12.4: the sign-off states that acquisition tests are not human-use approval.
- Engineering never fabricates, pre-fills or simulates a sign-off.

## 4. H3 / H4: human E1a and E1b shadow (after H2 only)

- **Statistics revision 4** (`e1-statistics-r4.md`):
  - A1: pooled claim under registered posture-balanced sampling; frozen secondary flags (REVIEW < 99 %, SEVERE < 95 %).
  - P2: registered claim type; the 90 % target is unchanged; 231 trials per participant are planned.
  - A6: strict census.
  - U1: screening, one-sided, not sufficient for external actions.
  - PS1: provisional levels 3 / 1 / 0.1 per engaged minute.
- **Interaction:**
  - the session-separability gate (`require_release_detector = True`);
  - default-deny after every calibration;
  - dispatcher disabled or dry_run.
- **Continuous control:** PROPOSED redesign C1 (discrete bounded steps) as the E1b default for continuous tasks. C0
  hold-to-move is allowed only in separable sessions, and only if E1a shows PS1 ≤ 3/min by the upper bound
  (`release-and-unknown.md` §4).
- **Instrumentation:** the six release events, and an independent physical release reference where the reviewer permits it.

## 5. External actions: conditions (none met)

| condition | evidence | status |
|---|---|---|
| U1 screening ≤ 1 % per armed unknown episode (one-sided 95 %) with A1 ≥ 95 % | stored replay: no system passes; lowest upper bound 0.27 at 3 % intended success (`docs/reports/m12-stored-results-vs-r4.md`) | **FAIL** |
| governing ≤ 1 unintended action per 8 h | best confirmed system 3.8 potential actions/h (≈ 30×) in replay | **FAIL** |
| A6 strict census on the receiver | not measurable in shadow mode; replay 1 → 3 alone exceeds 100 ms in every arm | **NOT DEMONSTRATED** |
| PS1 ≤ 1 per engaged minute (E1b readiness) | replay lowest upper bound 13.0/min | **FAIL** |
| P2 ≥ 90 % after re-donning (lower bound) | no participant-session in M11b | **NOT DEMONSTRATED** |
| a further reviewed gate record | none | **absent** |
