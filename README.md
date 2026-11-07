# Gesture OS — Hand Lab

Research software foundation for Gesture OS, a modular wristband-and-ring HCI system targeting five-finger
hand-pose reconstruction. This repository contains:

- **`spec/hand_model.json`**: the shared kinematic model specification (20 finger DOFs + 2 optional wrist DOFs, 21 MediaPipe-compatible landmarks).
- **`python/`**: the Python research SDK, the computational reference implementation.
- **`web/`**: the browser-based 3D Hand Lab (React + Three.js), numerically checked against the Python reference.

> Status: model v0.3.0 is **reconstructed** from a written specification (the v0.2 source was not available).
> Geometry is a plausible placeholder and has **not** been validated against GOS-Hand-1 or anatomical data.

## Quick start
```bash
cd python && pip install numpy pytest && python -m pytest -q
cd web && npm install && npm test && npm run dev
```
See `CLAUDE.md` for architecture and conventions, `docs/kinematics.md` for the math, `ROADMAP.md` for what's next.
