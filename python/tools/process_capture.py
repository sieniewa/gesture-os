"""Phase-A capture processing (M5): video -> MediaPipe -> gesture-os/reference-session@1 (R1) [-> canonical fit].

  python tools/process_capture.py --video take1.mp4 --annotations take1_annotations.json --hand right \
      --model <hand_landmarker.task> --session-id PA-0001 --participant P-DEV-01 [--mirrored] [--fit] --out session.json

annotations: [{"task": "pulp_pinch_index", "repetition": 1, "start_s": 12.0, "end_s": 15.0, "phase": "hold"}, ...]
Task keys: open, relaxed, finger_flexion, finger_spread, thumb_flexion, thumb_palmar_abduction, pulp_pinch_index,
pulp_pinch_middle, tip_pinch, lateral_pinch, opposition_ring, opposition_little (docs/pilot-capture-instructions.md).
The video is hashed, never copied into the repository. Requires mediapipe + opencv (not CI dependencies).
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.capture import run_mediapipe, detections_to_session, sha256_file  # noqa: E402
from gesture_os.reference_schema import validate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    for k in ("--video", "--annotations", "--model", "--session-id", "--participant", "--out"):
        ap.add_argument(k, required=True)
    ap.add_argument("--hand", required=True, choices=["left", "right"])
    ap.add_argument("--mirrored", action="store_true", help="video is mirrored (selfie view): MediaPipe handedness labels are taken as-is")
    ap.add_argument("--fit", action="store_true")
    a = ap.parse_args()
    import mediapipe as mp
    det = run_mediapipe(a.video, a.model)
    for d in det:      # MediaPipe handedness assumes a mirrored image; for a non-mirrored rear-camera video the label is swapped
        if d.get("handedness_raw"):
            d["handedness"] = d["handedness_raw"] if a.mirrored else {"left": "right", "right": "left"}[d["handedness_raw"]]
    meta = {"session_id": a.session_id, "participant_code": a.participant, "mediapipe_version": mp.__version__,
            "model_sha256": sha256_file(a.model), "video_sha256": sha256_file(a.video), "n_cameras": 1, "video_retained": False}
    sess = detections_to_session(det, a.hand, json.loads(Path(a.annotations).read_text()), meta)
    probs = validate(sess)
    if probs:
        raise SystemExit("session invalid: " + "; ".join(probs[:5]))
    n = sum(len(t["frames"]) for t in sess["trials"]); nv = sum(f["pose_valid"] for t in sess["trials"] for f in t["frames"])
    sess["summary"] = {"frames_in_annotated_windows": n, "valid_frames": nv, "video_frames": len(det)}
    if a.fit:
        from gesture_os.fitting import FitConfig, fit
        frames = [f for t in sess["trials"] for f in t["frames"] if f["pose_valid"]][::5]
        obs = np.array([np.array(f["landmarks"], float) for f in frames])
        r = fit(obs, FitConfig(variant="A", fit_lengths=True, estimate_root=True, sigma_landmark_m=0.004), n_starts=2)
        sess["fit"] = {"variant": "canonical", "frames": len(frames), "landmark_rmse_m": r["landmark_rmse_m"],
                       "loss_terms": r["loss_terms"], "identifiable_fraction": float(np.mean(list(r["identifiable"].values()))),
                       "note": "R1: fit to estimator landmarks in a derived palm frame; depth and thumb axial rotation are estimator-derived"}
    Path(a.out).write_text(json.dumps(sess, indent=0))
    print(json.dumps(sess["summary"]))


if __name__ == "__main__":
    main()
