# Legacy reference code: Gesture OS Hand Lab v0.2

`legacy/v0.2/GestureOS_Research_SDK_v0_2/` holds the original v0.2 source, **unmodified**, as historical code and a
regression baseline. It is never imported by the maintained code. The archived package is also called `gesture_os`, so it
only runs in an isolated subprocess (`python/tools/gen_legacy_fixtures.py`).

| Item | Value |
|---|---|
| Source | owner-supplied `GestureOS_v0.2_FULL_fresh.zip` (archived 2026-11-07, M3a) |
| ZIP SHA-256 | `8ac4b0dd5f84ff63a90e90d4ba01715bef51c146e915f4c98aa38eb17dee716f` |
| Per-file checksums | `legacy/v0.2/SHA256SUMS` (27 files; verified on every test run) |
| Archived test suite | 24 tests: 23 pass in the CI container; 1 needs `tkinter` (desktop viewer import), unavailable there |

## Regression (python/tests/test_legacy_v02.py, 123 tests)
Conversion legacy → current: `p_current = diag(1, 1, −1) · p_legacy` (origin already at the wrist after the legacy
palm-to-wrist transform). This is an explicit **reflection**: legacy +Z is dorsal, current +Z is palmar.
- `gesture_os/legacy_v02.py` reimplements legacy FK in the current frame: matches the archived code to < 1e-12 m (44 cases).
- Overlay `spec/variants/L02.json` (legacy palmar MCP/IP hinges) reproduces v0.2 exactly in the current interpreter.
- Current canonical model vs legacy, after `legacy_q_to_current()`: wrist, all long fingers and thumb CMC/MCP landmarks
  identical (< 1e-12 m); thumb IP/tip differ whenever thumb MCP/IP are flexed (different hinge axes).

## Semantic differences found
| Item | v0.2 | Current |
|---|---|---|
| Long-finger MCP abduction | signed, + = ulnar for every finger | same since model 0.5.0 |
| Thumb q00 ("CMC abduction") | moves the thumb **in** the palm plane | maps to current `thumb_cmc_flex` |
| Thumb q01 ("CMC flexion") | moves the thumb out of the palm plane | maps to current `thumb_cmc_abd` |
| Thumb MCP/IP hinge | palmar (Rx) | in-plane (Rz) in canonical A; legacy hinge available as overlay L02 |
| Wrist deviation | + = toward world −X: ulnar for the right hand, **radial for the left hand** (mirror applied before the wrist) | + = radial for both hands (whole hand reflected) |
| Wrist flexion | equivalent | equivalent |
