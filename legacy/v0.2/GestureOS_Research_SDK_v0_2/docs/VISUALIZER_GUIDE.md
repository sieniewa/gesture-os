# Hand Lab v0.2 — Engineering Guide

## Objective

Visualize and validate the existing GOS-Hand-1 synthetic forward-kinematics model before introducing sensor-derived estimates. Explore 20 independently adjustable hand angles, two wrist angles, left/right mirroring and a 21-landmark representation. Inspect the canonical 120-frame synthetic reference/prediction benchmark.

## What is represented

- Thumb: `cmc_abduction`, `cmc_flexion`, `mcp_flexion`, `ip_flexion`.
- Other digits: `mcp_flexion`, `mcp_abduction`, `pip_flexion`, `dip_flexion`.
- Wrist: illustrative `flexion`, `radial/ulnar deviation`.
- Positions: generated in **meters** in the GOS wrist frame and displayed in **millimeters**.
- Joint angles: internally in **radians**, shown on sliders in **degrees**.
- Handedness: left hand currently created by x-coordinate reflection of the right-hand-like reference geometry. This preserves segment lengths, but does not replace individual left-hand calibration.
- All segment lengths and slider ranges are **illustrative**. They are not measured anatomical limits or a substitute for medical movement assessments.

## Visual model

Five colored finger chains, an optional light translucent palm polygon, and numbered landmark nodes. Rotation and zoom are mouse-controlled through Matplotlib 3D. The plot is a wireframe analytical reference, not a textured anatomical hand.

## Data loading and validation

The **editor** accepts JSON only with `schema = gos.visualizer.pose.v1`, explicitly named GOS joints, wrist frame, metric positions, radians, and handedness. This is a *pose configuration* file and is not a real sensor recording.

The **dataset explorer** accepts GOS canonical `.npz` arrays via `CanonicalNPZAdapter`, including validity masks. It draws only valid points, and avoids inventing missing joint positions or remapping unknown coordinate axes. Loaded data are not assumed to be ground truth.

For the bundled synthetic pair, each sample is aligned by timestamp. The overlay displays an approximate prediction vs. its synthetic reference. Errors are calculated using validity masks; they **must not be reported as hardware tracking accuracy**.

## Steps to reproduce verification

1. Run `python -m pytest -q` (expected 24 tests).
2. Launch `python -m gesture_os.viewer` in a graphical desktop.
3. Select each preset; verify individual joint controls and sign conventions by sight.
4. Switch handedness; inspect parity and bone-length preservation.
5. Export a pose to JSON, import it and compare the angles to the previous state.
6. In Dataset explorer, play the bundled 120-frame sequence; turn the overlay on/off and inspect errors.
7. Export a current pose as a canonical `.npz` and reopen in Dataset explorer.
8. Load a non-GOS `.npz` and verify the adapter rejects missing required fields.

## What remains open for v0.3+

- Verify thumb opposition and palm geometry against external anatomical references.
- Add calibrated geometry for different users.
- Establish the correct mapping from real datasets, especially `emg2pose`.
- Introduce a side-by-side reference/prediction view with per-joint angular errors.
- Add kinematic constraint/collision tests and confidence visualization.
- Measure rendering responsiveness and memory use for large sessions.
- Preserve all previously approved safety, privacy and sensing-feasibility requirements.
