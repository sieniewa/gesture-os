# ADR-001: platform interfaces. Audit and minimal changes (M14)

**Status:**

- The audit and the two small code changes are DONE (behaviour-preserving, tested).
- Proposed interfaces are **PROPOSED**, deferred to the generation where they become necessary. Owner/architect approval is
  needed before any of them is implemented.
- GOS-Hand-1 is unchanged.

## 1. Context

The directive (M14 §2) asks for a clear separation of six layers. The interaction engine must not depend on one sensing
technology or on 20-DOF hand reconstruction. Six conceptual interfaces were proposed. This record maps them to what already
exists, names the gaps that would actually block a future upgrade, and changes only what is cheap, safe and needed now.

## 2. Audit: existing code per layer

| layer | existing code | assessment |
|---|---|---|
| 1 acquisition | `rt/sources.py` (`Source`, `DeviceAdapter` protocol, `ReplaySource`, synthetic), `rt/pieeg_import.py`, `bench/pieeg_capture/`, `rt/recorder.py` (`emg-session@2`) | Good. The adapter protocol is device-neutral (`StreamInfo.kind`: emg, imu, marker, reference, audio). The recorder is EMG-centric in its placement validation, which is correct for sEMG and does not block other kinds |
| 2 sync, preprocessing, quality | `rt/streams.py` (`Block`, `ClockSync`, `RingBuffer`), `rt/skew.py`, `rt/sync.py`, `rt/pipeline.py` (`StreamingFilter`, `Montage`, `Windower`), `rt/layout.py`, `rt/bench.py` | Good separation. Signal quality is computed in the bench analysis and gates, but **there is no per-block quality/validity field**. Gap Q1, deferred to G1 |
| 3 recognition, personalization | `rt/pipeline.py` (`EmgDecoder`, `Pipeline`), `sensing/calibration.py` (`CalLDA`, `adapt`, `recognition_status`), `sensing/rejection.py`, `rt/release.py`, `rt/safeguards.py` (open-set, motion and rest gates) | Works for the placeholder decoder. **There is no persisted user profile and no model-compatibility key.** Gap P1, deferred to G2 |
| 4 intentional interaction, safety | `rt/interaction.py` (`InteractionManager`, `InteractionConfig`, `force_disarm`), `rt/activation.py`, `rt/bounded.py` (`C1Guard`), `sensing/safety_gate.py`, `sensing/hgates.py`, `rt/e1b_gate.py` | Sensor-agnostic in logic. **Before M14 it imported EMG decoder code** through `pipeline.WindowDecision` and (for the dispatcher) `safeguards.e1b_permitted`. Fixed in M14, see §4 |
| 5 semantic commands, routing | `rt/actions.py` (`ActionDispatcher`, non-destructive allowlist, `require_bounded`), `bounded.C1_ALLOWED` | **There is no semantic layer.** Gesture labels map straight to device actions (`gesture_actions: label → "scroll_down"`). There are no per-target capabilities. Gaps S1/S2, deferred to G2/G3 and driven by product experiments |
| 6 applications, SDKs | none | Correct for now. Nothing should be built before a receiver and a vocabulary exist |
| hand model (separate) | `kinematics.py`, `spec/hand_model.json`, `schema.py` (`PoseFrame`, null = unavailable), `effective_axes.py`, fitting | Not imported by layers 4–5 (now enforced by a test). Optional joint estimates can join the motor state later without touching the interaction layer |

## 3. Proposed interfaces vs what exists

| proposed interface | exists today as | genuine gap | decision |
|---|---|---|---|
| **SensorFrame** | `StreamInfo` (kind, channels, rate, units, dtype/scale, clock) + `Block` (device timestamps, host receive time, block and per-sample sequence numbers) + session metadata (device `config_id`, montage, clock-sync fits) + `sync.acquisition_scope` | **Q1:** no per-block validity/quality flags (lead-off, saturation, dropout, sync status) travelling with the samples | **Defer to G1.** Define Q1 from the failure modes the real bench shows (T1–T14), not in advance. The `emg-session@2` storage already keeps everything needed to compute quality offline |
| **MotorState** | `WindowDecision` (label, confidence, probabilities, device/host times; reject label = unknown; `None` = no decision) + `PoseFrame`/`PoseSequence` for optional joints (null = unavailable) + identifiability reports | No single record combining gesture hypotheses, optional joints and observability. Today only one producer exists (the EMG window classifier) | **Keep `WindowDecision` as the G1–G2 MotorState.** Introduce a versioned `motor-state@1` only when a second producer exists (pose regression, ring, IMU fusion). Done now: moved to the sensor-agnostic `rt/decision.py` |
| **IntentEvent** | `Command` (kind, name, timestamps, label, confidence, `params` with bounds) + manager events (pending, cancelled, force_disarm) + dispatcher log outcomes + `C1Guard` audit log | **S1:** `Command.name` is a device action, not a semantic operation (activate, select, navigate, adjust, confirm, cancel). Cancellation and confirmation exist as events, not as fields | **Defer to G2/G3.** Add a semantic operation vocabulary and a label → operation → target-action binding **after** Workflow A/C experiments choose the vocabulary (`product-experiments.md`). The bounded `params` already carry magnitudes |
| **InteractionSession** | `InteractionManager` state (DISARMED/ARMED/ENGAGED), timeouts, `force_disarm`, `require_release_detector`, `C1Guard`, `interaction_config_id`, `interaction_mode_after_calibration` (shadow) | **S2:** no active target or per-target permissions; one global dispatcher mode | **Defer to G3.** Needed only with more than one receiver |
| **DeviceCapability** | dispatcher allowlist (`NON_DESTRUCTIVE_EXAMPLES`), `C1_ALLOWED` (unit, cap), handler registry, E1b gate | No per-device declaration of supported actions, feedback and failure behaviour | **Defer to G2.** The first receiver (E1b, needed for receiver-side A6) defines it; one receiver does not need a capability negotiation |
| **UserMotorProfile** | `CalLDA` + `adapt`, calibration classes, `recognition_status`, placement metadata, `data_provenance` checkpoints (training datasets, environment) | **P1:** no persisted, versioned profile; no compatibility key linking a profile to device config, layout and decoder version | **Defer to G2.** Its content depends on real re-donning data (P2, RD2). Requirement recorded now: any profile must store `device_config_id`, `layout_id`, decoder/feature version and the calibration data provenance, so it can be refused rather than silently misapplied after an upgrade |

## 4. Changes made in M14 (minimal, behaviour-preserving)

1. **`WindowDecision` moved** from `rt/pipeline.py` (EMG decoder module) to `rt/decision.py`. `pipeline.WindowDecision` is
   the same class (re-export), so every tool, test and stored path keeps working.
2. **The E1b gate check moved** (`E1B_SCHEMA`, `E1B_CHECKS`, `e1b_permitted`) from `rt/safeguards.py` to `rt/e1b_gate.py`,
   unchanged and re-exported from `safeguards`.

   Why: the dispatcher imported the gate from `safeguards`, which imports EMG feature code (`td_features`). With both moves,
   the interaction and command modules (`decision`, `interaction`, `bounded`, `actions`, `activation`, `e1b_gate`) no longer
   import acquisition, EMG processing, timing or hand-model code, directly or transitively.
3. **Enforcement:** `python/tests/test_m14_layering.py`.
   - A static import-closure check fails if any of those modules starts importing a sensor-specific or hand-model module.
   - A second test confirms the re-exports are identical objects.

No interface, schema, stored format, threshold or behaviour changed. Nothing new was built (no SDK, no framework).

## 5. Upgradeability: what is and is not claimed

**Expected to survive a sensor or decoder change** (by design):

- layers 4–5;
- `emg-session@2` storage (streams of any kind; raw counts with scale);
- the gate evaluators;
- the statistics plans;
- C1;
- GOS-Hand-1 and its tooling.

**Not claimed:**

- that electrodes, layouts, housings, analog front-ends or trained models can be reused across hardware generations;
- that a decoder trained on one layout transfers to another;
- that a user profile carries across devices.

Each of these needs re-measurement, and usually redesign or retraining.

## 6. Consequences and follow-ups (each needs approval when its generation starts)

| id | follow-up | trigger |
|---|---|---|
| Q1 | per-block quality/validity fields in `Block` and `emg-session@3` (backward-readable) | G1 bench data shows which failures occur |
| S1 | semantic operation vocabulary + binding layer | Workflow A/C pilot selects the vocabulary (G2) |
| S2 | target/permission model in the session | second receiver (G3) |
| P1 | versioned `UserMotorProfile` with compatibility key | P2 re-donning data (G2) |
| M1 | `motor-state@1` | second motor-state producer (G4) |
