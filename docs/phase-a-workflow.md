# Phase-A recording workflow (M7)

Two developer sessions (A, B) recorded with the existing smartphone, processed locally. **Status: PHASE-A PENDING** until the
recordings are supplied; no Phase-A outcome is reported before then. Evidence level of everything below: **R1**
(monocular estimated landmarks): no anatomical accuracy and no accurate depth reconstruction is claimed.

Recording instructions: `docs/pilot-capture-instructions.md` (set-up, task list, 3 repetitions). Tool: `python/tools/phase_a.py`.

## 1. Storage (private, never in the repository)

```
~/gesture-os-private/            (or $GOS_PRIVATE_ROOT / --private-root; the tool refuses a path inside the repository)
  A/ raw/<video>  meta.json  annotations.json  detections.json  session.json  quality.json  fit.json  handlab_sequence.json  report.md
  B/ ...
  compare_A_B.md / .json
```
Raw video stays in `raw/` (delete it after processing if the retention decision says so; `meta.json` keeps its SHA-256).

## 2. Steps

| step | command | output | notes |
|---|---|---|---|
| 1 import | `phase_a.py init --session A --video take.mp4 --hand right --dominant-hand right --device "<phone model>" --fps 30 --resolution 1920x1080 --scale-mm 100 --locked` | `meta.json` (camera metadata, scale reference, hash) | camera intrinsics `null` unless a checkerboard calibration is added (`camera.calibration_file`) |
| 2 label | write `notes.txt` with one line per window: `<task> <rep> <start> <end>` (seconds or m:ss), then `phase_a.py annotate --session A --notes notes.txt` | `annotations.json` | task keys as in the capture instructions; overlapping or unknown windows are rejected |
| 3 detect | `phase_a.py detect --session A --model hand_landmarker.task` (`--mirrored` only for a selfie video) | `detections.json` | MediaPipe 1.2.2 + pinned model (SHA-256 recorded); needs `mediapipe`, `opencv-python` |
| 4 process | `phase_a.py process --session A` | session, quality, fit, Hand Lab sequence, report | see §3 |
| 5 repeat for B | steps 1–4 with `--session B` on another day | | same set-up as far as possible |
| 6 compare | `phase_a.py compare --a A --b B` | `compare_A_B.md` | see §4 |
| status | `phase_a.py status` | prints PHASE-A PENDING or the steps done | |

## 3. What `process` produces

- **Reference session** (`gesture-os/reference-session@1`): estimator world landmarks re-expressed in the GOS palm frame
  (left hand: explicit reflection), validity per frame, the protocol contact label, camera metadata and `not_observed`.
- **Failure and occlusion report** (`quality.json`, `report.md`): per task — valid-frame fraction, longest dropout, 10th
  percentile detector score, hold jitter (mm/frame), thumb–index tip distance; flags for low detection (< 80 %), dropouts
  > 0.5 s, low scores (< 0.6) and jitter > 5 mm/frame; handedness mismatches and timing gaps for the whole video.
- **Anatomical frame conversion**: palm frame from landmarks 0, 5, 9, 17 (+X radial, +Y distal, +Z palmar).
- **GOS-Hand-1 fit** (`fit.json`): canonical model, per-chain length scales, per-frame root, every 5th valid frame; landmark
  RMSE to the estimator landmarks.
- **Unobservable joint parameters**: identifiability from the observation rows only (priors excluded); joints identifiable in
  < 50 % of frames are listed and set to `null` in the Hand Lab export. Not observed by design with one camera: depth beyond
  the estimator prior, thumb axial rotation, contact-surface orientation, contact occurrence.
- **Hand Lab**: `handlab_sequence.json` (`gesture-os/pose-sequence@1`, provenance `real`, R1 note) — open it in the Hand
  Lab's Dataset tab (Load file).

## 4. Session-to-session comparison

Per task and observable joint: median fitted angle of each repetition, session medians A and B, the difference B − A and the
within-session repetition sd; chain length-scale ratios; differences larger than twice the within-session sd are listed.
Differences can come from the estimator, camera placement, lighting or the hand itself; they are not anatomical changes.

## 5. Reporting rule

Until both recordings are processed the milestone reports **PHASE-A PENDING**. After processing, only the generated reports
are summarised (R1); the private files are not uploaded unless the developer decides otherwise.
