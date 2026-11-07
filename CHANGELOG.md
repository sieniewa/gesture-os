# Changelog

All notable changes. Model version = `spec/hand_model.json:model_version`.

## [0.3.0] — 2026-11-07
First persistent-repository version. **Reconstructed, not migrated**: the v0.2 Hand Lab ZIP was not
available, so everything below was re-implemented from the written v0.2 feature description.

### Added
- `spec/hand_model.json`: a single data-driven kinematic specification shared by Python and TypeScript
  (joint order, limits, rotation conventions, chains, segment lengths, landmark indexing, presets, ring mount).
- Python SDK `gesture_os`: forward kinematics with explicit forearm/palm/finger/ring frames, handedness mirroring,
  calibration (uniform scale and per-chain segment-length override), root pose; canonical JSON schemas
  (`pose-sequence@1`, `pose-comparison@1`) with provenance and per-joint status and uncertainty; metrics (joint MAE, MPJPE,
  fingertip error); synthetic sequence generator; dataset adapter interface (canonical JSON, MediaPipe landmarks).
- Fixture generator producing FK parity fixtures (71 cases), metric fixtures and the synthetic sample dataset.
- Browser Hand Lab (Vite/React/TS/Three.js): 3D skeleton with orbit/pan/zoom, world axes, palm, ring and joint frames,
  landmark indices and labels, trajectories, left/right/both hands, 20 + 2 joint controls with numeric values (deg/rad),
  presets (Open, Fist, Point, Pinch, Spread), Neutral and Reset, dataset explorer (load, step, play/pause, speed, scrub),
  reference-vs-prediction overlay, per-frame and pooled metrics with sparkline, provenance and validity display,
  JSON export (pose, landmarks, evaluation, dataset).
- Tests: 48 pytest (geometry/conventions incl. thumb opposition reachability, mirroring, wrist transform, missing data,
  metrics, schema, fixture freshness) and 80 vitest (FK parity, metric parity, schema, conventions).
- CI workflow, CLAUDE.md, ROADMAP.md, REQUIREMENTS.md, docs/kinematics.md.

### Not carried over from v0.2 (yet)
- Python desktop 3D viewer: replaced by the browser Hand Lab.
- Any v0.2-specific geometry values, dataset formats or the reported "24 tests": unverifiable without the original source.
