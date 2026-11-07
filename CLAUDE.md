# Gesture OS — engineering notes for Claude Code

Gesture OS is a research-first wearable HCI system (wristband + optional smart ring) aimed at
five-finger hand-pose reconstruction and deliberate gesture control. **Current phase: software only.**
No sensing architecture or hardware has been selected. Do not select components or train sensor models.

Roles: the user + ChatGPT own product/requirements/architecture decisions; Claude Code implements,
tests, documents, and reports with an engineering handoff (format in `docs/HANDOFF_TEMPLATE.md`).

## Repository map
| Path | What |
|---|---|
| `spec/hand_model.json` | **Single source of truth** for the kinematic model: joint order, limits, landmark indices, chains, segment lengths, rotation conventions, presets. Both implementations interpret it. |
| `spec/fixtures/` | Generated parity + metric fixtures (from Python). Never hand-edit. |
| `python/gesture_os/` | Python research SDK = **computational reference** (kinematics, schema, metrics, synthetic data, adapters). |
| `python/tests/` | pytest suite incl. geometry/convention validation and fixture freshness. |
| `python/tools/gen_fixtures.py` | Regenerates fixtures + `web/samples/*.json`. `--check` fails if stale. |
| `web/` | Browser Hand Lab (Vite + React + TypeScript + Three.js). `web/src/core` = TS port of the model; `web/src/ui` = rendering/UI only. |
| `web/tests/` | vitest: FK parity vs Python fixtures, metric parity, schema validation, conventions. |
| `docs/` | Kinematic spec, handoffs, design notes. |
| `REQUIREMENTS.md` | Index of approved requirement IDs (I01–I08, NF01–NF18, GOS-Hand-1, GOS-Bench-1, SR01–SR12). Detailed text lives with the user; do not invent it. |

## Commands
```bash
# Python reference
cd python && pip install -e '.[dev]'     # or: pip install numpy pytest
python -m pytest -q                      # all Python tests
python tools/gen_fixtures.py             # regenerate fixtures after ANY model/metric change
python tools/gen_fixtures.py --check     # verify fixtures are fresh

# Browser Hand Lab
cd web && npm install
npm run dev            # http://localhost:5173
npm test               # vitest (parity + unit)
npm run typecheck
npm run build          # static site in web/dist
npm run build:artifact # single-file web/dist-single/artifact.html for Claude Artifact preview
```
CI (`.github/workflows/ci.yml`) runs pytest, the fixture check, typecheck, vitest and build on every push/PR.

## Non-negotiable conventions
- Units: metres, radians, nanoseconds everywhere (display may convert to mm/deg only at the UI edge).
- Palm frame (right hand): origin at WRIST (landmark 0), +X radial, +Y distal, +Z palmar. Left hand = reflection
  `diag(-1,1,1)` of the right hand; joint angles are handedness-independent.
- Positive flexion rotates toward +Z (palmar). Abduction > 0 = away from middle finger (middle: radial).
- Landmarks use MediaPipe 21-point indexing.
- Missing data (`null`) is never substituted: FK marks all distal landmarks invalid; metrics exclude and count them.
- The renderer is sensor-agnostic: it only draws canonical FK output. No EMG/acoustic/etc. assumptions in `web/src/ui`.
- Synthetic data must be labelled `provenance.kind = "synthetic"`; never present synthetic errors as sensing accuracy.

## Changing the model
1. Edit `spec/hand_model.json` (and Python/TS interpreters only if the *structure* changes — keep them line-for-line equivalent).
2. `python tools/gen_fixtures.py` → `pytest` → `npm test`. Parity tolerance is 1e-9 m.
3. Bump `model_version`, add a CHANGELOG entry, note any requirement impact.

## Working rules
- Inspect before modifying; add tests for new behaviour; run both test suites; report real results only.
- Flag any conflict with approved requirements explicitly instead of resolving it silently.
- Commit with clear messages; push to `main` only when authorised (default: feature branch + PR).

## Current priorities
See `ROADMAP.md`. Next: validate the placeholder geometry against GOS-Hand-1 once its parameters are supplied.
