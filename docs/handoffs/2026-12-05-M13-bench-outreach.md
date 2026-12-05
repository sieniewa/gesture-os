# Engineering handoff — M13: owner-mediated outreach and bench readiness (2026-12-05)

**Scope of this milestone:**

- **Branch:** `m13-bench-outreach`, stacked on `m12-acquisition-prep` (PR sieniewa/gesture-os#17).
- **Nothing happened physically.**
  - **No outreach was sent:** engineering has no email capability, and the owner has not recorded any sending. R1–R4 are
    DRAFT.
  - Nothing purchased, borrowed or quoted; no equipment; nothing measured or worn.
  - **M13 is not physical validation.**
- **Unchanged:** the dispatcher stays disabled; executed external actions = 0; canonical GOS-Hand-1 unchanged; sEMG is not
  promoted. USD 1,600 including shipping and taxes is a proposed ceiling, not authorized expenditure.
- **Evidence level:** every new result is software, specification or an R0 check on synthetic logs or generated edges.
- **Scope (§7):** only work that unblocks H0/H1 plus the approved interaction and statistics decisions. No new GRABMyo study
  and no new simulated bench results.
- **Index:** `docs/m13/README.md`.

## Directive §8 deliverables

### 1. Actual outreach and reply status, with evidence

| request | recipient role | state | evidence |
|---|---|---|---|
| R1-loan | university laboratory (EMG / biomedical engineering / neuroscience) | **DRAFT** | none |
| R2-quote-pieeg | PiEEG supplier (official contact or authorised distributor) | **DRAFT** | none |
| R3-quote-other | suppliers of the remaining required items | **DRAFT** | none |
| R4-reviewer | qualified independent electrical-safety reviewer | **DRAFT** | none |

**How states are recorded** (`research/m13/outreach_status.json`, schema `h0-procurement-status@2`; `hgates.validate_outreach`):

- The states are DRAFT → SENT → REPLIED → VERIFIED.
- Each state needs evidence:
  - a saved copy's SHA-256, with the file kept **outside** the repository (the tool refuses repo paths); or
  - a dated owner statement (weak evidence).
- A claimed state without evidence is reported as an error and is not counted.

`python tools/m13_outreach.py status` → all DRAFT; record errors: none.

### 2. Confirmed purchase or loan options and final cost

- **None.** `quotes: []`, `loans: []`.
- `confirmed_cost` → `{confirmed: false, why: "no verified written quote"}`.
- A cost is confirmed only from VERIFIED itemized quotes, and even then it is not an authorization to pay.

### 3. Hardware revision and clock topology

**Not clarified.** The public sources were re-checked (`git ls-remote` HEADs in `public_source_checks`) and are unchanged since
M12: CLK_EN = 0 on both chips, separate START opcodes, clock sharing undocumented.

R2 now asks nine questions:

1. revision;
2. clock topology: oscillator, CLK pins, CLKSEL, CLK_EN;
3. START wiring;
4. schematic;
5. timing test-point access;
6. acquisition software;
7. decode scale;
8. protection limitations;
9. licence.

New H0 checklist items:

- `H0.clock_topology`;
- `H0.test_points`;
- `H0.logic_analyser` now depends on the test points, so no analyser is bought before access is confirmed.

### 4. Reviewer availability

**Unknown.** R4 has not been sent.

### 5. Physical T1–T14

**Not performed.** There is no equipment.

### 6. Updated H0–H4 go/no-go

`docs/m13/go-no-go.md`. `hgates.sequence_status({"h0": load(OUTREACH_STATUS)})`:

| gate | verdict | first reasons |
|---|---|---|
| H0 | **OPEN** | 9 items open: loan, quotes, revision, clock_topology, test_points, substitution, reviewer_pathway, logic_analyser, owner_cost_review |
| H1 | **BLOCKED** | H0; no separate acquisition authorization; no bench result |
| H2 | **BLOCKED** | H1; no sign-off (`wear_permitted = false`) |
| H3 / H4 | **NO-GO** | H2; plan not registered |
| External actions | **NO-GO** | needs a separately reviewed E1b gate; C1 changes nothing |

### 7. C1 bounded-interaction safety specification

`docs/m13/c1-bounded-interaction.md`, `gesture_os/rt/bounded.py`.

**Requirements and enforcement:**

| requirement | enforcement |
|---|---|
| one bounded action per confirmed activation | one-shot, plus a guard that refuses a second action even if the manager is misconfigured |
| explicit allowlist | `C1_ALLOWED`: scroll ≤ 5 lines, slide 1, volume 1 step, `pointer_step` ≤ 50 px in one direction (PROPOSED caps). Toggles, notifications and continuous `pointer_move` are excluded |
| rate limits and automatic disarm | ≥ 1 s between steps, ≤ 12 per rolling minute (PROPOSED). A violation is refused and disarms |
| no repeated generation | no clutch exists; a quiet period comes before each activation; `post_activation_quiet`; holding a gesture never repeats it |
| cancellation before execution | release confirmation; a hold > 1.5 s cancels; operator `cancel()` |
| default-deny | a rejected window cancels the pending step; no decision for > 0.25 s means `force_disarm` (also via `tick()`); arm timeout |
| logging | activation, pending, rejection, cancellation, refusal, default_deny, signal_loss, step and disarm (with reason), all with device times |

**Defence in depth:** `ActionDispatcher(require_bounded=True)` re-checks the name, unit and cap. It refuses continuous starts.
`"enabled"` still raises without a reviewed E1b gate.

**Directive status of the other strategies:**

- C0: not enabled; the separability gate stays in force.
- C2: investigation only; nothing implemented.
- C3: never automatic; every step needs a new activation.
- C4: optional research; nothing implemented.

### 8. Per-restart correction study (optional, separate from hardware evidence)

`sync.per_restart_assessment` and `docs/m13/per-restart-correction.md`.

- It applies only when the sync verdict is `COMMON_CLOCK_PHASE_VARIES`.
- It checks the directive's 8 criteria and returns `PROPOSE_FOR_APPROVAL` or `NOT_PROPOSABLE`. `applied` is always False.
- Other verdicts:
  - `SEPARATE_CLOCKS` → `FAIL_SYNC_GATE`, with fallback F3 or F4;
  - `SYNCHRONIZED` → not applicable (the constant-skew path applies).
- **No data exists.** The 3 tests use generated DRDY edges and show only the decision logic.

### 9. Pre-registered U1, A1 and P2 protocols

`docs/m13/protocols.md` (DRAFT; the owner registers) and statistics revision 5 (`research/m13/e1_statistical_plan.json`;
`gates_v2` report `@6`; revision 4 unchanged).

**U1:**

- **Categories:** ≥ 3 registered held-out categories covering the 3 families (deliberate unknown / near-miss, everyday
  activities, invalid while armed). Each is declared excluded from development; overlap with
  `unknown_categories_used_in_development` fails the screen.
- **Episodes:** ≥ 299 armed episodes; ≥ 5 participants (PROPOSED).
- **Cluster-aware bound:** participant × session clusters, using max(observed ICC, a registered `icc_floor`).
- **Per category:** reported, without a pass claim unless that category alone suffices.
- **Background exposure:** registered unarmed periods, with Poisson upper bounds. Zero events need 23.97 h to bound below
  0.125/h.
- **Frequency sensitivity:** 1, 10 and 100 episodes/h, plus the measured frequency once available.
- **Co-primary:** intended-command success (≥ 95 % for credit).
- **Finding:** dependence matters a lot. With 60 episodes per participant-session, zero events need 476 episodes at ICC 0.01
  and 1,182 at ICC 0.05 (299 only if independent).

**P2:**

- population-pooled primary;
- participant-aware interval (the larger design effect of participant and participant × session clustering);
- reports per session/donning, recalibration durations, variability, worst cases, below-target lists and sample sizes;
- the statement "Population-pooled feasibility does not mean every user meets the 90% target.";
- 90 % and ≤ 60 s are unchanged.

**A1:**

- equal thirds of seated_desk / standing_neutral / arm_raised;
- a registered short arm-raised interval (≤ 120 s PROPOSED ceiling);
- every posture reported;
- the daily-use statement.

### 10. Tests, CI and reproducibility

- **Commands run 2026-12-05:**
  - `cd python && python -m pytest -q` → **656 passed** (102 s)
  - `python tools/gen_fixtures.py --check` → exit 0
  - `cd web && npm run typecheck` → no errors; `npx vitest run` → 276 passed (7 files); `npm run build` → built (chunk-size
    warning only)
- **New tests (34):**
  - `test_m13_outreach.py` (7)
  - `test_m13_c1_bounded.py` (14)
  - `test_m13_stats_r5.py` (10, incl. revision-4 reports unchanged)
  - `test_m13_per_restart.py` (3)
- **Reproducibility:** no new generated outputs; M8–M12 outputs and fixtures unchanged.
- **CI** (GitHub Actions `CI`) for f6f08f3: push run **success**, pull_request run **success** (PR sieniewa/gesture-os#18).

## Template sections

**Implemented:** items 1–3, 6–9 above. Commits:

- 3a45ee9: outreach record and requests;
- f8ba236: C1;
- 5f360f6: statistics revision 5;
- dd70e8a: per-restart evaluator;
- docs and handoff: this commit.

**Verified:** item 10.

**Demonstration:**

- `cd python && python tools/m13_outreach.py status`
- C1 behaviour: `python -m pytest -q tests/test_m13_c1_bounded.py -v`
- Revision-5 reports: `tests/test_m13_stats_r5.py`

**Limitations:**

- No outreach, no hardware, no data. Deliverables 1–5 contain only "not yet" answers.
- C1 tests are synthetic decision streams. A false activation followed by a misread gesture can still produce one bounded
  step: C1 bounds the size and rate of an error but does not prevent it.
- After activation, a gesture confirmed within the 0.8 s refractory period is dropped for that run; the user repeats it.
- The 0.25 s signal timeout assumes a 50 ms hop.
- `post_activation_quiet` is now honoured by the built-in activation rule. No historical tool combined the two; all M9–M12
  tests still pass.
- U1 needs a registered ICC floor. With zero events the ICC cannot be estimated, so the floor sets the episode budget.

**Architecture decisions:**

- Outreach states need evidence; unsupported claims are errors and are not counted.
- Revision 5 is additive (rev ≥ 5 branches).
- C1 is a wrapper (`C1Guard`) over the existing manager plus a dispatcher check, so both layers must agree before a step
  reaches even shadow logging.
- The per-restart evaluator is a separate function that never alters data or timestamps.

**Questions for ChatGPT:**

1. **U1 `icc_floor`:** approve 0.05 as the conservative default (≈ 4× the episodes at 60 episodes per session), or leave the
   value to the owner at registration?
2. **C1 values:** are the proposed caps and rates acceptable for E1b shadow research?
   - scroll 5 lines; pointer 50 px;
   - ≥ 1 s between steps; ≤ 12 per minute;
   - 0.25 s signal timeout.
3. **U1 minimum participants:** approve 5 for the cluster-aware claim? The directive sets no number.
4. **Per-restart study:** is 600 s an acceptable sustained-recording length per restart? Is the 120 s arm-raised ceiling for
   A1 acceptable?

**Next milestone:** M14 per `ROADMAP.md`.

- The owner sends R1–R4 and records the states.
- R2 decides the analyser and the sync path.
- Then a separate acquisition authorization and H1 on real equipment.
