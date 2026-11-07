# Decision register

Status values: **APPROVED** (by owner/ChatGPT), **PROPOSED** (implemented provisionally, needs approval),
**UNDECIDED** (not implemented or kept null), **LEGACY** (carried over from v0.2 for compatibility, not approved as anatomy).
Sources: "Architecture Clarifications for Claude Code M0" and "M1 Architecture Review and M2 Directives" (ChatGPT, 2026-11-07).

| Topic | Status | Implementation (model 0.4.0) |
|---|---|---|
| 21 MediaPipe landmarks | APPROVED | `spec.landmarks` |
| 20 finger + 2 wrist DOFs, order q00–q19, w00–w01 | APPROVED (M1 review) | `spec.joints[].legacy_id`; thumb order: CMC abd (q00), CMC flex (q01), MCP (q02), IP (q03) |
| Wrist / palm / ring / world frame separation | APPROVED | `spec.frames` |
| Browser lab as maintained UI; Python stays numerical reference | APPROVED | `web/`, `python/` |
| Segment lengths | APPROVED AS LEGACY ONLY (uncalibrated) | `spec.chains[].links[].length` |
| MCP / CMC base positions | APPROVED AS LEGACY ONLY | `spec.chains[].base_position` |
| Finger natural splay | LEGACY, verified from v0.2 source (index −0.100, middle −0.025, ring +0.040, little +0.120 rad) | `spec.chains[].rest_y`, `legacy_natural_splay_rad` (0.4.1) |
| Visualization slider bounds | LEGACY | `joints[].visualization_bounds` (UI only) |
| Anatomical ROM | UNDECIDED | `joints[].anatomical_bounds = null`; never substituted, never used in evaluation |
| Wrist-origin, +X radial, +Y distal, +Z palmar | CONDITIONALLY APPROVED (anatomical convention; explicit chirality) | `spec.frames.palm`, FK `chirality` field |
| Thumb CMC movement definitions (flex → little-finger side, abd → out of palm plane) | APPROVED CONCEPTUALLY; exact axes uncalibrated | thumb link 0 rotations |
| Thumb MCP/IP hinge axes (parallel to CMC flexion) | NOT ANATOMICALLY APPROVED; may remain provisional | thumb links 1–2; M2 study sweeps hinge tilt (variant B) |
| Thumb MCP abduction (21-DOF), coupled CMC pronation | AUTHORISED AS EXPERIMENTAL VARIANTS only | `spec/variants/C,D.json`; canonical 20-DOF unchanged |
| Wrist R = Rz(−radial_dev) · Rx(flexion) | APPROVED AS SOFTWARE CONVENTION | `spec.wrist` |
| Pronation/supination | APPROVED SEPARATION: forearm rotation / wristband orientation, not a wrist DOF | not modelled yet |
| Left hand = explicit reflection, frames reported with det −1 | APPROVED requirement ("no reflection passed off as rotation") | `spec.handedness`; FK frames `R_root · M · R` |
| Ring wearing finger, origin, attachment | UNDECIDED | no ring frame unless a hypothetical mount is passed |
| `mpjpe_root_relative_mm`: wrist-relative, landmarks 1–20, no fit | APPROVED (primary) | `metrics.BENCH_V1 = gos-bench-1-v1` |
| Legacy pooled 21-landmark MPJPE | Preserved as versioned legacy | `metrics.LEGACY_V0` |
| `mpjpe_rigid_aligned_mm` (rotation + translation) | APPROVED AS OPTIONAL DIAGNOSTIC | v1 |
| `pa_mpjpe_similarity_mm` (rotation + translation + scale) | APPROVED AS OPTIONAL DIAGNOSTIC (renamed from "PA-MPJPE") | v1 |
| Coverage / invalid-frame rules | APPROVED | v1 |
| Benchmark report units: `_mm` fields in millimetres | Claude implementation choice following the requested identifiers; internal computation stays in metres | v1 |
| Browser-first UI, desktop viewer archived | APPROVED | `web/`; `legacy/` (archive pending ZIP) |
| Legacy MCP abduction sign (possibly ulnar-positive for all fingers) | OPEN — verify against v0.2 source | `legacy/README.md` |
| Opposition rubric and capsule radii | PROPOSED by Claude (M2), illustrative | `spec/opposition.json` |
| Frame → session → participant → macro averaging; pooled secondary | APPROVED | `evaluate_sequences`, `evaluate_benchmark` |
| PCK@5/10/20/25 mm, PCK-AUC 0–50 mm | APPROVED AS DIAGNOSTICS (no thresholds) | v1 |
| Fingertip ≤ 25 mm, joint MAE ≤ 15°, finger ID ≥ 95 % | Existing targets (from GOS-Bench-1) | reported only; no pass/fail logic yet |
