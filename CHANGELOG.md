# Changelog

All notable changes. Model version = `spec/hand_model.json:model_version`.

## [0.4.0] — 2026-11-07 — M1: GOS-Hand-1 baseline migration
Implements "Architecture Clarifications for Claude Code M0" (ChatGPT). Status of each item: `docs/DECISIONS.md`.

### Changed (breaking for array-ordered joint data; name-keyed JSON unaffected)
- Joint order now matches the approved legacy IDs q00–q19 / w00–w01: thumb CMC abduction is index 0, CMC flexion index 1.
- Geometry: legacy v0.2 segment lengths and coordinate-converted base positions; legacy thumb neutral direction.
- Thumb CMC axes corrected (PROPOSED): flexion about the palm normal (in-plane, ulnar), abduction about d × Z (palmar).
  Thumb MCP/IP flexion now parallel to CMC flexion (PROPOSED, from reachability study).
- Wrist order (PROPOSED): R = Rz(−radial_dev) · Rx(flexion), previously Rx · Rz.
- Left-hand frames are reported as explicit reflections (det −1) instead of conjugated rotations.
- Ring frame renamed `R`, no longer hard-coded to the index finger; only produced for an explicit hypothetical mount.
- Presets re-solved for the new thumb; Pinch is geometric contact only (documented as non-natural posture).

### Added
- `visualization_bounds` (legacy slider limits, UI only) and `anatomical_bounds` (null = UNDECIDED) per joint.
- Proposed GOS-Bench-1 metrics `gos-bench-1-proposed-v1` alongside the unchanged `gos-handlab-legacy-v0`: MPJPE over
  landmarks 1–20 (frame → session; participant-macro via `evaluate_benchmark`), pooled, median and P95, PCK@5/10/20/25
  (conditional and end-to-end), PCK-AUC 0–50 mm, landmark and joint coverage, per-finger fingertip error, PA-MPJPE
  (diagnostic), bone-length consistency, thumb opposition error.
- `participant_id` and `session_id` on pose sequences.
- Browser: legacy q-IDs on sliders, bounds disclaimer, hypothetical ring-mount selector, chirality display,
  v1 / legacy / diagnostic metric panels.
- Docs: `docs/DECISIONS.md`, `docs/reports/m1-thumb-opposition.md`, rewritten `docs/kinematics.md`.
- Tests: Python 48 → 84; browser 80 → 88 (incl. v1 metric parity on every numeric field).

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
