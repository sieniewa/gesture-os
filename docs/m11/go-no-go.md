# M11 go/no-go: E1a (phantom bench), body contact and external commands — three separate decisions

**Status: recommendation to the project owner and the architect.** Nothing has been purchased, borrowed, quoted or worn. No
vendor, laboratory or reviewer has been contacted, and no person was tested. Each "GO" below is a request for an owner
decision, not an authorization.

## Summary

| decision | verdict | what blocks it now | who unblocks it |
|---|---|---|---|
| **E1a: phantom bench of B1** (no person connected) | **GO on readiness; BLOCKED on procurement.** Protocol, capture tool, importer, analysis and gates are ready and self-tested on simulated captures (R0). No hardware result exists | owner approval of B1-bench **or** a loan; before payment: written quote (PP1), confirmed board revision (PP2), borrowing answer (PP6) | owner |
| **Body contact** (any electrode on skin, incl. E1b shadow recordings) | **NO-GO** | no reviewer identified; no human-signed review of the exact configuration (M10 checklist + S11.1–S11.6); pre-wear verification V0–V9 not done (needs the device); B1 not bench-verified; REF/BIAS placement UNDECIDED; no owner body-contact authorization | reviewer, then owner |
| **External commands** (dispatcher `enabled`) | **NO-GO** | no reviewed E1b gate record; no continuous body recordings; no strategy shown interaction-safe; unknown-gesture rejection unsolved | not reachable in M11 |

`safety_gate.wear_permitted` is false; `safeguards.e1b_permitted` is false; the dispatcher stays `disabled` (shadow `dry_run`
only in replays).

## 1. E1a phantom bench: GO on readiness, BLOCKED on procurement

**Ready (software and documents):**
- B1-bench package with itemized prices (USD 700–1,205 required, before shipping and taxes; M10 range 695–1,195):
  `b1-min-purchase-request.md`, `research/m11/b1min_package.json`.
- Bench-only vs later wear configuration separated (B1-bench vs B1-wear); the wear items are not requested.
- Hardware/firmware/software compatibility documented from source (pieeg-core 0.5.1, commit 0ff3003), with 20 caveats, each
  tied to the bench test that checks it: `compatibility.md`, `research/m11/pieeg_native_path.json`.
- Phantom-bench protocol v2: four configurations (12/16 ch × 1/2 kHz), T1–T14, gates BG1a–BG18, stop rule:
  `phantom-bench-protocol.md`, `research/m11/bench_matrix.json`.
- Capture tool `bench/pieeg_capture/pieeg_capture.py` (refuses `contact=body`, unsupported rates and non-RT reads) and runner
  `python/tools/m11_bench_run.py`. The simulated self-test catches every injected impairment
  (`docs/reports/m11-bench-selftest.md`).
- Licence audit: pieeg-core is AGPL-3.0-or-later. Bench use is fine; any distribution, network service or proprietary
  product needs legal review or the commercial licence (`pieeg-license-audit.md`).

**Recommendation (owner decision):**
1. Approve **B1-bench in principle** (bench and phantom only; no electrode on skin).
2. Pay only after PP1 (written quote incl. shipping, taxes, delivery, warranty), PP2 (supplier confirms the board revision)
   and PP6 (answer from at least one laboratory on borrowing).
3. If a laboratory lends a research-grade monopolar system (L1) or a PiEEG-16 (L2) first, prefer the loan and defer the
   purchase.

**B1 stays CANDIDATE** until the exact purchased or loaned configuration passes the bench. A failure at 2 kHz or 16 channels
is reported, never hidden by quoting a lower rate.

**Open question for the architect (decide before testing):** BG7 (inter-chip skew ≤ 50 µs). pieeg-core reads chip 2 after
chip 1, so with synchronous chips the raw skew is expected to be a constant one sample and BG7 would fail on raw data. Does
BG7 apply to raw data, or to data compensated for a constant, slip-free skew (checked by BG7b + BG14)?

**Stop rule (unchanged from M10):** if B1 fails continuity (BG1a/BG1b) at the 1 kHz minimum with 12 channels, stop B1 and
recommend a borrowed research-grade system (A) or B2.

## 2. Body contact: NO-GO

Required, in order (enforced in software by `safety_gate.wear_permitted` and `SessionRecorder(contact="body")`):
1. B1 passes the bench at the required configuration.
2. Pre-wear verification V0–V9 on that exact device (`docs/m10/pre-wear-verification.md`).
3. An independent, qualified reviewer signs every item of `research/m10/safety_checklist.json` plus the M11 addendum
   `research/m11/safety_checklist_addendum.json` (S11.1–S11.6) for that `device_config_id`.
   - The reviewer decides REF/BIAS placement (S11.4). The layouts list candidates only (`placement_status` in
     `spec/emg_layouts/*.json`, tested in `test_m11_safety_status.py`).
4. The owner separately authorizes body contact.

**Status:** no reviewer identified (`safety-review-pathway.md` lists categories and requirements only). The manufacturer's
battery-only instructions are recorded as vendor conditions, not as evidence of electrical safety. AI-generated documentation
is not a safety assessment.

## 3. External commands: NO-GO

Evidence from the M11 replay studies (wet-electrode GRABMyo holds, spliced; **not E1 evidence**):

| question | finding | consequence |
|---|---|---|
| Do stricter activation strategies help? | Same-day, held-out: A (sustained confirmation) 85 % episode success at 8.1 unintended activations per replayed hour, vs D (current hold-to-arm) 84 % at 114. B-double 80 % / 9.6. B-close 65 % / 0. C depends on an IMU that GRABMyo lacks. D arms on 33/35 aborted 0.6 s openings; A and B on 0 | A is the leading candidate for E1b shadow testing. Rates are replay rates, not A2 estimates |
| After re-donning? | Episode success falls to 22–38 % (stale model) and 35–66 % (k = 1 recalibration) for every strategy | no strategy is usable across sessions on this evidence |
| Can thresholds reject unknown gestures? | Out-of-fold calibration makes the nominal FRR roughly honest (same-day, nominal 5 %: realized 5.8 % dev / 8.9 % held-out, vs 21.6 % / 42.5 % with the M10 in-sample threshold). But 71 % of non-vocabulary windows are still accepted and 90 % of non-vocabulary trials could issue a command (held-out, same-day). Stale thresholds after re-donning reject 53 % of known windows | unknown-gesture rejection is **not solved** by thresholds |
| Can rest be gated? | The rest-energy gate removed rest → gesture errors on development participants (3.19 % → 0.03 %) but **not on held-out participants** (1.38 % → 1.35 %); after re-donning with k = 1, 11.7 % of held-out rest windows were labelled a gesture | rest rejection is **not solved** either |
| Can calibration quality be checked before enabling interaction? | No estimator worked (test AUC 0.39–0.73 for detecting units below 90 %); a short verification block did not help (AUC 0.51) | interaction must start in shadow mode after every donning |

The selected configuration is therefore **not interaction-safe**. External commands stay disabled.

## 4. What is needed next, in order

1. **Owner:** approve B1-bench in principle; request the written quote; send the laboratory request
   (`borrowing-feasibility.md`); approach candidate reviewers (`safety-review-pathway.md`).
2. **Architect:** decide BG7 (raw vs compensated); confirm the A1 consistency strata for E1b (posture, activity category,
   re-donning condition).
3. **With hardware (E1a):** run T1–T14 at the four configurations; report every gate, including failures.
4. **After review + owner authorization only:** E1b continuous shadow recordings (`e1b-activation-protocol.md`), which set
   activation and rejection thresholds and the IMU confirmation parameters, and time the real k = 1 calibration (P2/P3).
