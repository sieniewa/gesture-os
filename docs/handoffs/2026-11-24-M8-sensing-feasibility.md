# Engineering handoff — M8: sensing architecture feasibility (2026-11-24)

Branch `m8-sensing-feasibility` (from `main`; M7 PR left untouched). Canonical GOS-Hand-1 unchanged (0.5.0). **No component
selected or purchased; no wearable inference model trained.** Main report: `docs/reports/m8-sensing-feasibility.md`.

**Implemented**
- `research/m8/evidence.json`: 25 sources across sEMG, acoustic, EIT, ultrasound, optical and rings. Each records URL,
  verification level, data licence, protocol, and claims tagged measured / paper claim / estimate / hypothesis.
- `research/m8/assessment.json`: 10 architectures (6 single, 4 fusion) × 9 criteria, scores with ranges and evidence ids;
  observability matrix (demonstrated vs theoretical); 5 explicit weight profiles.
- `gesture_os/sensing/scoring.py` + `tools/m8_sensing_scoring.py`: traceability validation, weighted scores, Monte Carlo
  sensitivity (weights and score ranges), leave-one-criterion-out, global random weights → `docs/reports/m8-sensing-matrices.md`.
- `gesture_os/sensing/emg_baseline.py` + `tools/m8_grabmyo_baseline.py`: numpy-only TD-feature/LDA baseline and WFDB reader;
  hardware-free cross-day/cross-user experiment on GRABMyo (commercially usable).
- `tools/m8_ring_observability.py`: which GOS-Hand-1 joints a tracked ring can identify (R0).
- Datasets registered in `spec/datasets.json` with commercial-use status. Environment: arxiv.org, physionet.org,
  ninapro.hevs.ch and pmc.ncbi.nlm.nih.gov added to the allowed hosts (approved) to read primary sources.

**Verified**
- `tests/test_m8_sensing.py` (11) passes. Local: Python 414 passed, browser 276 passed, fixtures fresh, typecheck and build OK.
- GitHub Actions: run #61 (push) success; run #62 (pull_request) failed on attempt 1 and succeeded on attempt 2.
  The failure was pre-existing fixture-freshness noise unrelated to M8: `normal_opposition_error_rad` differs by ≤ 2.1e-8 rad
  between runners (acos near 0 amplifies float rounding). It should be fixed separately, e.g. with an angle tolerance for
  that field in the freshness check.

**Key results**

1. Evidence comparison (no cross-paper ranking of numbers):
   - sEMG has the deepest evidence: emg2pose held-out user 12.2° / 15.8 mm; Kaifosh 2025 generic gestures 0.88/s.
   - Acoustic (EchoWrist) reaches 4.81 mm only with 36 min of user data (12.2 mm user-independent), against MediaPipe labels.
   - Ultrasound falls from R² 0.69 to ~0.3 after repositioning (2 subjects).
   - EIT has gesture classification and wrist regression only.
   - Optical gives 8.8–9.8° from the wrist, occlusion-limited.
   - Rings: 4.4 mm dynamic accuracy (AuraRing).
2. Measured here (GRABMyo, 10 participants, 12 wrist channels, 8 gestures): within-day 93.8 %, after re-donning 74.4 %,
   + one trial per gesture 88.8 %, new user 63.0 %.
3. Observability:
   - Static holds are weak for sEMG.
   - MCP abduction is nowhere demonstrated for wrist-only sensing.
   - Rings make the joints proximal to them geometric: index ring 4/22 joints, thumb ring 5/22, five rings 13/22.
   - PIP, DIP and thumb IP are never identifiable from proximal-phalanx rings.
4. Datasets: the only pose-labelled wrist-sEMG data at scale is non-commercial. GRABMyo and Hyser are commercially usable.
   Ninapro has no stated licence. Acoustic, EIT, ultrasound and wrist-optical have no public raw data.
5. Scoring:
   - V1 controller → sEMG band (P(rank 1) 0.68);
   - Full tracking → sEMG + EM ring (0.52) vs sEMG band (0.43);
   - under random weights only sEMG (0.67) and acoustic (0.30) ever rank first.

**Shortlist.**
- (1) Dry multichannel sEMG band + band IMU (first test).
- (2) Active acoustic band (alternative).
- Full path: add an EM ring after E1.

**First experiments:** E1 sEMG V1 feasibility, E2 acoustic with a calibrated reference, E3 ring add-on (report §7). Rejection
conditions are in report §8.

**Limitations**
- Several sources were read only as abstracts or excerpts (Kaifosh full text: HTTP 403; FingerTrak and MIT ultrasound:
  secondary only).
- Scores are judgements and favour well-studied modalities.
- The GRABMyo baseline uses static holds and a classical pipeline; it does not test deep generic models.

**Architecture decisions (PROPOSED):** keep the V1 controller and Full tracking separate; define V1 gestures on observable
dynamics; use only commercially usable data for product work.

**Questions for ChatGPT**
1. Approve sEMG band + IMU as the first physical test (E1), with the active acoustic band as the alternative?
2. Provide the approved thresholds for I07 (unintended actions), I01/I02 and the battery/comfort NFs, so the E1 pass criteria
   can become gates.
3. Approve a licence-clean data plan (own pose-labelled recordings with a calibrated reference; non-commercial sets isolated
   to research)?
4. Is a second wearable (ring) acceptable for the Full system given the measured gains are only for ring-proximal joints?
5. May emg2pose (non-commercial) be used in an isolated research environment to benchmark model architectures?

**Next milestone:** M9 decision gates G1–G4 (report §11).
