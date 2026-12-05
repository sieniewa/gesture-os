# Engineering handoff — M12: physical acquisition preparation (2026-12-05)

**Scope of this milestone:**

- **Branch:** `m12-acquisition-prep`, stacked on `m11b-unknown-rejection` (PR sieniewa/gesture-os#16).
- **Nothing happened physically.**
  - Nothing purchased, borrowed, quoted or worn.
  - No supplier, laboratory or reviewer contacted: all four requests are DRAFT.
  - No physical equipment used and no human tested. **No physical validation is claimed.**
- **Unchanged:** the dispatcher stays disabled; executed external actions = 0; canonical GOS-Hand-1 unchanged; sEMG is not
  promoted.
- **Evidence levels:**
  - timing results are simulated captures (R0);
  - statistics and the runtime gate are tested on synthetic logs (R0);
  - release and unknown numbers re-read stored M11b GRABMyo replay outputs (R1 at best; not E1 evidence; no new study).
- **Index:** `docs/m12/README.md`.

## Directive §9 items

### 1. Procurement, loan and reviewer status (sent vs drafts)

| request | content | state |
|---|---|---|
| R1 | loan / bench access | **DRAFT**, not sent |
| R2 | PiEEG-16 written quote + 9 technical questions (revision, CLK_EN/CLKSEL, START pin, schematic, test points, native limits, decode scale, protection, licence) | **DRAFT**, not sent |
| R3 | quotes / dated listings for the other required items | **DRAFT**, not sent |
| R4 | independent electrical-safety reviewer intake, incl. the patient-isolation assessment | **DRAFT**, not sent |

- Texts: `docs/m12/requests.md`. Record: `research/m12/h0_procurement_status.json`. Only the owner sends and records
  `sent_on`.
- H0 checklist:
  - loan, quotes, revision, reviewer pathway, owner cost review: OPEN;
  - native capabilities: DOCUMENTED FROM SOURCE;
  - substitution: checklist ready, owner fills;
  - logic analyser: PAPER ONLY.
- **H0 = OPEN.**

### 2. Acquisition data / T1–T14

**None.** No equipment is available. H1 is BLOCKED by H0, the separate acquisition authorization and the absence of
equipment. The runners are ready:

- `m11_bench_run.py`;
- `m12_timing_sequence.py run --manifest`.

### 3. Timing and synchronization

- **What the PiEEG-16 source documents** (pieeg-core 0ff3003):
  - CONFIG1 is written with CLK_EN = 0 on both chips;
  - chip 1 is configured and started by opcode first, then chip 2 is reset, configured and started.
  - Docs (2026-12-01): "Two independent chips on one SPI bus… (not daisy-chained)".
  - Not documented: clock sharing, the START pin wiring, a schematic.
  - Contrast: PiEEG-24 sets CLK_EN = 1 on chip 1 for a shared CLK net.
- **Implemented:**
  - `gesture_os/rt/sync.py`: SPI decode and START opcodes; clock relation from DRDY frequency on one analyser time base;
    START phase across ≥ 3 restarts; verdicts SYNCHRONIZED / COMMON_CLOCK_PHASE_VARIES / SEPARATE_CLOCKS / INDETERMINATE /
    NOT_MEASURED; LA0 acceptance; channel-scope labels; the 8-step evaluator (`research/m12/timing_sequence.json`).
  - Correction is permitted only when the verdict is SYNCHRONIZED and LA0 passed.
  - `skew.evaluate_timing(correction_permitted=…)` keeps raw timing and blocks correction. Its default reproduces M11b
    byte-for-byte.
- **Self-test (R0), five scenarios, all as expected:**
  - shared clock + shared START → all 8 steps PASS;
  - **documented vendor start-up with an assumed common clock** → the phase follows START gap mod T (prediction within
    0.04 µs) and changes at every restart → step 6 BLOCKED, step 7 FAIL on raw;
  - separate oscillators → 20.00 ppm → SEPARATE_CLOCKS;
  - no analyser record → NOT_MEASURED;
  - single chip → REDUCED_SCOPE_8CH, which never counts towards 12/16 channels.
- **Fallbacks:** F1 verify B1 → F2 documented hardware sync (no board modification authorized) → F3 single chip ≤ 8 ch,
  labelled → F4 borrow (preferred if B1 fails) → F5 HackEEG × 2 (not approved without sync proof).
- **Logic analyser** (`docs/reports/m12-logic-analyser-requirements.md`):
  - timing capture ≥ 1 MS/s; SPI decode ≥ 16 MS/s at 4 MHz SCLK; LA0 acceptance before use;
  - idealised decode sweep: errors at 2–2.5× at 40 % duty, error-free from 3×;
  - a 24 MS/s class is PASS on paper for timing and MARGINAL for SPI (6×);
  - no item selected. The START test point is undocumented.

### 4. Open-set rejection vs intended success

Source: `docs/m12/release-and-unknown.md` §3 and `docs/reports/m12-stored-results-vs-r4.md`. Held-out participants, same day:

| system | intended success | background potential actions / h | accidental commands per armed unseen episode |
|---|---:|---:|---:|
| M11 leading | 0.80 | 12.0 | 1.07 |
| D1 | 0.66 | 5.1 | 0.67 |
| D2 | 0.50 | 3.8 | 0.27 |

- No system passes U1 (one-sided 95 % ≤ 1 %). The lowest bound is 0.27, at 3 % intended success.
- No system reaches 95 % intended success.
- The best confirmed system is ≈ 30× the governing 1 per 8 h.
- **Unknown-gesture handling: NO-GO; default-deny retained.**

### 5. Release latency and premature stops

- **Session-separability gate implemented:**
  - `InteractionConfig.require_release_detector`;
  - `set_release_detector`: the clutch is refused without a separable detector, control stops at once if the detector becomes
    non-separable, and there is no classifier fallback.
- **Stored replay:**
  - every arm has releases over 100 ms on events 1 → 3 alone (A6 = 3 → 6 is unmeasurable in shadow mode);
  - premature stops are 7.8–46.9 per engaged minute;
  - no arm meets even the 3/min early-diagnostic level (lowest upper bound 13.0/min);
  - the only lower false-stop arms release later (p95 0.25–0.33 s), a trade the directive forbids.
- **Not-separable sessions under the gate:** 1–3 of 10 per condition.
- **PROPOSED clutch redesign C1–C4** (§4 of the doc). Recommended: C1 discrete bounded steps as the E1b default for
  continuous tasks; C0 only in separable sessions if E1a shows PS1 ≤ 3/min.

### 6. Calibration and statistics (revision 4)

Plan: `research/m12/e1_statistical_plan.json`. Evaluator: `gates_v2` rev ≥ 4, report `@5`. Revisions 1–3 unchanged.

- **A1:**
  - pooled claim with registered postures, weights, gestures, inclusion and success definition;
  - the planned mix must equal the weights;
  - `supports` = the tested mixture only;
  - frozen secondary strata with REVIEW < 99 %, SEVERE < 95 %, SYSTEMATIC (binomial excess or ≥ 3 consecutive misses);
  - flags never change the verdict;
  - optional per-posture claim, kept separate.
- **P2:**
  - target 90 % unchanged;
  - `participant_specific`, or `population_pooled` (Kish DEFF with ANOVA ICC over participant or participant × session,
    ≥ 5 clusters);
  - calibration trials must be documented as disjoint;
  - a diagnostic budget is DIAGNOSTIC_ONLY;
  - planning table reproduced: 36 / 0 / 15.8 %, 231 / 14 / 81.6 %, 434 / 31 / 98.0 %.
- **A6:** strict census; p95 diagnostic; six events reported separately; separability required.
- **U1:** one-sided; 299 episodes for a zero-event pass; hourly conversion; needs A1 ≥ 95 %; never sufficient for external
  actions.
- **PS1:** PROVISIONAL 3 / 1 / 0.1 per engaged minute by the upper bound; never credited while A6 has a failure.

### 7. Safety gate

- **Addendum S12.1–S12.4** (`research/m12/safety_checklist_addendum.json`), included in the wear checklist:
  - S12.1: independent assessment of PiEEG-16's missing patient isolation;
  - S12.2: instruments and USB disconnected when worn;
  - S12.3: worn configuration = bench configuration, including the scope label;
  - S12.4: the sign-off states that acquisition tests are not human-use approval.
- **H0–H4 evaluator** (`hgates.sequence_status`): a bench pass never opens H2, and external actions are never permitted.
- **Today:** first blocker H0; `wear_permitted = false`; `e1b_permitted = false`.

### 8. Tests and CI

- **Commands run 2026-12-05:**
  - `cd python && python -m pytest -q` → **622 passed** (111 s)
  - `python tools/gen_fixtures.py --check` → exit 0
  - `cd web && npm run typecheck` → no errors; `npx vitest run` → 276 passed (7 files); `npm run build` → built (chunk-size
    warning only)
- **New tests:**
  - `test_m12_timing_sync.py` (15)
  - `test_m12_gates_procurement.py` (8)
  - `test_m12_stats_r4.py` (14, incl. revision-3 reports unchanged)
  - `test_m12_release_gate.py` (5, incl. freshness of the stored-evaluation output)
- **CI** (GitHub Actions `CI`) for 2afbc3f: push run **success**, pull_request run **success** (PR sieniewa/gesture-os#17).

### 9. Budget and alternatives

`hgates.budget_scenarios`, from M11b listings; no quotation received:

| scenario | expected purchase (USD) | high + 25 % |
|---|---:|---:|
| S0 buy all required | 710–1,250 | 1,600 |
| S1 owner has Pi, storage, power, cable | 560–960 | 1,200 |
| S2 S1 + borrowed signal source and analyser | 520–665 | 900 |
| S3 full research-system loan | 0 for the bench stage | – |

The cap stays at 1,600 USD. Alternatives are listed in `procurement-status.md` §5.

### 10. Go/no-go

`docs/m12/go-no-go.md`:

| decision | verdict |
|---|---|
| H0 | OPEN |
| H1 | BLOCKED |
| H2 | BLOCKED |
| **E1a (H3, human)** | **NO-GO** until H2 |
| **E1b shadow (H4)** | **NO-GO** |
| **External actions** | **NO-GO** (a further reviewed gate is needed; U1, A6, PS1, P2 not met) |

## Template sections

**Implemented:** items 1, 3 and 5–7 above. Commits:

- 282948a: timing;
- b2a5def: H0, gates, safety;
- 9abcdae: statistics revision 4;
- 507e10b: separability gate and stored evaluation;
- docs and handoff: this commit.

**Verified:** item 8.

**Demonstration:**

- `python tools/m12_timing_sequence.py selftest`
- `python tools/m12_timing_sequence.py requirements`
- `python tools/m12_stored_evaluation.py`
- Reports in `docs/reports/m12-*.md`.

**Limitations:**

- No hardware. The sync assessment, LA0 and the 8-step evaluator are validated only on simulated captures.
- ADS1299 facts beyond the vendor code come from a search-result summary; verify them against TI SBAS499C.
- The PiEEG-24 docs page returned 404.
- The stored-result re-reading inherits every GRABMyo replay caveat:
  - spliced releases;
  - no daily-activity background;
  - background exposure not stored, so zero rates carry no bound;
  - accidental commands can exceed one per episode and are capped for the bound.
- Budget figures are listings and estimates.

**Architecture decisions:**

- Correction is gated on the sync verdict and LA0. Raw timing is always reported.
- Scope labels prevent 8-channel results from counting as 12/16.
- Revision 4 is additive (rev ≥ 4 branches); historical plans and reports are unchanged.
- U1 and PS1 are reported outside `approved_gates_demonstrated`.
- The separability gate is opt-in in code (default = M11b) and required by the E1b plan.

**Questions for ChatGPT:**

1. **Clutch redesign:** approve C1 (discrete bounded steps) as the E1b default for continuous tasks? Are C2 / C3 / C4 worth
   pursuing? (C4 is a sensing/hardware decision.)
2. **Common clock with a varying phase:** if the bench shows COMMON_CLOCK_PHASE_VARIES (as the documented start-up suggests),
   may a per-restart correction measured from DRDY edges be developed as a new method? It is currently not approved.
3. **U1:** which held-out unknown categories, and how many armed episodes in E1b (299 minimum for a zero-event pass)? Which
   episodes-per-hour assumption for the hourly conversion?
4. **P2:** register `participant_specific` (the template default, 231 trials per participant) or `population_pooled`?
5. **A1:** posture weights for E1b (template: equal thirds over seated desk / standing / arm raised)?

**Next milestone:** M13 per `ROADMAP.md`.

1. The owner sends R1–R4 and makes the cost decision.
2. Acquisition authorization.
3. H1 bench, including LA0 and timing steps 1–8.
4. H2 review.
5. Only then H3 / H4.
