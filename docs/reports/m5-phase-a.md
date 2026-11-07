# M5 Phase-A developer self-capture — recording report

**Status: NOT RECORDED. The blocker is practical and is documented here.** The engineering session runs in a cloud
container with no camera and no access to the developer's phone. The recording has to be made by the developer (the
user) on existing equipment. No volunteers have been recruited (not authorised before the consent/privacy/ethics review).

## What is ready and verified

| item | status | evidence |
|---|---|---|
| Capture instructions (tasks, framing, scale reference, calibration, metadata, retention) | ready | `docs/pilot-capture-instructions.md` |
| Processing tool: video → MediaPipe Hand Landmarker → `gesture-os/reference-session@1` (R1) → optional canonical fit | ready | `python/tools/process_capture.py`, `python/gesture_os/capture.py` |
| MediaPipe runtime in this environment | verified | mediapipe 1.2.2; model `hand_landmarker.task` float16 v1, SHA-256 `fbc2a300…7cde1`; a 15-frame blank test video runs end to end with 0 detections, as expected (a software check, **not** a recording) |
| Conversion logic | tested (R0 synthetic) | `python/tests/test_capture.py`: frames without a detection, or with the wrong hand, are kept as invalid (never interpolated); the palm frame is invariant to camera pose; a left hand maps to canonical right coordinates by explicit reflection; contact = protocol instruction only |
| Evidence labelling | implemented | single-camera sessions are `monocular_markerless` / R1; `reference_source.not_observed` lists depth beyond the estimator prior, thumb axial rotation, contact-surface orientation and contact occurrence; the video is hashed, not stored |

## What the developer needs to do (≈ 20 minutes)

1. Record two takes on different days following `docs/pilot-capture-instructions.md`, with 3 repetitions of each task:
   open/relaxed, independent finger bending, finger spreading, thumb flexion, thumb palmar abduction, thumb–index and
   thumb–middle pulp pinch, tip pinch, lateral pinch, thumb–ring and thumb–little opposition. Rear camera, fixed
   exposure and focus, at least 30 fps, checkerboard or ruler in the hand plane, face out of frame.
2. Write an annotation file per take (task, repetition, start_s, end_s), for example from a notes list made while
   recording.
3. Upload the video(s) and annotation file(s) to the session. Then run, for example:
   `python tools/process_capture.py --video take1.mp4 --annotations take1.json --hand right --model hand_landmarker.task --session-id PA-0001 --participant P-DEV-01 --fit --out pa_0001.json`.
   The raw video stays outside the repository. Only the derived R1 session (and only if the developer consents) is
   committed.

## What Phase A will and will not show

It tests capture usability, the validity and occlusion rates per task, and fitting behaviour on real single-camera data
(R1). It cannot provide population-level accuracy, independent depth, thumb axial rotation or contact-surface orientation.
