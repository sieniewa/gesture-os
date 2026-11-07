# Self-recorded camera pilot: capture instructions (M4, draft v0.1)

Companion to `docs/pilot-protocol.md` (ethics, consent and data minimisation remain normative there). Approved scope:
an **existing smartphone camera** plus an optional second existing camera. **No new wearable sensors or electronics.**
Output evidence level: **R1** (markerless estimates), never automatically R2.

## 0. Before anyone is recorded

| step | who | done when |
|---|---|---|
| Phase A: one participant (the developer) for pipeline debugging and calibration usability | developer | — |
| Phase B: 3–5 consenting volunteers **only after** the protocol and an ethics/privacy review | project owner | written approval stored outside the repository |
| Consent form version, retention period and deletion procedure fixed (`pilot-protocol.md` §consent) | project owner | `consent.form_version` and `retention_until` known |
| Decide whether raw video is kept. Default: **no**: extract landmarks on the capture device, then delete the video | project owner | recorded in the session file |

## 1. Equipment and set-up

- Phone on a tripod or stand, 0.5–0.8 m from the hand, landscape, 1080p, **≥ 30 fps, fixed focus and exposure** (lock
  AE/AF), no beauty or stabilisation filters, even diffuse light, plain matte background.
- Optional second camera at about 60–90° to the first. Synchronise with a visible event (a sharp hand clap or a phone
  flash in both views) at the start and end of each recording.
- **Scale reference:** a printed checkerboard (known square size, e.g. 25 mm; check with a ruler and record the measured
  value) or a ruler in the plane of the hand at the start of each session.
- **Camera calibration (when possible):** 15–20 checkerboard views covering the image, per camera and session, without
  changing zoom or focus afterwards. Record the calibration file hash in the session.
- Keep the face out of frame. Remove rings and watches (they also confuse the estimator).

## 2. Session metadata (gesture-os/reference-session@1)

`session_id`, `participant_code` (pseudonym), `protocol_version: pilot-capture-0.1`, date, **hand recorded (left/right)**
and **dominant hand**, camera models and settings, frame rate, calibration (method, uncertainty or "none"), scale
reference measured value, estimator name and exact version (e.g. MediaPipe Hands version and model complexity), and the
consent block. **No names, birth dates, contact details or face images.**

## 3. Tasks (each with 3 repetitions; whole protocol in 2 sessions on different days)

| # | task | instruction | reference task id |
|---|---|---|---|
| 1 | neutral | hand flat, fingers together, palm facing the camera, 3 s | `neutral` |
| 2 | relaxed | let the hand hang relaxed, 3 s | `relaxed` |
| 3 | independent finger flexion | each long finger: slowly fully bend and straighten, others still | `finger_flexion` |
| 4 | MCP spreading | spread all fingers maximally, then close, 3× | `finger_spread` |
| 5 | thumb flexion | thumb sweeps across the palm toward the little-finger base and back | `custom` (label `thumb_flexion`) |
| 6 | thumb palmar abduction | thumb moves away from the palm, perpendicular to it | `thumb_palmar_abduction` |
| 7 | pulp pinch, thumb–index and thumb–middle | pad-to-pad, light contact, hold 3 s | `pinch_pulp` |
| 8 | tip pinch, thumb–index | tip-to-tip, nails nearly opposed, hold 3 s | `pinch_tip` |
| 9 | lateral (key) pinch | thumb pad on the radial side of the index finger, hold 3 s | `pinch_lateral` |
| 10 | thumb–ring and thumb–little opposition | pad-to-pad, hold 3 s | `thumb_opposition` |

Before each hold, an operator note marks start and end (or press a key on a laptop logger), so that frames can be labelled
`hold` / `transition`.

## 4. What gets stored per frame

- `t_ns` (integer, increasing): device timestamp, converted to ns.
- 21 landmarks **only as the estimator outputs them**, with per-landmark validity. Occluded or low-confidence points are
  **null**, never interpolated in the stored file.
- `pose_valid` and an occlusion flag per finger (operator or estimator confidence).
- Contact: `{"type": "pulp"|"tip"|"lateral"|"none", "method": "protocol_instruction"}`. This is what the person was asked
  to do, **not** an observed contact. A contact seen in the video is `observed_video`, with confidence.
- Labels: observed (estimator output) vs inferred (anything computed afterwards, for example model fits).

## 5. Processing and quality checks

1. Run the estimator; store landmarks and the estimator version.
2. With two calibrated cameras: triangulate and keep reprojection error per frame. With one camera: keep image-plane
   coordinates and the estimator's relative depth, and label depth as estimator-derived.
3. Checks (reported, not silently fixed): fraction of invalid landmarks per task; frames with implausible angles (e.g.
   interior angle < 30°); bone-length variation over the session (should be near-constant); left/right mix-ups.
4. Fit GOS-Hand-1 with `gesture_os.fitting` (canonical, or Bc_eff/Ec_eff with only identifiable parameters). Report
   residuals and `std_from_data`, train/test split by **session** (session 1 trains, session 2 tests).
5. Repeatability: compare session 1 and session 2 per task (same metrics as `docs/reports/m4-rgbhjk.md`).

## 6. Retention and deletion

Raw video is not kept by default. If kept, it stays encrypted and off-repository with a deletion date. Withdrawal: delete
the participant's files and derived sessions, and record only the pseudonym and the deletion date. The repository never
contains participant recordings: only code, synthetic examples, and public-licence dataset subsets.
