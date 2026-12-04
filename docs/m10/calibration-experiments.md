# M10 re-donning and adaptive-calibration experiments

Status: offline study **done (R1-signal, wet-electrode public data)**. The E1 rig experiments below are **PROPOSED** and run
only after the separately authorised purchase, the bench verification (E1a) and the independent pre-wear safety review.
Calibration policy (directive §5, retained): first-day setup may exceed 60 s during E1a; guided re-calibration target
≤ 60 s (P3, PROVISIONAL); within-session ≥ 95 % (P1, PROVISIONAL); post-re-donning ≥ 90 % (P2, PROVISIONAL).

## 1. Offline study on GRABMyo (done)

Tool: `python/tools/m10_calibration_study.py`. Methods: `gesture_os/sensing/calibration.py`. Report:
`docs/reports/m10-calibration-study.md`. Data: `web/samples/m10_calibration_study.json`. Frozen selection:
`web/samples/m10_calibration_selection.json`.

### Design

| element | choice |
|---|---|
| data | GRABMyo v1.1.0, 12 wrist monopolar channels (`grabmyo-wrist12-v1`), 8 gestures incl. rest, days 1/8/29; participants 1–10 (development) and 11–20 (held out; downloaded only for this study, SHA256-verified, never committed) |
| montages | `mono12` (as recorded, primary) and `bip6` (W1−W7 … W6−W12, derived in software from the monopolar record) |
| features | causal 20–450 Hz band-pass (real-time compatible), 200 ms windows / 100 ms step, onset 0.5 s skipped, time-domain features, one shared LDA form (`CalLDA`: standardised features, shrunk pooled covariance, uniform priors) |
| test trials | always trials 4–7 of the target day (32 trials per participant); calibration examples = trials 1..k of the same day |
| fresh model | `cal_only` at k = 3 (3 examples/gesture, same day) |
| stale model | `stale`: the user's day-1 model (7 trials/gesture), no calibration |
| 1, 2, 3 calibration examples | k = 1, 2, 3 for every calibrated method |
| calibration-only retraining | `cal_only` (new model from the k examples only) |
| personalised adaptation | `adapt_stale` (stale model; class means moved by λ, covariance by β) |
| session-independent initialisation | `popinit` (other users' days 1 + 8, no calibration), `popinit_adapt` (adapted), `multiinit_adapt` (other users + own day 1, adapted) |
| negative transfer | `pooled` (day 1 + k examples, equal weights) and `weighted` (day 1 down-weighted by w); paired per-participant difference vs `cal_only` at the same k |
| selection | per montage and k, the configuration with the highest development (participants 1–10, day 8) participant-mean trial accuracy; frozen to JSON **before** any test evaluation; the tool refuses a different selection unless `--reselect` is given, which is recorded |
| tests | Test A = participants 1–10, day 29 (new day); Test B = held-out participants 11–20, days 8 and 29 (never used for any choice; their session-independent initialisation uses participants 1–10 only) |
| calibration time | GRABMyo holds are 5 s: k × 8 gestures × 5 s = 40·k s of gesture time, prompts excluded |

Run history (for audit): the first run froze the selection (2026-12-04T10:26:10Z) and then stopped with a `KeyError` in the
negative-transfer bookkeeping before any test result was written. The fixed re-runs reproduced the identical development
summary (the frozen-selection check passed; selection unchanged, `reselected: false`) and evaluated Tests A and B.

### Results (participant means, 95 % bootstrap CI over participants; trial accuracy by majority vote over a 5 s hold)

`mono12` (primary):

| configuration (selected on dev) | dev (day 8) | Test A (day 29) | Test B (held-out, day 8) | Test B (held-out, day 29) |
|---|---|---|---|---|
| k = 0: `stale` | 74.7 % | 77.5 % [69.7, 85.6] | 78.8 % [70.9, 86.6] | 67.5 % [55.6, 79.1] |
| k = 1: `weighted` w = 0.5 | 90.6 % | 90.9 % [85.9, 95.0] | 90.9 % [84.7, 95.6] | 90.9 % [87.5, 94.1] |
| k = 2: `adapt_stale` λ = 0.5, β = 0.5 | 90.3 % | 95.3 % [91.6, 98.1] | 94.1 % [89.7, 97.8] | 94.7 % [92.2, 97.2] |
| k = 3: `weighted` w = 0.05 | 95.0 % | 96.2 % [93.8, 98.4] | 95.3 % [93.8, 96.9] | 94.4 % [90.6, 97.5] |
| reference: `cal_only` k = 3 (fresh) | 93.8 % | 95.3 % | 93.8 % | 92.5 % |
| reference: `popinit` k = 0 (other users) | 63.4 % | 61.9 % | 52.2 % | 57.8 % |

Participants ≥ 90 % (P2 view, point estimates, 32 trials each): k = 1: 8/10, 8/10, 7/10 (Test A, B-day 8, B-day 29);
k = 2: 9/10, 8/10, 9/10; k = 3: 9/10, 10/10, 8/10.

### Findings

1. **A stale model is not acceptable after re-donning.** Day-1 models give 67–79 % trial accuracy on later days.
   Session-independent initialisation without calibration is worse (52–63 %).
2. **One example per gesture recovers about 90 % on average** (mono12, `weighted` w = 0.5). The ≥ 90 % P2 target is met as a
   participant-mean point estimate on both test sets, but not with the lower confidence bound (84.7–87.5 %), and not for every
   participant (2–3 of 10 below). Two to three examples reach 94–96 %.
3. **Time budget.** k = 1 is 40 s of holds. It fits the ≤ 60 s re-calibration target only if prompting and transitions take
   ≤ 20 s in total. k = 2 (80 s) and k = 3 (120 s) do not fit with 5 s holds. Shorter holds (e.g. 2–3 s) are an E1
   experiment question; this dataset cannot answer it.
4. **Negative transfer is montage-dependent.**
   - `mono12`: pooling the previous session's data with the calibration examples never hurt on average (+0 to +8 pp vs
     calibration-only).
   - `bip6`: equal-weight pooling **hurt** at k = 2 and 3 on development (−5.6 and −9.4 pp; 6/10 participants worse) and on
     Test A (−5.9 pp at both k; 6–7/10 worse).
   - Down-weighting the old session (w = 0.05) removed the loss (−0.6 to +1.6 pp).
   - Previous-session data must therefore be down-weighted or used through adaptation, never pooled blindly.
5. **Derived 6-channel bipolar is clearly worse than 12-channel monopolar** (e.g. 88–92 % vs 94–96 % at k = 3). This supports
   monopolar recording with software derivations (directive §2).
6. Development-selected configurations held up on the locked tests (no systematic dev → test drop). Development and Test B
   cover different people.

### Limits

- Wet pre-gelled electrodes on prepared skin, seated, experimenter placement without skin marks. **No dry-electrode
  inference.**
- Cross-day confounds re-donning with day-to-day physiology.
- Static 5 s holds and offline majority voting, not real-time command decisions.
- Rest is one of the 8 classes; there is no background-activity rejection here (see `interaction-safeguards.md`).
- 10 + 10 participants.

## 2. E1 re-donning and calibration experiments on the rig (PROPOSED; after E1a and safety sign-off)

E1a/E1b are developer-only (directive §7). Each experiment records `emg-session@2` with the placement block of
`electrode-layout-spec.md` (incl. `donning_index` and ring offsets) and is evaluated with the method set above. The selection
rule is frozen before any test donning, as in §1.

| id | question | design | outcome |
|---|---|---|---|
| RC1 | gel vs dry under identical placement | same layout and day; alternate electrode type per donning (gel first only after the phantom/bench gates) | noise, impedance/contact proxy, accuracy per method; **never pooled across electrode types** |
| RC2 | re-donning repeatability | ≥ 6 donnings over ≥ 3 days; band axial offset and rotation measured (tape mark on the band, not the skin) | accuracy vs offset/rotation per method; placement error distribution |
| RC3 | calibration budget | k = 1, 2, 3 examples per gesture with 2 s and 5 s holds; timed guided procedure (start → model ready) | P2 accuracy and P3 duration together; the smallest k meeting both |
| RC4 | negative transfer | previous-session data pooled / weighted / adapted vs calibration-only, mono and derived bipolar | paired differences per participant (same as §1) |
| RC5 | drift within a wear | 2 h wear, calibration once; test blocks every 15 min | accuracy and feature drift vs time; trigger for re-calibration |
| RC6 | rejection after re-donning | open-set / margin thresholds frozen on the calibration donning, applied to the next donning | false acceptances during background activity (shadow mode) |

Pre-registered analysis: method selection on development donnings only, frozen JSON, then locked test donnings. Report per
participant and pooled (P2 with Clopper–Pearson per participant; `gates_v2.py`). Calibration time is measured, not assumed.
