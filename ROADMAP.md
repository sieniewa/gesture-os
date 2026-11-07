# Roadmap

Software-only phase. No hardware selection, no sensor-model training.

## M0 — Persistent foundation ✅ (v0.3.0)
Repository, shared model spec, Python reference, browser Hand Lab, parity tests, CI.

## M1 — Model validation against GOS-Hand-1 (next)
- Ingest the GOS-Hand-1 parameters (segment lengths, joint limits, base positions, thumb axes) into `spec/hand_model.json`.
- Replace placeholder thumb CMC axes with literature-backed or measured axes; document sources.
- Add an anatomical validation report (`docs/reports/`), e.g. ROM envelopes, opposition reach, against reference data.
- Calibration: per-user segment lengths from measurements; scale-only fallback.

## M2 — GOS-Bench-1 evaluation pipeline
- Implement benchmark protocol definitions (splits, alignment modes, metrics incl. PCK, per-finger and per-joint breakdowns).
- Experiment manifests (config + data hash + code version) and reproducible report generation.
- Rigid / scale alignment options (Procrustes) reported separately from wrist-relative metrics.

## M3 — Real dataset adapters
- Optical ground truth adapters (e.g. MediaPipe/mocap exports) with IK to joint angles plus uncertainty.
- Public hand-pose datasets via adapters (licence permitting); strict provenance labelling.

## M4 — Gesture layer prototyping (I01–I08 aligned)
- Gesture vocabulary playback and labelling, activation and cancellation simulation, Privacy Lock state visualisation.

## Open technical debts
- Inverse kinematics (landmarks → joint angles) not implemented.
- Uncertainty is displayed per joint but not propagated to landmark covariance.
- Python desktop viewer not reconstructed (browser lab supersedes it; confirm this is acceptable).
