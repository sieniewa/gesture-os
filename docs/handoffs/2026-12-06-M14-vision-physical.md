# Engineering handoff — M14: strategic vision and physical execution (2026-12-06)

**Scope of this milestone:**

- **Branch:** `m14-vision-physical`, stacked on `m13-bench-outreach` (PR sieniewa/gesture-os#18).
- **Current state, unchanged:**
  - no hardware purchased; no equipment borrowed; no written vendor quotations;
  - no physical acquisition measurements; no independent electrical-safety review; no human sEMG recordings;
  - external action dispatch disabled; default-deny unchanged.
- **Outreach:** R1–R4 are **DRAFT**. Engineering cannot send messages and never marks a request as sent.
- **What M14 produced:** documents, a send-ready outreach package and one small, behaviour-neutral code change. None of it
  is physical progress, and passing tests are not physical progress.
- **Index:** `docs/m14/README.md`.

## 1. Product vision (concise)

`docs/m14/vision.md`.

- Gesture OS becomes a **personal motor-input platform**: deliberate movement, sensed at the wrist (later wrist + ring),
  becomes reliable input for computers, phones and other devices through one small interaction language (activate, select,
  navigate, adjust, confirm, cancel).
- It complements conventional input **where that gives measurable value**: fewer interruptions, hands-busy or away-from-desk
  control, XR and assistants, accessibility.
- **Principles:**
  - upgrade, don't rebuild (stable interfaces above sensors and models; physical parts and trained models are expected to
    need redesign or retraining);
  - intent before capability (≤ 1 unintended external action per 8 h governs);
  - explicit evidence levels (R0/R1/R2);
  - value before technology;
  - safety and data discipline.
- **Demonstrated today:** software, models, evaluators and replay studies on public data only.

## 2. Architecture assessment and changes (ADR-001)

`docs/m14/adr-001-platform-interfaces.md`.

**Audit:** the six layers already exist as separate modules.

| layer | existing code | verdict |
|---|---|---|
| 1 acquisition | `sources.DeviceAdapter`, `pieeg_import`, recorder `emg-session@2` | good; adapter is device-neutral |
| 2 sync / preprocessing | `streams`, `skew`, `sync`, `pipeline` filter/montage/windower, `layout` | good; gap Q1 (per-block quality flags) |
| 3 recognition | `EmgDecoder`, `CalLDA`, rejection, release detector | works; gap P1 (persisted profile with compatibility key) |
| 4 interaction / safety | `InteractionManager`, activation, `C1Guard`, safety gate, H-gates, E1b gate | sensor-agnostic in logic, **but imported EMG code** (fixed) |
| 5 routing | `ActionDispatcher`, allowlists, `C1_ALLOWED` | gaps S1 (semantic operations), S2 (targets/permissions) |
| 6 apps / SDK | none | correct for now |

**Proposed interfaces vs existing code:**

| interface | existing equivalent |
|---|---|
| SensorFrame | `StreamInfo` + `Block` + session metadata |
| MotorState | `WindowDecision` (+ optional `PoseFrame`) |
| IntentEvent | `Command` + events |
| InteractionSession | `InteractionManager` state |
| DeviceCapability | allowlist / `C1_ALLOWED` |
| UserMotorProfile | `CalLDA` (not persisted) |

No new framework was built.

**Changes made (behaviour-neutral, backward compatible):**

- **Problem:** the interaction layer depended on EMG code through `pipeline.WindowDecision` and
  `safeguards.e1b_permitted`.
- **Fix:**
  - `WindowDecision` moved to `rt/decision.py`;
  - the E1b gate moved to `rt/e1b_gate.py`;
  - both re-exported from their old modules as the same objects.
- **Guard:** `tests/test_m14_layering.py` checks the import closure of `decision`, `interaction`, `bounded`, `actions`,
  `activation` and `e1b_gate` against sensor-specific modules.

**Deferred** (each introduced only when its generation needs it; PROPOSED):

| gap | what | when |
|---|---|---|
| Q1 | per-block quality flags | G1 bench failures |
| S1 | semantic operations | Workflow A/C, G2 |
| S2 | targets / permissions | second receiver, G3 |
| P1 | versioned profile with `device_config_id` / `layout_id` / decoder version / calibration provenance | G2 |
| M1 | `motor-state@1` | second producer, G4 |

**Unchanged:** GOS-Hand-1. There is no claim that electrodes, housings or trained models upgrade without redesign.

## 3. Staged roadmap with gates

`docs/m14/generations.md`; ROADMAP now has a generations section above the milestone history. M0–M13 and the open M7
items are preserved. No dates.

| gen | status | exit gate |
|---|---|---|
| G0 foundation | largely done (M0–M13); M7 open | software, models, evaluators, protocols tested |
| G1 physical demonstrator | **blocked at H0** | H1: LA0 + T1–T14 + timing on the exact configuration, raw data kept; H2: independent sign-off (S12.1, REF/BIAS), owner body-contact authorization |
| G2 gesture controller | not started | A1 ≥ 99 % pooled; P2 ≥ 90 % with ≤ 60 s; U1 ≤ 1 % with ≥ 95 % intended success; A6; PS1; reviewed E1b gate; Workflow A preferred |
| G3 personal platform | not started | vocabulary transfers across ≥ 2 apps; S1/S2/P1; personalization survives re-donning |
| G4 multimodal wearable | not started | second sensor justified by measured gain (RD4); continuous control with demonstrated release |
| G5 personal motor interface | vision | RD3 at R2; integrations with measured value |

**Research directions** (`docs/m14/research-program.md`):

- Labelled RD1–RD5, because R1–R4 are the outreach requests and R0–R2 are evidence levels.
- Each direction has a hypothesis, evidence, uncertainty, experiment, success/failure conditions, dependencies and
  commercial relevance.
- A roadmap, not an authorization.

**Product experiments** (`docs/m14/product-experiments.md`):

- Workflows A (productivity), B (creative) and C (cross-application), plus a sensor-free Wizard-of-Oz pilot.
- **Specifications only:** no participants, no results.

**Business strategy** (`docs/m14/business-strategy.md`):

- Ten sections; every claim labelled [V] validated, [H] hypothesis or [S] speculative.
- Competitor facts were checked on 2026-12-06.

## 4. Prioritized decisions

`docs/m14/decisions-and-risks.md`.

| # | decision | who | recommendation |
|---|---|---|---|
| 1 | send R1–R4 | owner | R2 first; R1 and R4 in parallel |
| 2 | share city/region | owner | so labs and reviewers can be shortlisted |
| 3 | acquisition authorization after verified quotes | owner | prefer a loan; buy PiEEG-16 only if R2 confirms test points and a workable clock topology |
| 4 | engage an independent safety reviewer | owner | start now; lead times are long |
| 5 | approve ADR-001 deferrals | architect | approve |
| 6 | adopt generations G0–G5 | owner + architect | adopt |
| 7 | first segment | owner | research/developer kit first ([H]) |
| 8 | sensor-free Workflow A pilot | owner | developer self-pilot first |
| 9 | semantic vocabulary as the candidate S1 contract | architect | keep as candidate |
| 10 | FTO / IP review | owner | before any product engineering spend |
| 11 | regulatory positioning | owner | decide before offering a kit |
| 12 | pending M13 statistics/safety questions | architect | see the M13 handoff |

## 5. Biggest risks

- **Technical:**
  - PiEEG-16 inter-chip timing unusable (CLK_EN = 0 on both chips in vendor code);
  - noise or dropouts inadequate at 2 kHz × 16 ch;
  - no patient isolation (certain; blocks wear until H2);
  - test points inaccessible.
- **Scientific:**
  - false activations in daily life far above 1 per 8 h (replay: ≈ 30× over);
  - re-donning calibration over 60 s;
  - finger bandwidth not recoverable from our layout;
  - small samples over-interpreted.
- **Business:**
  - no workflow where users prefer gestures (decisive);
  - incumbents (Meta Neural Band, shipped; Apple built-in gestures) set expectations;
  - data scale gap;
  - FTO unknown;
  - regulatory classification if health or accessibility claims are made.

## 6. Smallest useful V1 (hypothesis)

> A wrist controller that performs a handful of safe, bounded computer actions on deliberate command, without leaving the
> keyboard or the current task.

- **Examples:** next/previous page, scroll a few lines, dismiss a notification. Each action is C1-bounded and cancellable.
- **Valid only if** it beats the shortcut it replaces on interruption cost, reach or comfort, at a false-activation rate the
  user tolerates.
- **Needs:** G1 hardware, E1 gates on people, one receiver with receiver-side safe stop, and an E1b gate. None exists.

## 7. Send-ready R1–R4 and owner actions

`docs/m14/outreach.md` supersedes `docs/m13/requests.md`. The questions are unchanged, the texts are shorter and each has a
sender block. `research/m13/outreach_status.json` now points to it; every state is still DRAFT.

| request | recipient | channel | status |
|---|---|---|---|
| R2 PiEEG quote + 9 technical questions | PiEEG | pieeg@pieeg.com / pieeg.com/contact (from search results; pieeg.com unreachable here, confirm before sending); purchase path Elecrow listing (USD 450, read 2026-12-06) | DRAFT |
| R1 loan or bench access | 2–3 university EMG labs | lab pages | DRAFT; needs the owner's region |
| R3 other components | manufacturers and distributors | listings only, no order | DRAFT; Saleae Logic 8 USD 499 is an example only, not selected |
| R4 safety design review | hospital clinical engineering, university experts or IEC 60601-1 labs (TÜV SÜD, UL Solutions, Intertek) | contact forms | DRAFT |

**Owner checklist (in order):**

1. Fill the sender block.
2. Send R2 first.
3. Send R1 to 2–3 labs (share a region for a shortlist).
4. Send R4 to 2–3 reviewers.
5. Save sent copies **outside the repo** and record them with `tools/m13_outreach.py record`.
6. R3: save dated priced listings, order nothing.
7. Forward replies with private details removed.
8. One follow-up after 7 days.

## 8. Next physical milestone and blockers

`docs/m14/physical-milestone.md`: **G1 bench evidence (H0 → H1)**, i.e. a real configuration classified VERIFIED or
failed, with raw evidence and no body contact.

**Blockers today, all owner actions or external replies:**

- outreach not sent;
- no R2 answers (revision, clock topology, START wiring, test points);
- no loan answers;
- no verified quotes;
- analyser undecided (only after test-point access);
- no owner cost review;
- no separate acquisition authorization.

**Gate status:**

- `hgates.sequence_status`: **H0 OPEN** (9 items), H1 BLOCKED, H2 BLOCKED, H3/H4 NO-GO, external actions NO-GO.
- On failure the fallbacks are F3 (8 ch, reduced scope, never counts) or F4 (borrowed research system).

## 9. Changes with test / CI status

**Commits:**

| commit | content |
|---|---|
| 2e0477c | ADR-001, `rt/decision.py`, `rt/e1b_gate.py`, re-exports, `test_m14_layering.py` |
| 25c1157 | outreach package, record pointers, M13 requests marked superseded, outreach test |
| f133e73 | vision, generations, RD1–RD5, product experiments, business strategy, physical milestone, decisions and risks |
| 8b7cdfc | README, ROADMAP generations + M14 entry, DECISIONS (7 rows), CHANGELOG [M14], CLAUDE.md map row + layering convention, handoff |

**Unchanged:** behaviour, hand model, fixtures, gate targets, statistical plans 1–5, M8–M13 outputs.

**Tests run locally (2026-12-06):**

- `cd python && python -m pytest -q`: **659 passed** (127 s)
- `python tools/gen_fixtures.py --check`: fresh (exit 0)
- `cd web && npm run typecheck && npx vitest run && npm run build`: typecheck clean; vitest 7 files, **276 passed**; build OK

**CI** (`.github/workflows/ci.yml`: pytest, fixture check, typecheck, vitest, build): **success** for 8b7cdfc, both push and pull_request runs (PR sieniewa/gesture-os#19).

## 10. Recommendation for the next execution step

**The owner sends R2 to PiEEG this week**, then R1 and R4, and records each with evidence.

- Engineering then checks replies against the nine R2 questions and prepares the REPLIED/VERIFIED entries.
- No further engineering milestone should start before replies arrive, except:
  - the developer self-pilot of Workflow A (sensor-free, labelled simulated recognition);
  - M7 Phase-A video capture, if the owner wants it.
- Neither is physical sEMG progress.

## Questions for ChatGPT

1. Approve the ADR-001 deferrals (Q1/S1/S2/P1/M1) and the layering rule?
2. Adopt generations G0–G5 and the RD1–RD5 naming?
3. Confirm the V1 hypothesis (Workflow A) and the research-kit-first segment hypothesis for discussion with the owner?
4. The M13 open questions still stand: U1 ICC floor, C1 caps/rates, U1 minimum participants, 600 s sustained length, 120 s
   arm-raised ceiling.
