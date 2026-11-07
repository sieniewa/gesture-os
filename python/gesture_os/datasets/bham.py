"""BHaM adapter (bham-adapter@1): Biomechanics Hand Modeling database, biomechanics dataset (marker-based motion capture +
OpenSim IK). Kaggle maximilliantdiaz/bham-biomechanics-hand-modeling-dataset (doi:10.34740/kaggle/ds/7895310), licence
CC BY 4.0 (Kaggle licence field); described in the preprint doi:10.1101/2025.08.21.671503 and (per the M4 directive) in
Scientific Data 2026, doi:10.1038/s41597-026-06939-4 (publication text not retrieved in this session).

STRUCTURE (inspected M4 by HTTP range reads of BiomechanicsDataset.hdf5, 97.6 GB; NOT downloaded):
  /<participant B001..B030>/<task>/JointAngles/{OriginalTrajectories, FilteredTrajectories, InverseKinematics}
  attrs: FrequencyMotionCapture_Hz = 100, TaskName, TaskType, TrialBounds (+ _Columns), TrialsTotal
  FilteredTrajectories: columns Frame, time, then 48 markers x (X, Y, Z) in mm (31 hand markers: metacarpal markers
    2-4 ProxMC/2-5 DistMC, thumb clusters 1MC1-6, 1Prox1-3, 1Dist1-3, one marker per long-finger phalanx nProx/nMed/nDist)
  InverseKinematics: 49 OpenSim 4.4 coordinates in deg (ARMS hand + MoBL-ARMS model), e.g. cmc_flexion, cmc_abduction,
    mp_flexion, ip_flexion, 2mcp_flexion, 2mcp_abduction, 2pm_flexion, 2md_flexion, ...
  participant attrs include quasi-identifiers (age, sex, race, MRI date): the adapter keeps ONLY handedness and hand
  length/width.

INTERPRETATION: IK coordinates are angles of a DIFFERENT kinematic model (ARMS: oblique, subject-scaled axes). They are
label-comparable to GOS-Hand-1 joints, not axis-identical; they are stored as derived angles with their definition and are
never written as GOS joint angles. Markers are skin-mounted (soft-tissue artefact), not joint centres. Evidence level:
optical mocap may support R2 only once measurement uncertainty is documented; until then R1.
"""
from __future__ import annotations
import math
import numpy as np

ADAPTER_VERSION = "bham-adapter@1"
SOURCE = {"name": "BHaM biomechanics dataset", "doi_dataset": "10.34740/kaggle/ds/7895310", "doi_preprint": "10.1101/2025.08.21.671503",
          "doi_publication_per_directive": "10.1038/s41597-026-06939-4", "kaggle_ref": "maximilliantdiaz/bham-biomechanics-hand-modeling-dataset",
          "licence": "CC BY 4.0", "estimator": "Vicon marker trajectories (mm) + OpenSim 4.4 inverse kinematics (ARMS hand model)",
          "evidence_level": "R1", "evidence_note": "R2 candidate pending documented marker/IK uncertainty"}
KEEP_PARTICIPANT_ATTRS = ("Handedness", "HandLength_cm", "HandWidth_cm")
LABEL_COMPARABLE = {           # BHaM IK coordinate -> GOS-Hand-1 joint with the same anatomical LABEL (axes differ)
    "cmc_flexion": "thumb_cmc_flex", "cmc_abduction": "thumb_cmc_abd", "mp_flexion": "thumb_mcp_flex", "ip_flexion": "thumb_ip_flex",
    "2mcp_flexion": "index_mcp_flex", "2mcp_abduction": "index_mcp_abd", "2pm_flexion": "index_pip_flex", "2md_flexion": "index_dip_flex",
    "3mcp_flexion": "middle_mcp_flex", "3mcp_abduction": "middle_mcp_abd", "3pm_flexion": "middle_pip_flex", "3md_flexion": "middle_dip_flex",
    "4mcp_flexion": "ring_mcp_flex", "4mcp_abduction": "ring_mcp_abd", "4pm_flexion": "ring_pip_flex", "4md_flexion": "ring_dip_flex",
    "5mcp_flexion": "pinky_mcp_flex", "5mcp_abduction": "pinky_mcp_abd", "5pm_flexion": "pinky_pip_flex", "5md_flexion": "pinky_dip_flex"}
THUMB_TASKS = ("RoM_Th_FE", "RoM_Th_ABAD_Palmar", "RoM_Th_ABAD_Radial", "RoM_Th_Opp_Tip", "RoM_Th_Opp_Base")


def keep_participant_attrs(attrs: dict) -> dict:
    """Data minimisation: drop everything except handedness and hand dimensions."""
    out = {}
    for k in KEEP_PARTICIPANT_ATTRS:
        if k in attrs:
            v = attrs[k]
            out[k] = v.decode() if isinstance(v, bytes) else (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else str(v))
    return out


def ik_table(data: np.ndarray, columns: list[str]) -> dict:
    """Split an InverseKinematics array into time (s) and coordinates (rad). NaN stays NaN (never filled)."""
    if columns[0] != "time" or data.shape[1] != len(columns):
        raise ValueError("unexpected InverseKinematics layout")
    return {"time_s": data[:, 0].astype(float), "coords_rad": {c: np.radians(data[:, i].astype(float)) for i, c in enumerate(columns[1:], 1)}}


def marker_table(data: np.ndarray, columns: list[str], markers: list[str]) -> dict:
    """FilteredTrajectories -> time (s) and {marker: (N, 3) in metres}; NaN = gap (kept)."""
    if columns[:2] != ["Frame", "time"] or data.shape[1] != 2 + 3 * len(markers):
        raise ValueError("unexpected trajectory layout")
    X = data[:, 2:].reshape(len(data), len(markers), 3) / 1000.0
    return {"time_s": data[:, 1].astype(float), "markers_m": {m: X[:, i] for i, m in enumerate(markers)}}


def summarise_task(ik: dict, markers: dict | None = None, hand_prefix_digits: bool = True) -> dict:
    """Ranges of the label-comparable IK coordinates and marker gap fraction (for audits; not validation results)."""
    out = {"n_frames": int(len(ik["time_s"])), "ik_range_deg": {}}
    for c in LABEL_COMPARABLE:
        if c in ik["coords_rad"]:
            v = np.degrees(ik["coords_rad"][c])
            out["ik_range_deg"][c] = [float(np.nanmin(v)), float(np.nanmax(v))] if np.isfinite(v).any() else None
    if markers:
        hand = [m for m in markers["markers_m"] if m[0].isdigit()] if hand_prefix_digits else list(markers["markers_m"])
        out["hand_marker_gap_fraction"] = float(np.mean([np.isnan(markers["markers_m"][m]).any(axis=1).mean() for m in hand]))
    return out


def to_reference_session(participant: str, task: str, ik: dict, attrs: dict, max_hz: float | None = 10.0) -> dict:
    """gesture-os/reference-session@1 with the IK coordinates as derived angles (definition: ARMS model coordinate)."""
    t, last, frames = ik["time_s"], -math.inf, []
    for i in range(len(t)):
        if max_hz and t[i] - last < 1.0 / max_hz - 1e-9:
            continue
        vals = {c: float(v[i]) for c, v in ik["coords_rad"].items() if c in LABEL_COMPARABLE and math.isfinite(v[i])}
        if vals:
            frames.append({"t_ns": int(round(t[i] * 1e9)), "derived_angles": vals})
            last = t[i]
    task_map = {"RoM_Th_ABAD_Palmar": "thumb_palmar_abduction", "RoM_Th_ABAD_Radial": "thumb_radial_abduction",
                "RoM_Th_Opp_Tip": "thumb_opposition", "RoM_Th_Opp_Base": "thumb_opposition", "RoM_Ind_FE": "finger_flexion",
                "RoM_Ind_ABAD": "finger_spread", "Isometric_TP_50MVC": "pinch_tip", "Isometric_TP_MVC": "pinch_tip",
                "Isometric_LP_50MVC": "pinch_lateral", "Isometric_LP_MVC": "pinch_lateral", "Static_Calibration": "neutral"}
    hand = str(attrs.get("Handedness", "unknown")).lower()
    return {
        "schema": "gesture-os/reference-session@1", "units": {"length": "m", "angle": "rad", "time": "ns"},
        "session": {"session_id": f"BHAM-{participant}-{task}", "participant_code": f"BHAM-{participant}",
                    "protocol_version": "BHaM (dataset authors' protocol)", "adapter": ADAPTER_VERSION},
        "consent": {"status": "granted", "form_version": "dataset authors' statement (deidentified participant IDs)",
                    "retention_until": "per dataset licence (CC BY 4.0)", "allows_sharing": True},
        "subject": {"dominant_hand": hand if hand in ("left", "right") else "unknown", "hands_recorded": ["unknown"],
                    "kept_attributes": keep_participant_attrs(attrs)},
        "reference_source": {**SOURCE, "kind": "external_dataset", "landmark_definition": "none (skin markers, not MediaPipe landmarks)",
                             "coordinate_frame": {"description": "joint coordinates of the subject-scaled OpenSim ARMS model", "handedness_of_axes": "right-handed"},
                             "calibration": {"note": "measurement uncertainty not documented in the files inspected"}},
        "derived_angle_definitions": {c: {"definition": f"OpenSim ARMS hand model coordinate '{c}' (deg in source, rad here)",
                                          "label_comparable_gos_joint": g, "status": "LABEL-COMPARABLE, AXES DIFFER"} for c, g in LABEL_COMPARABLE.items()},
        "trials": [{"trial_id": task, "task": task_map.get(task, "custom"), "task_label": task, "hand": "unknown",
                    "effort": "maximal" if task.endswith("_MVC") and "50" not in task else ("not_applicable" if task.startswith("RoM") or task == "Static_Calibration" else "comfortable"),
                    "repetition": 1, "frames": frames}],
    }
