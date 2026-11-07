# Gesture OS Research SDK v0.2 — Hand Lab

**A fully local, sensor-agnostic reference hand-model and evaluation project.**

Version 0.2 adds an interactive offline 3D **Hand Lab** desktop viewer to the GOS-Hand-1 model developed in v0.1. It does **not** use, select or require electronic sensors. Results remain synthetic unless a genuinely measured, properly mapped external dataset is supplied.

![Hand Lab screenshot](examples/app_screenshot.png)

## Windows — simplest way to start

1. Extract the **entire** ZIP to a regular folder, for example `Documents\GestureOS_Research_SDK_v0_2`. Do not run the launcher inside the ZIP preview.
2. Ensure **Python 3.10+ from python.org** is installed (with the `py` launcher).
3. Double-click **`START_VIEWER_WINDOWS.bat`**.
4. The first launch creates `.venv` and installs NumPy, Matplotlib and pytest, so you need an internet connection for installation. Later launches reuse the same environment.
5. The **Gesture OS Hand Lab** window opens. Choose `Fist`, `Point`, or `Pinch` at the top, then adjust any of the 20 finger joints on the left. Drag inside the 3D plot to rotate it.

If Windows SmartScreen prompts about a downloaded batch file, you may review its plaintext source in Notepad before running; it only sets up a local Python environment and launches the viewer. It does not download external research datasets.

## Start manually in VS Code (Windows PowerShell)

From the **extracted SDK folder**:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[viewer,test]"
.\.venv\Scripts\python.exe -m gesture_os.viewer
```

If you already had v0.1 installed in an older folder, keep it and open the **new extracted v0.2 folder**. You do not need to copy code into the old folder.

## Mac / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[viewer,test]'
.venv/bin/python -m gesture_os.viewer
```

Install your system's Tkinter package separately if needed (`python3-tk` on many Linux distributions). A graphical desktop session is required.

## How to use Hand Lab

| Feature | How to use it | Scope |
|---|---|---|
| 20 DOF controls | Open **Pose editor**, scroll to a finger, change 4 sliders | Angles are illustrated, not clinically measured |
| Wrist articulation | Two controls below the finger sliders | Simplified wrist joint model |
| Presets | Top bar: Open / Fist / Point / Pinch / Spread | Demonstration poses; no collision constraints |
| Handedness | Top bar: Right / Left | Geometry is mirrored for left hand |
| 3D camera | Drag to rotate and use scroll wheel to zoom | No sensor input |
| Landmark labels | Toggle `Landmark IDs` below the plot | Follows 21 landmark GOS-Hand-1 ordering |
| Export pose | Editor → **Export JSON** | Own `gos.visualizer.pose.v1` format, with units and provenance |
| Import pose | Editor → **Import JSON** | Same exported pose JSON schema only |
| Save NPZ sample | Editor → **Save canonical .npz** | One synthetic canonical HandPose sample |
| Dataset explorer | Switch to Dataset explorer and press **Play sequence** | Bundled 120-frame synthetic benchmark |
| Open canonical data | Dataset explorer → **Open canonical .npz file** | Displays valid GOS-standard pose sequences; no automatic coordinate remapping |
| Comparison overlay | Dataset explorer → **Comparison overlay** | Ghost shows perturbed prediction on the bundled synthetic pair |
| Export PNG | Top-right **Save PNG** | Saves current plot |

**Important file distinction:**

- `examples/generated/synthetic_reference.npz`: **individual 3D pose frames**, suitable for the Dataset explorer.
- `examples/generated/synthetic_prediction.npz`: paired synthetic perturbed poses.
- `examples/generated/synthetic_evaluation.json`: **aggregate summary only** (averages, percentiles). It cannot animate a hand because it does not contain pose frames.

The default built-in sequence is generated deterministically by the `gesture_os.demo` function; no need to load a file before exploring it.

## Quality verification

From the SDK folder:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m gesture_os.demo --output examples/generated
```

On the packaged version, **24 automated tests passed**, covering the original numerical SDK plus viewer data functions. The graphical application was also smoke-tested with a virtual desktop session. These are **software tests, not hardware/sensing accuracy tests**.

## Package layout

- `gesture_os/kinematics.py`: original simplified 20-hand-DOF + 2-wrist-DOF FK.
- `gesture_os/schema.py`: 21 landmark IDs, joint names, validity and provenance.
- `gesture_os/frames.py`: proper rigid coordinate-frame transformations.
- `gesture_os/adapters.py`: canonical NPZ adapter, research dataset helpers.
- `gesture_os/metrics.py`: masked 3D and angle-error metrics.
- `gesture_os/visualization.py`: **NEW** pure functions for presets, viewer input validation, pose JSON and frame comparison.
- `gesture_os/viewer.py`: **NEW** desktop application (Tkinter + Matplotlib).
- `START_VIEWER_WINDOWS.bat`: **NEW** Windows launcher.
- `tests/test_visualization.py`: **NEW** viewer data-contract tests.
- `docs/VISUALIZER_GUIDE.md`: usage, limitations and next software milestones.
- `examples/generated`: bundled 120-frame synthetic benchmark.

## Research limitations

1. GOS-Hand-1 uses an **illustrative** hand geometry; it is not calibrated to an individual.
2. The 20-angle model is a deliberate simplification. Its thumb CMC, opposition and palm structure need anatomical validation; presets are not guaranteed collision-free.
3. `source=synthetic_visualizer_fk` is a generated model pose, **not** a measured pose.
4. Canonical NPZ import preserves the declared coordinate frame. This viewer does not magically convert camera, MediaPipe or dataset-local axes into the GOS wrist frame.
5. Published datasets require validated mapping and licenses before comparing against our acceptance thresholds.
6. Previously approved Gesture OS requirements T/GV/CT/CI/DC/FB/ES/PA/NF/SR remain unchanged. No components selected.

## Troubleshooting

- **`py` is not recognized:** install Python from [python.org](https://www.python.org/downloads/) with the Windows launcher or run the commands using your installed `python` executable.
- **`No module named matplotlib`:** run the install command from the extracted SDK folder using the same `.venv` Python used to launch the app.
- **`No module named tkinter`:** use the official Windows Python installation, or install OS-specific Tk support.
- **An exported evaluation JSON won't open:** it contains averages, not per-frame hand positions. Use a `.npz` sequence in Dataset explorer.
- **A dataset looks rotated or wrongly scaled:** stop. Verify its source coordinate frame and units; do not infer a missing transform.
- **The 3D hand appears small:** scroll over the 3D pane to zoom or use the toolbar; `Reset view` restores the camera.
