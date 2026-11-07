# Engineering handoff — M0 persistent foundation (2026-11-07)

**Implemented**
- Private GitHub repo `sieniewa/gesture-os-at-github.com-new` as source of truth (rename to `gesture-os` recommended).
- `spec/hand_model.json`: single data-driven kinematic spec (20 finger + 2 optional wrist DOFs, 21 MediaPipe landmarks, frames, presets) interpreted by both implementations.
- Python reference SDK `gesture_os` (FK, frames, handedness, calibration, schemas with provenance/status/uncertainty, metrics, synthetic data, adapters).
- Browser Hand Lab (React + Three.js) with joint controls, presets, left/right/both hands, dataset explorer, reference-vs-prediction overlay, metrics, frames/labels/trajectories, provenance/validity, export.
- Docs (CLAUDE.md, README, CHANGELOG, ROADMAP, REQUIREMENTS index, docs/kinematics.md) and CI workflow.
- All code **reconstructed** from the written v0.2 description; no v0.2 source was available.

**Verified** (executed in the Claude Code cloud container)
- `python -m pytest -q` → 48 passed.
- `npx vitest run` → 80 passed (71 FK parity cases vs Python at <1e-9 m, metric parity at 1e-12, schema, conventions).
- `tsc --noEmit` clean; `vite build` and single-file build succeed.
- Headless Chromium smoke test: app loads, presets/overlays/both-hands/dataset playback work, no console errors, no horizontal scroll at 400 px.
- CI workflow written but **not yet observed running** on GitHub.

**Demonstration**
- Hosted preview (private Claude Artifact): https://claude.ai/artifact/SSWWV1ym5ppd73qbr5uKRa
- Local: `cd web && npm install && npm run dev`.

**Limitations**
- Hand geometry, joint limits and thumb axes are placeholders, not validated against GOS-Hand-1 or anatomy. Thumb opposition is checked for reachability only.
- No inverse kinematics; landmark-only data loads with all joints unavailable.
- Uncertainty is displayed, not propagated. MPJPE is wrist-relative only (no Procrustes).
- Root pose is not rendered in the browser (wrist-relative view).
- Downloads are blocked in the hosted preview (Copy works); Python desktop viewer not reconstructed.

**Architecture decisions**
- One JSON spec drives both FK implementations, which prevents a second incompatible model; Python generates fixtures and TS must match them.
- Palm frame: +X radial (right), +Y distal, +Z palmar; left hand = X-reflection; joint angles are handedness-independent.
- Abduction-then-flexion at MCP/CMC; abduction sign = away from middle finger.
- Missing joints invalidate distal landmarks; metrics exclude and count them.
- Canonical schemas `gesture-os/pose-sequence@1` and `pose-comparison@1` (m/rad/ns, provenance kind mandatory).

**Questions for ChatGPT**
1. Supply the GOS-Hand-1 parameters: segment lengths, MCP/CMC base positions, joint ROM limits, thumb CMC axis definitions. Is the 4-DOF thumb (CMC flex/abd, MCP flex, IP flex) the approved parameterisation, or is thumb MCP abduction or CMC axial rotation required?
2. Does GOS-Bench-1 specify the MPJPE alignment (wrist-relative vs Procrustes), pooling (per-sample vs per-frame mean) and additional metrics (PCK, AUC)?
3. Is the ring frame mounted on the index proximal phalanx at 50 % the intended default?
4. Confirm the wrist rotation order (flexion then deviation) and whether pronation/supination belongs in the model.
5. Is dropping the Python desktop viewer in favour of the browser lab acceptable?

**Next milestone**
M1: ingest GOS-Hand-1 parameters into the spec, add an anatomical validation report, and add per-user calibration from measurements.
