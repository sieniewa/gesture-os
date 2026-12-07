# Gesture OS — Hand Lab

Research software foundation for Gesture OS, a modular wristband-and-ring HCI system targeting five-finger
hand-pose reconstruction. This repository contains:

- **`spec/hand_model.json`**: the shared kinematic model specification (20 finger DOFs + 2 optional wrist DOFs, 21 MediaPipe-compatible landmarks).
- **`python/`**: the Python research SDK, the computational reference implementation.
- **`web/`**: the browser-based 3D Hand Lab (React + Three.js), numerically checked against the Python reference.
- **Research-stage sensing and real-time code** (since M8): `python/gesture_os/sensing`, `python/gesture_os/rt`, bench
  tooling and planning documents (`docs/m8` … `docs/m14a`, `research/`).

> Status: model 0.5.0 implements the simplified GOS-Hand-1 baseline (20 + 2 DOFs) with **legacy, uncalibrated**
> geometry. Anatomical ROM and calibrated thumb axes are undecided; several conventions are proposed and pending
> approval (`docs/DECISIONS.md`). Nothing here is anatomical ground truth. No hardware has been purchased or measured,
> no human sEMG has been recorded, and external actions are disabled (`ROADMAP.md`).

## Quick start
```bash
cd python && pip install numpy pytest && python -m pytest -q
cd web && npm install && npm test && npm run dev
```
See `CLAUDE.md` for architecture and conventions, `docs/kinematics.md` for the math, `ROADMAP.md` for what's next.
