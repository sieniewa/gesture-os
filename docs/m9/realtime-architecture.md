# Real-time software architecture: sensors → Gesture OS (M9)

Implemented as a research core in `python/gesture_os/rt/`. It is tested with synthetic and replayed data (`tests/test_m9_realtime.py`,
`tools/m9_rt_replay.py`). It is device-agnostic: a hardware adapter implements `rt.sources.DeviceAdapter`.

```
[Device adapter] --Blocks(seq, device t0, samples)--> [Acquisition: RingBuffer, ClockSync, SessionRecorder]
        |                                                         |
        |                                              (raw monopolar EMG + IMU + events -> emg-session@2)
        v
[Causal processing: StreamingFilter 20-450 Hz -> Montage (mono/CAR/bipolar) -> Windower 200 ms / 50 ms hop]
        v
[Decoder: features -> classifier -> WindowDecision(label, confidence, t_window_end, t_decided)]
        v
[InteractionManager: DISARMED -> ARMED (deliberate activation) -> ENGAGED (clutch); confirmation, refractory, timeout,
                     SAFE STOP emitted in the same update as clutch-release detection]
        v
[ActionDispatcher: disabled (default) | dry_run | enabled (allow-listed non-destructive handlers only)] -> feedback
        v
[Logs: commands, latencies (A4/A5/A6), state changes] -> E1 results -> gates.evaluate() -> gate report
```

## Modules
| module | responsibility | key guarantees |
|---|---|---|
| `rt.streams` | `StreamInfo`, `Block`, `RingBuffer`, `ClockSync`, `now_ns` | sequence-gap counting; monotonic host clock; lower-envelope device→host fit (offset, drift, transport delay) |
| `rt.sources` | `ReplaySource`, `synthetic_emg` (labelled synthetic), `DeviceAdapter` protocol, optional LSL inlet | adapters never energise the body; replay can run as fast as possible or in real time |
| `rt.recorder` | `emg-session@2` writer (M10) / `@1` and `@2` reader | raw monopolar data preserved; refuses repository paths; required consent/environment metadata |
| `rt.pipeline` | `StreamingFilter`, `Montage`, `Windower`, `EmgDecoder`, `Pipeline` | causal (equal to offline forward filtering; block-size independent windowing), compute time per block recorded |
| `rt.interaction` | `InteractionManager`, `InteractionConfig`, `Command` | no command before deliberate activation; rest/low confidence never act; stop on release in the same call |
| `rt.actions` | `ActionDispatcher` | default `disabled`; allow-list of non-destructive commands; no built-in OS input injection; latency logging |
| `sensing.gates` | gate evaluator | exact intervals; per-participant breakdown; "demonstrated" only from interval bounds |

## Threading model (rig PC; to implement with the chosen device)
1. **Acquisition thread:** reads the device adapter, timestamps blocks on receipt, pushes to the recorder and a lock-free
   queue. Never blocks on processing.
2. **Processing loop:** drains the queue, runs the pipeline and interaction manager, dispatches commands. A late processing
   loop drops windows (logged), never acquisition data.
3. **UI/feedback thread:** the live viewer and the feedback display. Feedback calls from the dispatcher are non-blocking.

## Latency budget (approved gates in bold)
| segment | budget | measured so far |
|---|---|---|
| sensor → host (transport, BLE connection interval) | ≤ 50 ms | to measure on the rig (`ClockSync` transport delay) |
| window + decision (200 ms window, 50 ms hop, 3-window confirmation) | 150–300 ms onset → recognition (reported, not gated) | replay: onset → command median 0.25–0.37 s (spliced GRABMyo) |
| **recognition → local action executed, p95 ≤ 200 ms (A4)** | ≤ 10 ms | < 0.1 ms in software (replay) |
| **recognition → feedback rendered, p95 ≤ 200 ms (A5)** | ≤ 50 ms incl. display | < 0.1 ms software part (replay); display latency to measure |
| **detected clutch release → stop executed ≤ 100 ms (A6)** | ≤ 10 ms | < 0.1 ms in software |
| clutch release (physical) → release detected | reported | ≈ one hop (50 ms) + label change inside the window |

## Failure handling
- Sequence gap or transport stall > 100 ms → DISARM and STOP continuous actions (to implement with the device adapter).
- Channel quality loss (flat/saturated/contact loss) → DISARM, notify via feedback.
- Decoder confidence below threshold → no action.
- External action dispatch is always reversible/non-destructive in E1.

## What the replay already showed (software, not evidence)
- The chain runs block by block with < 0.25 ms compute per 10 ms block (p95) on this container.
- A naive interaction layer on a classical decoder produces hundreds of wrong-label commands per hour of spliced holds (≈ 780/h
  cross-day, ≈ 380/h calibrated). Rejection thresholds, confirmation logic and vocabulary design are E1b work items. The
  accidental-action gate cannot be approached by classifier accuracy alone.
