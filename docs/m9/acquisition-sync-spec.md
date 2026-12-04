# Data acquisition and synchronisation specification (gesture-os/emg-session@1)

> M10 update: the recorder now writes `gesture-os/emg-session@2` (int32 raw counts + `scale_to_units`, per-sample sequence
> numbers, rx triples, `contact` field, placement validation, wear gate); `@1` sessions remain readable. See
> `docs/m10/electrode-layout-spec.md` and `python/gesture_os/rt/recorder.py`.

Implemented by `python/gesture_os/rt/recorder.py` (writer/reader) and `python/gesture_os/rt/streams.py` (blocks, clock sync).
Recordings are stored **outside the repository**; the recorder refuses repository paths.

## 1. Session directory
| file | content |
|---|---|
| `session.json` | schema, session_id, participant_code (pseudonym), consent_form_version, data_environment (`product` or `research-noncommercial`), device (class, firmware, configuration incl. gain/rate/lead-off settings, power), montage (rings, electrode positions, reference/bias sites, band rotation/offset photo ids), protocol (E1a/b/c stage, block list), streams (rate, units, dtype, channel labels), clock_sync fits, samples written |
| `<stream>.f32` | float32 little-endian samples (n, C) in physical units (µV for EMG; m/s², rad/s for IMU) |
| `<stream>.t.i64` | int64 device timestamp (ns) per sample |
| `<stream>.rx.i64` | (block start index, host receive time ns) pairs, for clock fitting and transport-delay audits |
| `events.jsonl` | markers, prompts (cue shown, cue id), labels, sync events, interaction state changes, commands (outcome, latencies), feedback, quality flags, notes |

## 2. Channel naming and montage
- EMG: `R1E1..R1E8` (ring 1 = distal, electrodes numbered clockwise from the dorsal midline when looking from the hand) and
  `R2E1..R2E8` (ring 2, 20 mm proximal). Plus `REF` (site recorded) and `BIAS` (site recorded).
- IMU: `ax, ay, az, gx, gy, gz` in the band frame (x along the forearm toward the hand, z out of the band's outer surface,
  y = z × x). Mounting orientation is recorded.
- Derived montages (bipolar `R1Ei−R2Ei`, ring CAR) are computed in software (`rt.pipeline.Montage`) and never overwrite the
  raw monopolar data.

## 3. Clocks and synchronisation
- **One device clock per acquisition device**; EMG and IMU on the same device share it (requirement H12). A second device
  (Design B's IMU node) must record a common hardware pulse train (e.g. 1 Hz) on both devices.
- Host time is `time.perf_counter_ns()` (monotonic). Device→host mapping: `ClockSync` lower-envelope fit of
  (device time, host receive time) pairs over **≥ 5 minutes**. Offset, drift (ppm) and transport delay (median/p95) are
  stored in `session.json`.
- **Reference video** (R1, the Phase-A pipeline): an LED flash or a tap visible to the camera and recorded as an EMG/IMU
  event at the start and end of each block. Video time is mapped linearly between the two events.
- **Prompts:** the cue display time (host clock) is logged. Gesture onset in the data is labelled from the signal and the
  video, never assumed from the cue.

## 4. Data integrity
- Every block has a sequence number. A gap is logged as an event and the missing samples are **not** interpolated in raw
  data. Processing may mark windows invalid.
- Per-block receive time is retained, so transport jitter can be audited.
- Quality flags per channel: saturation, flat line, 50/60 Hz power ratio, RMS at rest.

## 5. Labels and annotations
- Stage/block/cue structure follows `e1-protocols.md`; labels are `gesture_id`, `repetition`, `posture`, `activity`
  (e.g. typing, walking, carrying), and `donning_id` (incremented on each re-wear).
- Background-activity periods are labelled as **no-gesture** with their activity type. Every detected command during them
  is a candidate false action and is reviewed against the video.

## 6. Provenance
- `data_environment` must match a manifest (`spec/data_manifests/product.json` for Gesture OS E1 recordings).
- Any model trained on sessions is registered in `spec/data_manifests/checkpoints.json`; `gesture_os.data_provenance`
  checks consistency.
