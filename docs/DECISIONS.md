# Decision register

Status values: **APPROVED** (by owner/ChatGPT), **PROPOSED** (implemented provisionally, needs approval),
**UNDECIDED** (not implemented or kept null), **LEGACY** (carried over from v0.2 for compatibility, not approved as anatomy).
Source: "Architecture Clarifications for Claude Code M0" (ChatGPT, 2026-11-07) unless noted.

| Topic | Status | Implementation (model 0.4.0) |
|---|---|---|
| 21 MediaPipe landmarks | APPROVED | `spec.landmarks` |
| 20 finger + 2 wrist DOFs, order q00–q19, w00–w01 | APPROVED (simplified GOS-Hand-1 baseline) | `spec.joints[].legacy_id`; thumb order: CMC abd (q00), CMC flex (q01), MCP (q02), IP (q03) |
| Wrist / palm / ring / world frame separation | APPROVED | `spec.frames` |
| Browser lab as maintained UI; Python stays numerical reference | APPROVED | `web/`, `python/` |
| Segment lengths | LEGACY (uncalibrated) | `spec.chains[].links[].length` |
| MCP / CMC base positions | LEGACY, converted by ChatGPT | `spec.chains[].base_position` |
| Finger rest splay directions | v0.3 reconstruction (legacy values not supplied) | `spec.chains[].rest_y` |
| Visualization slider bounds | LEGACY | `joints[].visualization_bounds` (UI only) |
| Anatomical ROM | UNDECIDED | `joints[].anatomical_bounds = null`; never substituted, never used in evaluation |
| Wrist-origin, +X radial, +Y distal, +Z palmar | PROPOSED convention | `spec.frames.palm` |
| Thumb CMC axes: flex about +Z, abd about d × Z | PROPOSED approximation | thumb link 0 rotations |
| Thumb MCP/IP flexion about carried local z (parallel to CMC flex) | PROPOSED (Claude, from reachability study) | thumb links 1–2; see `docs/reports/m1-thumb-opposition.md` |
| Thumb MCP abduction, CMC axial rotation | UNDECIDED / not authorised | not modelled |
| Wrist R = Rz(−radial_dev) · Rx(flexion) | PROPOSED | `spec.wrist` |
| Pronation/supination | Not part of wrist vector | not modelled (future forearm/sensor orientation) |
| Left hand = explicit reflection, frames reported with det −1 | APPROVED requirement ("no reflection passed off as rotation") | `spec.handedness`; FK frames `R_root · M · R` |
| Ring wearing finger, origin, attachment | UNDECIDED | no ring frame unless a hypothetical mount is passed |
| MPJPE primary: wrist-relative, landmarks 1–20, no Procrustes | RECOMMENDED, approval pending | `metrics.BENCH_V1` |
| Legacy pooled 21-landmark MPJPE | Preserved as versioned legacy | `metrics.LEGACY_V0` |
| Frame → session → participant → macro averaging | PROPOSED | `evaluate_sequences`, `evaluate_benchmark` |
| PCK@5/10/20/25 mm, PCK-AUC 0–50 mm | PROPOSED definitions (not acceptance criteria) | v1 |
| Fingertip ≤ 25 mm, joint MAE ≤ 15°, finger ID ≥ 95 % | Existing targets (from GOS-Bench-1) | reported only; no pass/fail logic yet |
