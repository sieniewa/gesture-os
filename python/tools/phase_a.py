"""Phase-A developer-recording workflow (M7): two smartphone sessions -> R1 reference sessions -> fit -> A/B comparison.

Raw and processed files live in a PRIVATE directory outside the repository (default ~/gesture-os-private); nothing from a
recording is ever committed. Every output is R1 (monocular estimated landmarks): no anatomical accuracy and no accurate
depth is claimed.

  python tools/phase_a.py init      --session A --video <phone.mp4> --hand right [--private-root DIR]
                                    [--device "phone model"] [--fps 30] [--resolution 1920x1080] [--scale-mm 100]
  python tools/phase_a.py annotate  --session A --notes notes.txt          (lines: "<task> <rep> <start> <end>", times s or m:ss)
  python tools/phase_a.py detect    --session A --model hand_landmarker.task [--mirrored]   (MediaPipe; caches detections)
  python tools/phase_a.py process   --session A [--fit-every 5]            (quality/occlusion report, fit, observability, Hand Lab export)
  python tools/phase_a.py compare   --a A --b B                             (session-to-session comparison report)
  python tools/phase_a.py status                                            (PHASE-A PENDING / which steps are done)

Session folder: <root>/<session>/{raw/, meta.json, annotations.json, detections.json, session.json, quality.json, fit.json,
handlab_sequence.json, report.md}; comparison: <root>/compare_<A>_<B>.md (+ .json).
"""
from __future__ import annotations
import argparse, json, math, os, re, shutil, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.capture import TASKS, NOT_OBSERVED_SINGLE_CAMERA, detections_to_session, sha256_file  # noqa: E402

PRIVATE_DEFAULT = Path(os.environ.get("GOS_PRIVATE_ROOT", Path.home() / "gesture-os-private"))
TIP = (4, 8, 12, 16, 20)
HOLD_JITTER_LANDMARKS = (0, 4, 8, 12, 16, 20)


def sdir(root: Path, s: str) -> Path:
    if root.resolve().is_relative_to(ROOT.resolve()):
        raise SystemExit("refusing to store recordings inside the repository; choose --private-root outside it")
    return root / s


# ----------------------------------------------------------------------------------------------- init / annotate
def cmd_init(a):
    d = sdir(a.private_root, a.session); (d / "raw").mkdir(parents=True, exist_ok=True)
    v = Path(a.video); dst = d / "raw" / v.name
    if not dst.exists():
        shutil.copy2(v, dst)
    meta = {"session_id": f"PA-{a.session}", "participant_code": "P-DEV-01", "phase": "A (developer only)", "hand": a.hand,
            "dominant_hand": a.dominant_hand, "video_file": str(dst), "video_sha256": sha256_file(str(dst)), "video_retained": True,
            "camera": {"device": a.device, "fps_nominal": a.fps, "resolution": a.resolution, "focus_exposure_locked": a.locked, "camera": "rear",
                       "intrinsics": None, "intrinsics_note": "not calibrated unless a checkerboard calibration file is added (camera.calibration_file)"},
            "scale_reference": {"ruler_visible_mm": a.scale_mm} if a.scale_mm else None, "n_cameras": 1, "evidence_level": "R1"}
    (d / "meta.json").write_text(json.dumps(meta, indent=1))
    print(f"initialised {d}")


TIME = re.compile(r"^(?:(\d+):)?(\d+(?:\.\d+)?)$")


def parse_time(s: str) -> float:
    m = TIME.match(s.strip())
    if not m:
        raise ValueError(f"bad time {s!r} (use seconds or m:ss)")
    return 60.0 * int(m.group(1) or 0) + float(m.group(2))


def parse_notes(text: str) -> list[dict]:
    """'<task> <rep> <start> <end> [phase]' per line; '#' comments. Validates task keys and windows."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        p = line.split()
        if len(p) < 4:
            raise ValueError(f"line {i}: need '<task> <rep> <start> <end>'")
        task, rep, t0, t1 = p[0], int(p[1]), parse_time(p[2]), parse_time(p[3])
        if task not in TASKS:
            raise ValueError(f"line {i}: unknown task {task!r}; valid: {', '.join(TASKS)}")
        if t1 <= t0:
            raise ValueError(f"line {i}: end before start")
        out.append({"task": task, "repetition": rep, "start_s": t0, "end_s": t1, "phase": p[4] if len(p) > 4 else "hold"})
    out.sort(key=lambda r: r["start_s"])
    for x, y in zip(out, out[1:]):
        if y["start_s"] < x["end_s"]:
            raise ValueError(f"overlapping windows: {x['task']} r{x['repetition']} and {y['task']} r{y['repetition']}")
    return out


def cmd_annotate(a):
    d = sdir(a.private_root, a.session)
    ann = parse_notes(Path(a.notes).read_text())
    (d / "annotations.json").write_text(json.dumps(ann, indent=1))
    print(f"{len(ann)} windows; tasks: {sorted({x['task'] for x in ann})}")


def cmd_detect(a):
    from gesture_os.capture import run_mediapipe
    import mediapipe as mp
    d = sdir(a.private_root, a.session); meta = json.loads((d / "meta.json").read_text())
    det = run_mediapipe(meta["video_file"], a.model)
    for x in det:
        if x.get("handedness_raw"):
            x["handedness"] = x["handedness_raw"] if a.mirrored else {"left": "right", "right": "left"}[x["handedness_raw"]]
    meta.update({"mediapipe_version": mp.__version__, "model_sha256": sha256_file(a.model), "mirrored": a.mirrored})
    (d / "meta.json").write_text(json.dumps(meta, indent=1))
    (d / "detections.json").write_text(json.dumps(det))
    print(f"{len(det)} frames, {sum(x['world_landmarks'] is not None for x in det)} with a hand")


# ----------------------------------------------------------------------------------------------- quality / occlusion
def quality(det: list[dict], sess: dict, hand: str) -> dict:
    t = np.array([x["t_s"] for x in det])
    dt = np.diff(t)
    q = {"video_frames": len(det), "duration_s": float(t[-1] - t[0]) if len(t) > 1 else 0.0,
         "effective_fps": float(1 / np.median(dt)) if len(dt) else None, "dropped_frame_gaps": int(np.sum(dt > 1.5 * np.median(dt))) if len(dt) else 0,
         "frames_with_hand": int(sum(x["world_landmarks"] is not None for x in det)),
         "handedness_mismatch_frames": int(sum(x["world_landmarks"] is not None and x.get("handedness") != hand for x in det)), "per_task": {}}
    for tr in sess["trials"]:
        fr = tr["frames"]
        ok = [f for f in fr if f["pose_valid"]]
        sc = [f.get("detector_score") for f in ok if f.get("detector_score") is not None]
        L = np.array([f["landmarks"] for f in ok], float) if ok else np.zeros((0, 21, 3))
        jit = float(np.median(np.linalg.norm(np.diff(L[:, HOLD_JITTER_LANDMARKS], axis=0), axis=2)) * 1e3) if len(L) > 2 else None
        runs, cur = [], 0
        for f in fr:
            cur = cur + 1 if not f["pose_valid"] else 0
            runs.append(cur)
        e = q["per_task"].setdefault(tr["task_label"], {"trials": 0, "frames": 0, "valid": 0, "longest_dropout_frames": 0, "score_p10": [], "hold_jitter_mm": [],
                                                      "tip_spread_mm": []})
        e["trials"] += 1; e["frames"] += len(fr); e["valid"] += len(ok); e["longest_dropout_frames"] = max(e["longest_dropout_frames"], max(runs) if runs else 0)
        if sc: e["score_p10"].append(float(np.percentile(sc, 10)))
        if jit is not None: e["hold_jitter_mm"].append(jit)
        if len(L):
            e["tip_spread_mm"].append(float(np.median(np.linalg.norm(L[:, 4] - L[:, 8], axis=1)) * 1e3))
    for k, e in q["per_task"].items():
        e["valid_fraction"] = e["valid"] / max(e["frames"], 1)
        e["score_p10"] = float(min(e["score_p10"])) if e["score_p10"] else None
        e["hold_jitter_mm"] = float(np.median(e["hold_jitter_mm"])) if e["hold_jitter_mm"] else None
        e["thumb_index_tip_distance_mm_median"] = float(np.median(e.pop("tip_spread_mm"))) if e.get("tip_spread_mm") else None
        e["flags"] = [m for m, c in (("low detection (<80 % frames)", e["valid_fraction"] < 0.8), ("dropout > 0.5 s", e["longest_dropout_frames"] > 15),
                                     ("low detector score", (e["score_p10"] or 1) < 0.6), ("jitter > 5 mm/frame", (e["hold_jitter_mm"] or 0) > 5)) if c]
    return q


# ----------------------------------------------------------------------------------------------- fit + observability
def fit_session(sess: dict, every: int, hand: str) -> dict:
    from gesture_os.fitting import FitConfig, fit
    frames = [(tr["task_label"], tr["repetition"], f) for tr in sess["trials"] for f in tr["frames"] if f["pose_valid"]][::every]
    if not frames:
        return {"status": "no valid frames"}
    obs = np.array([np.array(f["landmarks"], float) for _, _, f in frames])
    r = fit(obs, FitConfig(variant="A", fit_lengths=True, estimate_root=True, sigma_landmark_m=0.004), handedness="right", n_starts=2)
    J = r["joints"]
    ident = r["identifiable"]
    per_joint = {j: float(np.mean([ident[f"f{i}:{j}"] for i in range(len(frames))])) for j in J}
    return {"variant": "canonical GOS-Hand-1 (A), lengths per chain, root per frame", "frames": len(frames), "landmark_rmse_mm": r["landmark_rmse_m"] * 1e3,
            "scales": dict(zip(["thumb", "index", "middle", "ring", "pinky"], np.asarray(r["scales"]).tolist())),
            "joint_identifiable_fraction": per_joint,
            "unobservable_joints": sorted(j for j, v in per_joint.items() if v < 0.5),
            "geometry_identifiable": {n: ident[n] for n in r["geometry_names"]},
            "not_observed_by_design": NOT_OBSERVED_SINGLE_CAMERA,
            "per_frame": [{"task": t, "rep": rp, "t_ns": f["t_ns"], "q": dict(zip(J, map(float, r["q"][i])))} for i, (t, rp, f) in enumerate(frames)],
            "note": "R1: fit to estimator landmarks in a derived palm frame (left hands reflected); hand coordinates are canonical right. "
                    "Identifiability from observation rows only (priors excluded)."}


def handlab_sequence(sess: dict, ft: dict, hand: str) -> dict:
    from gesture_os.schema import PoseFrame, PoseSequence, Provenance
    unob = set(ft.get("unobservable_joints", []))
    frames = []
    for pf in ft.get("per_frame", []):
        js = {j: (None if j in unob else v) for j, v in pf["q"].items()}
        js.update({"wrist_flex": 0.0, "wrist_dev": 0.0})
        frames.append(PoseFrame(t_ns=pf["t_ns"], joints=js, status={j: ("unavailable" if v is None else "estimated") for j, v in js.items()}))
    seq = PoseSequence(handedness="right", provenance=Provenance(kind="real", source=f"Phase-A {sess['session']['session_id']} (R1, MediaPipe monocular)",
                                                                  sensing_modality="optical", generator="tools/phase_a.py",
                                                                  notes=f"recorded hand {hand}; shown as canonical right; unobservable joints null"),
                       frames=frames, label=f"Phase-A {sess['session']['session_id']} fit", session_id=sess["session"]["session_id"], participant_id="P-DEV-01")
    return seq.to_json()


def cmd_process(a):
    d = sdir(a.private_root, a.session)
    meta = json.loads((d / "meta.json").read_text()); det = json.loads((d / "detections.json").read_text())
    ann = json.loads((d / "annotations.json").read_text())
    sess = detections_to_session(det, meta["hand"], ann, {**meta, "camera": meta.get("camera", {})})
    from gesture_os.reference_schema import validate
    probs = validate(sess)
    if probs:
        raise SystemExit("session invalid: " + "; ".join(probs[:5]))
    q = quality(det, sess, meta["hand"])
    ft = fit_session(sess, a.fit_every, meta["hand"])
    (d / "session.json").write_text(json.dumps(sess)); (d / "quality.json").write_text(json.dumps(q, indent=1)); (d / "fit.json").write_text(json.dumps(ft))
    (d / "handlab_sequence.json").write_text(json.dumps(handlab_sequence(sess, ft, meta["hand"])))
    (d / "report.md").write_text(session_report(meta, q, ft))
    print(f"processed {a.session}: {q['frames_with_hand']}/{q['video_frames']} frames with a hand; fit RMSE {ft.get('landmark_rmse_mm', float('nan')):.1f} mm")


def session_report(meta, q, ft) -> str:
    L = [f"# Phase-A session {meta['session_id']} (R1, private)", "", "> Monocular MediaPipe estimates. Not anatomical accuracy; depth and thumb axial "
         "rotation are estimator-derived, not observed.", "",
         f"Camera: {meta['camera']}. Scale reference: {meta.get('scale_reference')}. Hand: {meta['hand']}.", "",
         f"Frames {q['video_frames']} ({q['duration_s']:.0f} s, effective {q['effective_fps'] or 0:.1f} fps, {q['dropped_frame_gaps']} timing gaps); with hand "
         f"{q['frames_with_hand']}; handedness mismatches {q['handedness_mismatch_frames']}.", "",
         "| task | trials | valid frames | longest dropout | detector score p10 | jitter (mm/frame) | thumb–index tip (mm) | flags |", "|---|---:|---:|---:|---:|---:|---:|---|"]
    for k, e in q["per_task"].items():
        L.append(f"| {k} | {e['trials']} | {100 * e['valid_fraction']:.0f} % | {e['longest_dropout_frames']} | {e['score_p10'] if e['score_p10'] is None else round(e['score_p10'], 2)} | "
                 f"{e['hold_jitter_mm'] if e['hold_jitter_mm'] is None else round(e['hold_jitter_mm'], 1)} | {e['thumb_index_tip_distance_mm_median'] if e['thumb_index_tip_distance_mm_median'] is None else round(e['thumb_index_tip_distance_mm_median'])} | {', '.join(e['flags']) or '–'} |")
    if "landmark_rmse_mm" in ft:
        L += ["", f"Fit: {ft['variant']}; {ft['frames']} frames; landmark RMSE {ft['landmark_rmse_mm']:.1f} mm (to estimator landmarks).",
              f"Unobservable joints (identifiable in < 50 % of frames from the observations): {', '.join(ft['unobservable_joints']) or 'none'}.",
              f"Not observed by design (single camera): {'; '.join(ft['not_observed_by_design'])}."]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------------------------- A/B comparison
def compare(fa: dict, fb: dict, qa: dict, qb: dict) -> dict:
    out = {"per_task": {}, "scales": {}, "evidence_level": "R1"}
    J = list(fa["per_frame"][0]["q"]) if fa.get("per_frame") else []
    unob = set(fa.get("unobservable_joints", [])) | set(fb.get("unobservable_joints", []))
    for task in sorted({p["task"] for p in fa["per_frame"]} & {p["task"] for p in fb["per_frame"]}):
        row = {}
        for j in J:
            if j in unob:
                continue
            def rep_medians(f):
                reps = {}
                for p in f["per_frame"]:
                    if p["task"] == task:
                        reps.setdefault(p["rep"], []).append(p["q"][j])
                return np.array([np.median(v) for v in reps.values()])
            ra, rb = rep_medians(fa), rep_medians(fb)
            if len(ra) and len(rb):
                within = np.sqrt(np.mean([np.var(x, ddof=1) for x in (ra, rb) if len(x) > 1])) if (len(ra) > 1 or len(rb) > 1) else float("nan")
                row[j] = {"A_deg": math.degrees(float(np.median(ra))), "B_deg": math.degrees(float(np.median(rb))),
                          "diff_deg": math.degrees(float(np.median(rb) - np.median(ra))), "within_session_rep_sd_deg": math.degrees(float(within)),
                          "n_reps": [int(len(ra)), int(len(rb))]}
        out["per_task"][task] = row
    for c in fa.get("scales", {}):
        out["scales"][c] = {"A": fa["scales"][c], "B": fb["scales"][c], "ratio": fb["scales"][c] / fa["scales"][c]}
    out["unobservable_joints"] = sorted(unob)
    out["quality"] = {"A_frames_with_hand": qa["frames_with_hand"], "B_frames_with_hand": qb["frames_with_hand"]}
    big = [(t, j, v["diff_deg"], v["within_session_rep_sd_deg"]) for t, r in out["per_task"].items() for j, v in r.items()
           if math.isfinite(v["within_session_rep_sd_deg"]) and abs(v["diff_deg"]) > 2 * max(v["within_session_rep_sd_deg"], 1.0)]
    out["session_differences_beyond_2x_within"] = [{"task": t, "joint": j, "diff_deg": d, "within_sd_deg": s} for t, j, d, s in big]
    return out


def cmd_compare(a):
    da, db = sdir(a.private_root, a.a), sdir(a.private_root, a.b)
    load = lambda d, n: json.loads((d / n).read_text())
    c = compare(load(da, "fit.json"), load(db, "fit.json"), load(da, "quality.json"), load(db, "quality.json"))
    (a.private_root / f"compare_{a.a}_{a.b}.json").write_text(json.dumps(c, indent=1))
    L = [f"# Phase-A session comparison {a.a} vs {a.b} (R1, private)", "",
         "> Session-to-session differences of FITTED canonical joint angles (rep medians), against the within-session repetition sd. "
         "Estimator-derived; differences can come from the estimator, camera placement, lighting or the hand.", "",
         f"Unobservable joints excluded: {', '.join(c['unobservable_joints']) or 'none'}.", "",
         "| task | joint | A (°) | B (°) | B − A (°) | within-session rep sd (°) |", "|---|---|---:|---:|---:|---:|"]
    for t, r in c["per_task"].items():
        for j, v in r.items():
            L.append(f"| {t} | {j} | {v['A_deg']:.1f} | {v['B_deg']:.1f} | {v['diff_deg']:+.1f} | {v['within_session_rep_sd_deg']:.1f} |")
    L += ["", "Chain length scales B/A: " + ", ".join(f"{k} {v['ratio']:.3f}" for k, v in c["scales"].items()),
          "", f"Differences beyond 2× the within-session sd: {len(c['session_differences_beyond_2x_within'])}."]
    (a.private_root / f"compare_{a.a}_{a.b}.md").write_text("\n".join(L) + "\n")
    print(f"compared {a.a} vs {a.b}: {len(c['session_differences_beyond_2x_within'])} differences beyond 2x within-session sd")


def cmd_status(a):
    steps = ("meta.json", "annotations.json", "detections.json", "fit.json")
    for s in ("A", "B"):
        d = a.private_root / s
        done = [x for x in steps if (d / x).exists()]
        print(f"session {s}: " + ("PHASE-A PENDING (no recording imported)" if not done else f"{len(done)}/{len(steps)} steps: {', '.join(done)}"))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--private-root", type=Path, default=PRIVATE_DEFAULT)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("--session", required=True); p.add_argument("--video", required=True); p.add_argument("--hand", required=True, choices=["left", "right"])
    p.add_argument("--dominant-hand", default="unknown"); p.add_argument("--device", default="smartphone (model not recorded)"); p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--resolution", default="1920x1080"); p.add_argument("--scale-mm", type=float); p.add_argument("--locked", action="store_true", help="focus/exposure locked")
    p = sp.add_parser("annotate"); p.add_argument("--session", required=True); p.add_argument("--notes", required=True)
    p = sp.add_parser("detect"); p.add_argument("--session", required=True); p.add_argument("--model", required=True); p.add_argument("--mirrored", action="store_true")
    p = sp.add_parser("process"); p.add_argument("--session", required=True); p.add_argument("--fit-every", type=int, default=5)
    p = sp.add_parser("compare"); p.add_argument("--a", required=True); p.add_argument("--b", required=True)
    sp.add_parser("status")
    a = ap.parse_args(argv)
    {"init": cmd_init, "annotate": cmd_annotate, "detect": cmd_detect, "process": cmd_process, "compare": cmd_compare, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
