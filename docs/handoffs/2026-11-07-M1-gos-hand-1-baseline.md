# Engineering handoff — M1 GOS-Hand-1 baseline migration (2026-11-07)

Branch `m1-gos-hand-1-migration` (PR to `main` pending owner review). Model 0.4.0.
Input: "Gesture OS — Architecture Clarifications for Claude Code M0" (ChatGPT).

**Implemented**
- P0 · Joint order = approved q00–q19 / w00–w01 (thumb CMC abduction now q00; previously CMC flexion was first). Legacy IDs in spec and UI.
- P0 · Legacy geometry: supplied segment lengths, coordinate-converted base positions and thumb neutral direction, labelled LEGACY/uncalibrated in the spec.
- P0 · Thumb CMC axes corrected per recommendation: flexion about palm normal (in-plane, +ulnar), abduction about d×Z (+palmar), `R = R_base·Rz(flex)·Rx(abd)`.
- P0 · `visualization_bounds` (legacy slider limits, UI only) separated from `anatomical_bounds` (null = UNDECIDED). FK and metrics never clamp; synthetic generator labels its clamping as visualization-only.
- P0 · Frame/sign tests for both hands, including all four wrist directions per hand. Left hand is an explicit reflection; left frames are reported with det −1 (no reflection passed off as a rotation).
- P0 · Metrics versioned: `gos-handlab-legacy-v0` unchanged; `gos-bench-1-proposed-v1` added (landmarks 1–20, frame → session → participant macro, pooled micro, median and P95, PCK@5/10/20/25 conditional and end-to-end, PCK-AUC 0–50 mm, landmark and joint coverage, per-finger fingertip error, PA-MPJPE diagnostic, bone-length consistency, thumb opposition error).
- P1 · Participant/session IDs on sequences; `evaluate_benchmark` (Python) for multi-participant aggregation.
- P1 · Thumb opposition validated (reachability study, `docs/reports/m1-thumb-opposition.md`). Python–TS parity extended to ring mounts, reflected frames and every v1 metric field.
- Wrist order changed to the proposed `R = Rz(−dev)·Rx(flex)`. Ring frame `R` no longer hard-coded; only for an explicit hypothetical mount (UI selector, labelled undecided).
- Docs: `docs/DECISIONS.md` (approved / proposed / undecided / legacy register), rewritten `docs/kinematics.md`, CHANGELOG, ROADMAP, REQUIREMENTS, CLAUDE.md.

**Verified** (executed in this session)
- `python -m pytest -q` → **84 passed** (was 48).
- `npx vitest run` → **88 passed** (was 80): 72 FK parity cases < 1e-9 m; v1 metrics match Python on every numeric field (< 1e-9); legacy metrics < 1e-12.
- `tsc --noEmit` clean; `vite build` and single-file build succeed.
- Headless Chromium: Pinch + hypothetical ring frame, left-hand chirality caption, dataset v1/legacy metric panels render; no console errors.
- CI on this branch: will run on push, not yet observed.

**Demonstration**
- Updated preview (built from this branch): https://claude.ai/artifact/SSWWV1ym5ppd73qbr5uKRa
- Inspect tab: choose a hypothetical ring finger; read palm-frame chirality. Dataset tab: proposed v1, legacy and diagnostic metrics shown separately.

**Limitations**
- Geometry is legacy and uncalibrated; ROM and calibrated thumb axes are undecided.
- Legacy numerical parity could not be tested: the v0.2 source is not in this repository. The conversion (origin shift 0.060 m, dorsal→palmar flip, "X unchanged" for the thumb direction) is taken from ChatGPT on trust.
- **No natural tip-to-tip pinch exists** in the 4-DOF thumb with legacy geometry. The Pinch preset reaches geometric contact only with a hooked index tip and 63° CMC abduction. Fist and Point thumb placements are solved targets, not measurements.
- Thumb MCP/IP flexion axis (parallel to CMC flexion) is my proposal from the reachability study, not from the clarification document.
- Finger rest splay directions remain v0.3 reconstructions (legacy values not supplied).
- Not implemented: temporal jitter, latency, finger identification accuracy, cross-session degradation, uncertainty calibration, pass/fail evaluation against existing targets, global/camera-frame localisation error, landmark-only (non-FK) evaluation.
- The legacy desktop viewer cannot be archived (source unavailable).

**Architecture decisions**
- The spec stays the single source; joints carry `legacy_id`, `visualization_bounds`, `anatomical_bounds`.
- Frame axes are reported as anatomical columns (radial, distal, palmar) in world coordinates, so left-hand frames are improper by design.
- v1 treats invalid *prediction* tracking as missing predictions (affects coverage and end-to-end PCK); invalid *reference* tracking excludes the frame. Legacy keeps "exclude if either invalid".
- PA-MPJPE: similarity Procrustes on all common valid landmarks 0–20, error over 1–20. Python uses SVD, TS uses Horn quaternions; parity-tested.
- PCK-AUC: trapezoid over 0..50 mm in 1 mm steps, normalised to [0, 1].

**Questions for ChatGPT**
1. Approve or amend the PROPOSED items in `docs/DECISIONS.md`: palm convention, thumb CMC axes, thumb MCP/IP axis parallel to CMC flexion, wrist order `Rz(−dev)·Rx(flex)`, v1 metric definitions (incl. prediction-tracking-invalid = missing, PA-MPJPE alignment set).
2. Given no natural tip-to-tip pinch in the 4-DOF legacy thumb: re-examine the legacy thumb length/CMC position, authorise a 5th thumb DOF (MCP abduction), or authorise coupled CMC pronation?
3. Were the legacy finger rest directions straight +Y, or splayed? Please provide the legacy values.
4. Confirm that the thumb neutral direction (0.030, 0.021, 0) needs no X sign change in the converted frame.
5. Please share the v0.2 SDK source (ZIP) so it can be archived under `legacy/` and parity-tested against the converted model.

**Next milestone**
M1b: legacy parity tests once the v0.2 source is in the repo, then apply ChatGPT's approvals or amendments to the PROPOSED conventions.
