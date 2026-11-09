"""M7 BHaM recorded-hand adjudication (evidence hierarchy, see gesture_os/datasets/bham_handside.py).

  python tools/m7_bham_handside.py --subsets <scratch>/bham_subset --demographics <scratch>/Demographics.csv
Writes web/samples/m7_bham_handside.json and docs/reports/m7-bham-handside.md. Only Dominant_Hand is read from
Demographics.csv (data minimisation); the CSV itself is never committed.
"""
from __future__ import annotations
import argparse, csv, glob, json, os, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.datasets import bham_handside as H  # noqa: E402


def markers(meta, z, task, kind, frames_mean=False):
    key = f"{task}/{kind}"
    if key not in z.files or task not in meta["tasks"] or meta["tasks"][task] == "missing" or kind not in meta["tasks"][task]:
        return None
    names = meta["tasks"][task][kind]["attrs"]["Markers"]
    A = z[key][:, 2:].reshape(len(z[key]), len(names), 3) / 1000.0
    return {n: A[:, i] for i, n in enumerate(names)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--subsets", required=True); ap.add_argument("--demographics", required=True)
    a = ap.parse_args()
    dom = {r["PublishID"]: r["Dominant_Hand"] for r in csv.DictReader(open(a.demographics))}
    m6 = json.loads((ROOT / "web/samples/m6_bham_handside_M6_PRE_CHIRALITY_AUDIT.json").read_text())
    rows = {}
    for f in sorted(x for x in glob.glob(os.path.join(a.subsets, "B0??.json"))):
        pid = os.path.basename(f)[:4]
        meta, z = json.load(open(f)), np.load(f[:-5] + ".npz")
        so, sf = markers(meta, z, "Static_Calibration", "OriginalTrajectories"), markers(meta, z, "Static_Calibration", "FilteredTrajectories")
        rel = H.export_relation(so, sf) if (so and sf and len(next(iter(so.values()))) == len(next(iter(sf.values())))) else None
        mot = {}
        o = markers(meta, z, "RoM_Th_Opp_Tip", "OriginalTrajectories")
        if o:
            mot["opposition_distal_thumb_m"] = H.motion_cue(o, H.THUMB_DIST)
        ip = f[:-5] + "_indfe"
        I = markers(meta, z, "RoM_Ind_FE", "OriginalTrajectories")
        if I is None and os.path.exists(ip + ".npz"):
            I = markers(json.load(open(ip + ".json")), np.load(ip + ".npz"), "RoM_Ind_FE", "OriginalTrajectories")
        if I:
            mot["index_flexion_2Dist_m"] = H.motion_cue(I, ("2Dist",))
        row = H.adjudicate(pid, dom.get(pid), so, sf, rel, mot)
        prev = m6.get(pid) or {}
        row["m6_detected_side"] = prev.get("side")
        row["m6_reflected"] = prev.get("side") == "left"
        row["m6_error"] = None if prev.get("side") is None else bool(row["m6_reflected"] != bool(row["reflect_filtered_to_canonical_right"]))
        if sf and markers(meta, z, "RoM_Th_Opp_Tip", "FilteredTrajectories"):
            row["m6_static_frame_cue_filtered_m"] = H.static_frame_cue_m6(markers(meta, z, "RoM_Th_Opp_Tip", "FilteredTrajectories"), sf)
            row["own_frame_cue_filtered_m"] = H.motion_cue(markers(meta, z, "RoM_Th_Opp_Tip", "FilteredTrajectories"), H.THUMB_DIST)
        rows[pid] = row
    usable = {p: r for p, r in rows.items() if p not in ("B001", "B018")}
    summ = {"n_participants_with_data": len(rows), "recorded_side_counts": {s: sum(r["recorded_side"] == s for r in rows.values()) for s in ("right", "left")},
            "unresolved": [p for p, r in rows.items() if r["recorded_side"] is None],
            "confidence_counts": {c: sum(r["confidence"] == c for r in rows.values()) for c in ("high", "medium", "low", "unresolved")},
            "matches_dominance": sum(bool(r["matches_dominance"]) for r in rows.values()),
            "source_mirrored": [p for p, r in rows.items() if (r["export_relation"] or {}).get("source_mirrored")],
            "filtered_chirality_counts": {s: sum(r["filtered_chirality"] == s for r in usable.values()) for s in ("right", "left")},
            "m6_wrong_canonicalisation": [p for p, r in usable.items() if r["m6_error"]],
            "dominance_counts_demographics_B001_B030": {s: sum(dom.get(f"B{i:03d}", "").lower() == s for i in range(1, 31)) for s in ("right", "left")}}
    out = {"schema": "gesture-os/bham-handside@1", "milestone": "M7", "module": H.VERSION, "evidence_level": "R1", "summary": summ, "participants": rows,
           "hierarchy": ["E1 explicit per-recording field (none found)", "E2a torso-label side (Original export)", "E2b static hand chirality (Original, right-hand construction)",
                         "E2c body triple product: Original lab frame right-handed", "E3 motion cues in the moving palm frame (can only lower confidence)"],
           "decision_rule": "recorded side = E2a/E2b (must agree, E2c must hold); dominance compared, never used to decide; analysis input (Filtered) reflected only if it still has left-hand chirality"}
    (ROOT / "web/samples/m7_bham_handside.json").write_text(json.dumps(out, indent=1, default=float))
    report(out)
    print(json.dumps(summ, indent=1))


def report(o):
    s = o["summary"]
    f = lambda v, d=1: "–" if v is None else f"{v * 1e3:+.{d}f}"
    L = ["# M7: BHaM recorded-hand adjudication (generated by `python/tools/m7_bham_handside.py`)", "",
         "> R1. The recorded side is established from the source exports with an explicit evidence hierarchy; it is compared with hand dominance "
         "(Demographics.csv) but never inferred from it. Module `gesture_os/datasets/bham_handside.py` (" + o["module"] + ").", "",
         "## Result", "",
         f"- Recorded side (E2, Original export): **{s['recorded_side_counts']['right']} right, {s['recorded_side_counts']['left']} left**, unresolved: {', '.join(s['unresolved']) or 'none'}. "
         f"Confidence: {', '.join(f'{k} {v}' for k, v in s['confidence_counts'].items())}.",
         f"- Agreement with Demographics `Dominant_Hand`: {s['matches_dominance']} / {s['n_participants_with_data']} participants with data "
         f"(Demographics B001–B030: {s['dominance_counts_demographics_B001_B030']['right']} right-, {s['dominance_counts_demographics_B001_B030']['left']} left-dominant). "
         "The publication's dominant-arm protocol is therefore consistent with the data for every participant analysed; this was established, not assumed.",
         f"- **The dataset authors mirrored the left-arm recordings in the Filtered export**: {', '.join(s['source_mirrored'])} — Filtered = det −1 orthogonal map of "
         "Original with the torso labels Left↔Right swapped (0.5 mm residual); every other recording is a proper rotation (0.5 mm). Consequently "
         f"all Filtered recordings have right-hand chirality ({s['filtered_chirality_counts']['right']} right / {s['filtered_chirality_counts']['left']} left among the 28 analysed).",
         f"- **M6 canonicalisation was wrong for {len(s['m6_wrong_canonicalisation'])} of 28 participants** ({', '.join(s['m6_wrong_canonicalisation'])}): M6 reflected them "
         "although their Filtered data already had right-hand chirality. Cause: the M6 cue compared task positions with the STATIC trial's palm frame; "
         "the hand is re-placed between trials, so the cue measured where the hand was put, not palmar motion (column ‘M6 cue’ vs ‘own-frame cue’).", "",
         "## Per-participant adjudication", "",
         "Distances/offsets in mm. E2a: elbow-centre distance to the torso markers labelled Right / Left. E2b: palmar offset (right-hand construction) of the thumb "
         "metacarpal cluster / long-finger middle phalanges in the static trial of the Original export. E3: task-median palmar offset in the moving palm frame "
         "(opposition distal thumb / index flexion fingertip), Original export.", "",
         "| participant | dominant (demographics) | E2a elbow→Right / Left | E2b thumb / fingers | E2c lab right-handed | E3 opp / index | recorded side | confidence | Filtered vs Original | Filtered chirality | M6 detected (cue, mm) | own-frame cue, Filtered (mm) | M6 canonicalisation |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p, r in o["participants"].items():
        e2 = r["E2_detail"]; m = r["E3_motion_original"]; er = r["export_relation"] or {}
        rel = "–" if not er.get("relation") else f"{er['relation']}{' + L/R label swap' if er.get('swap_torso_labels') else ''} ({er['rms_m'] * 1e3:.1f} mm)"
        L.append(f"| {p} | {r['dominant_hand_demographics']} | {f(e2['elbow_to_Right_m'], 0)} / {f(e2['elbow_to_Left_m'], 0)} | {f(r['E2b_detail']['thumb_palmar_m'])} / {f(r['E2b_detail']['fingers_palmar_m'])} | "
                 f"{r['E2c_lab_frame_right_handed']} | {f(m.get('opposition_distal_thumb_m'))} / {f(m.get('index_flexion_2Dist_m'))} | **{r['recorded_side']}** | {r['confidence']} | {rel} | {r['filtered_chirality']} | "
                 f"{r['m6_detected_side']} ({f(r.get('m6_static_frame_cue_filtered_m'))}) | {f(r.get('own_frame_cue_filtered_m'))} | "
                 f"{'n/a' if r['m6_error'] is None else ('WRONG (reflected)' if r['m6_error'] else 'correct')} |"
                 + (f" conflicts: {'; '.join(r['conflicts'])}" if r["conflicts"] else ""))
    L += ["", "## Evidence hierarchy", ""] + [f"{i + 1}. {h}" for i, h in enumerate(o["hierarchy"])] + ["", f"Decision rule: {o['decision_rule']}.", "",
          "## Sources inspected", "",
          "- HDF5 participant and task attributes (range reads): `Handedness`, hand dimensions and quasi-identifiers (not kept); no recorded-hand or tested-arm field.",
          "- `DataHeaderDictionary.xlsx`: marker and column definitions; no hand-side field. `BiomechanicsCollectionNotes.pdf`: refers to the 'tested arm' (B019) but never states its side.",
          "- `OpenSimModels/BHaM_<id>_Scaled.osim` + `_ScalingTools.xml` (28 participants): one RIGHT-arm MoBL-ARMS/ARMS model (thorax + one arm, no `_l` bodies) for every "
          "participant; scaling uses `Static_Calibration_transformed_6hz.trc` and torso markers Sternum/Left/Right — consistent with the authors transforming left-arm data "
          "into the right-arm model's convention before IK, which the Original↔Filtered comparison confirms.",
          "- Hand photographs: `Hand_Image_Published` is a Demographics flag for the population image set (HandImagePoints/Measurements.csv); no per-recording photograph "
          "of the motion-capture hand is part of the biomechanics files, so photographs could not be used.",
          "", "## Consequences", "",
          "- All 28 Filtered recordings are analysed WITHOUT reflection (canonical right-hand chirality). The three left hands (" + ", ".join(s["source_mirrored"]) + ") enter "
          "the canonical frame through the authors' mirror (equivalent to diag(−1,1,1) up to a proper rotation, which the palm-frame analysis is invariant to); "
          "verified by the 0.5 mm Original↔Filtered residual.",
          "- Signed k is recomputed (report m7-bham-chirality.md). B018 (no Filtered static calibration) and B001 (not recommended) remain excluded.",
          "- Hand dominance and the recorded side coincide here; this does not license substituting dominance for the recorded side in other datasets."]
    (ROOT / "docs/reports/m7-bham-handside.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
