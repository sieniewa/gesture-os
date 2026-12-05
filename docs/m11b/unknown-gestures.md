# M11b unknown-gesture rejection: findings (highest priority, directive §3–§4)

Status: **research finding on GRABMyo replay (wet electrodes, seated static holds, spliced streams). Not E1 evidence.**
Executed external actions: 0; the dispatcher stays disabled. Full tables: `docs/reports/m11b-unknown-study.md`. Data:
`web/samples/m11b_unknown_study.json`. Frozen development selection: `web/samples/m11b_unknown_selection.json`. Tool:
`python/tools/m11b_unknown_study.py`. Code: `gesture_os/sensing/rejection.py` (`OpenSetScorer`, `BackgroundModel`) and the
command confirmation in `gesture_os/rt/interaction.py`.

## 1. Bottom line

- **No method makes unknown movements safe.** Held-out participants, same day (window level, nominal known-gesture FRR 5 %):

  | method | unseen-category windows accepted | seen-category windows accepted |
  |---|---:|---:|
  | A: confidence + Mahalanobis | 69 % | 69 % |
  | B: explicit background class | 55 % | 17 % |
  | C: open-set (k-NN) | 68 % | 68 % |
  | B + C | 54 % | 25 % |

- **An explicit "other" class works mainly on what it was trained on.** B rejects seen categories well but leaves most
  genuinely unseen movements accepted (55 % vs 17 %). It is not a guarantee against novel movements.
- **The best combined system (D2) still produces 26.7 accidental commands per 100 armed unseen-movement holds (16.3 seen).**
  D2 = strategy A activation, B + C rejection and a confirmation gesture. It also halves intended success to 50 % (minimum
  participant 12 %) and needs about 5 s from onset to command. D1 (release confirmation) gives 66.7 / 42.4 at 66 % success.
  The M11 leading system (A + post-0.9) gives 106.6.
- **Re-donning collapses every method.** With a stale model, intended success is 0–38 %. With k = 1 recalibration it is
  27–62 %, and 0–29 % for the weakest participant.
- **Background-class calibration costs time.** Adding 6 background prompts takes calibration from 65.1 s
  (EXTENDED_CALIBRATION) to 110.1 s (NOT_APPROVED).
- **Verdict: external commands stay NO-GO.**

## 2. How the evaluation met the directive's rules

| rule | implementation |
|---|---|
| unseen categories | 9 GRABMyo non-vocabulary gestures in 3 folds ({2, 6, 10}, {3, 7, 13}, {5, 8, 14}). In each fold, 3 categories never enter training, calibration or selection (tested) |
| leakage | participant-level split: development P1–10, held-out P11–20. Thresholds are calibrated out-of-fold on day-8 runs 1–3. Evaluation uses later runs. Windows never cross trial boundaries |
| frozen splits | open-set kind (k-NN) chosen on development only and frozen (2026-12-04T21:10:35Z) before held-out |
| re-donning | day-29 session with a stale model, with k = 1 recalibration, and with k = 1 + background prompts |
| recall vs rejection | known recall, known FRR and wrong-label acceptance are reported separately from unknown acceptance |
| continuous episodes | spliced continuous streams: intended episodes, background, unknown items while disarmed and while armed |
| shadow actions | potential actions counted in shadow mode |
| accidental vs wrong-label | accidental commands from unknown movements counted separately from wrong-command episodes |
| latency and effort | time to activate, onset → command, clutch release, incomplete activations, calibration prompts and seconds |

## 3. Activation strategies on held-out unknown categories (§4)

Held-out participants, same day:

| strategy (+ rejection) | intended success (min participant) | unintended activations / h, background | unknown items → potential actions / 100 (unseen, seen) | time to activate | onset → command |
|---|---|---:|---|---:|---:|
| D hold-to-arm + post-0.9 (M10 control) | 82 % (71 %) | 103.9 | 20.6, 20.6 | 0.54 s | 2.11 s |
| A sustained + post-0.9 (M11 leading) | 80 % (58 %) | 8.6 | 4.4, 4.4 | 2.30 s | 3.31 s |
| A + B + C (k-NN) | 69 % (28 %) | 5.3 | 1.9, 2.2 | 2.25 s | 3.34 s |
| B-double + post-0.9 | 79 % (62 %) | 8.6 | 1.4, 1.4 | 1.84 s | 3.51 s |
| B-close + post-0.9 | 62 % (17 %) | 0.0 | 0.0, 0.0 | 1.85 s | 3.51 s |
| C (EMG + IMU, **IMU ASSUMED**) + post-0.9 | 82 % (67 %) | 0.0 | 0.0, 0.0 | 0.74 s | 2.11 s |

- Strategy C's IMU is an oracle. Its zero rates are **hypothetical** until real IMU recordings exist.
- Every strategy accepts unknown movements once armed. Activation strategies reduce unintended *activation*; they do not
  stop accidental *commands* from unknown movements after an intended activation.
- After re-donning, every strategy degrades sharply (tables in the report).

## 4. What would change the verdict

- Real background recordings in E1b (walking, typing, carrying, transitions), which GRABMyo lacks. They are needed for the
  pre-registered A2 categories (statistics revision 3).
- A target for accidental commands per armed unknown item. None is approved; a question for the architect.
- Rejection that holds after re-donning with a calibration inside the approved time classes.
- Until then, E1b runs in shadow mode only.

## 5. Caveats

- The unknown movements are 9 deliberate GRABMyo gestures; daily activity is not represented.
- EMG is reused within a run, and streams are spliced.
- Rates are per replayed hour or per 100 items. They are not A2 estimates.
