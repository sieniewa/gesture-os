# E1 test and acceptance-gate specification (M9)

Machine-readable: `research/m9/acceptance_gates.json`. Evaluator: `python/gesture_os/sensing/gates.py`, which reads an E1
results log (`gesture-os/e1-results@1`) and writes a gate report (`gesture-os/e1-gate-report@1`).

## Gates
| id | status | metric | target | how it is judged |
|---|---|---|---|---|
| A1 | APPROVED | deliberate activation detection | ≥ 99 % | Clopper–Pearson 95 % (two-sided). **Demonstrated** only if the lower bound ≥ 99 %: needs ≥ 368 attempts with zero misses |
| A2 | APPROVED | accidental external actions | ≤ 1 per 8 h (0.125/h) | exact Poisson interval on events / **monitored hours of continuous wear incl. background activity**, per participant and pooled. **Demonstrated** only if the upper bound ≤ 0.125/h: ≥ 29.5 event-free hours (more if events occur). 8 h without a failure is not proof |
| A3 | APPROVED | core gestures | 6–8 | vocabulary size |
| A4 | APPROVED | local post-recognition action latency | ≤ 200 ms p95 | recognition decision → local action executed (host monotonic clock); order-statistic 95 % interval for the p95; demonstrated if the upper bound ≤ 200 ms |
| A5 | APPROVED | feedback latency | ≤ 200 ms | recognition decision → feedback rendered; p95 applied (statistic to be confirmed) |
| A6 | APPROVED | safe stop after detected clutch release | ≤ 100 ms | every observed value; any exceedance fails |
| P1 | PROVISIONAL | within-session recognition | ≥ 95 % | per participant, Clopper–Pearson |
| P2 | PROVISIONAL | after re-donning + brief calibration | ≥ 90 % | per participant |
| P3 | PROVISIONAL | recalibration procedure | ≤ 60 s | every recalibration |
| W1 | PROVISIONAL warning | after recalibration < 85 % | investigate before progressing | triggered by any participant below 85 % |

## Reporting rules
- Always per participant **and** pooled, with n (attempts, trials, events, hours). A pooled pass with a participant below
  target is reported as a fail for that participant.
- Point estimates are reported as `point_pass`; only interval-based results are reported as `demonstrated`.
- Accidental actions are counted on continuous recordings that include background activity, never only on prompted trials.
  Each candidate is reviewed against the reference video and categorised (true accidental external action, correct
  intended action, experimenter error).
- Latencies are host-clock measurements. Transport delay is reported separately from device-clock fits.

## Evidence so far against the gates (none is E1 evidence)
- **GRABMyo audit (offline, wet electrodes):**
  - within-session 89–94 % depending on montage; P1 is not met by the classical pipeline;
  - after recalibration with one trial per gesture: monopolar ≈ 88 %, bipolar ≈ 72–78 %, so P2 is at risk and W1 would trigger for bipolar;
  - three trials per gesture reach ≈ 90–94 %, but take longer than P3's 60 s.
- **Replay:** the software parts of A4/A5/A6 are sub-millisecond. A2 is far from met by a naive interaction layer
  (hundreds of wrong-label commands per hour of spliced holds).
