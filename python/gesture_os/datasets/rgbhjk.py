"""RGB-HJK adapter v2 (rgbhjk-adapter@2, mapping rgbhjk-mapping@2) — M5 semantic audit.

Dataset: Yadav & Narayan (2026), "A Markerless RGB-Based Dataset of Continuous Hand Joint Kinematics in Functional
Grasping Tasks", Data 11(6):142, doi:10.3390/data11060142; files: Kaggle shubham2770/hand-joint-data-for-daily-activities
(doi:10.34740/kaggle/dsv/16123762), CC BY 4.0. Evidence level R1 (MediaPipe estimates from monocular RGB).

MEASUREMENT (publication §2.5, confirmed by owner review in M5): each value is the THREE-DIMENSIONAL INCLUDED ANGLE at a
joint between the vectors from that joint to its proximal and its distal landmark (180 deg = collinear). It is NOT an
anatomical flexion angle: at multi-axis joints (MCP, thumb CMC) it mixes flexion, abduction and the palm geometry.
The adapter keeps the original values verbatim as `included_angle_3d_deg` and compares the model ONLY in this same
measurement space, by computing the included angle from GOS-Hand-1 forward-kinematic landmarks (TRIPLETS below).

IDENTIFIERS — publication Table 5 vs the files (see docs/reports/m5-rgbhjk-semantics.md):
  Table 5 wording: Trial_ID = trial index, Grasp_ID = grasp category.
  Files: Trial_ID in 1..5; Grasp_ID in 1..25 (5 per Trial_ID, a running counter; the trailing rest row of one Trial
  carries the previous Grasp_ID). Postures are near-identical across the 5 Grasp_IDs inside a Trial_ID (mean distance
  16 deg; position means equal within ~3 deg) and very different between Trial_IDs (96 deg).
  => In the files, Trial_ID behaves as the grasp category and Grasp_ID as the instance (repetition) counter, i.e. the
  literal Table 5 wording does not match the recorded values. Status: CONFLICT_RESOLVED_BY_DATA (flagged; confirmation
  from the authors requested). The original IDs are always kept verbatim (`source_trial_id`, `source_grasp_id`).
  Grasp NAMES per block are NOT assigned: the description order is not confirmed by the posture signatures.
"""
from __future__ import annotations
import math
import numpy as np

ADAPTER_VERSION = "rgbhjk-adapter@3"
MAPPING_VERSION = "rgbhjk-mapping@3"   # M6: neutral ID names + paper-literal alternative (values/grouping unchanged from @2)
SOURCE = {"name": "RGB-HJK", "doi_publication": "10.3390/data11060142", "doi_dataset": "10.34740/kaggle/dsv/16123762",
          "kaggle_ref": "shubham2770/hand-joint-data-for-daily-activities", "licence": "CC BY 4.0",
          "estimator": "MediaPipe Hands (21 3D landmarks) on monocular RGB video", "evidence_level": "R1"}
COLUMNS = ["Thumb_CMC", "Thumb_MCP", "Thumb_IP", "Index_MCP", "Index_PIP", "Middle_MCP", "Middle_PIP",
           "Ring_MCP", "Ring_PIP", "Little_MCP", "Little_PIP"]
QUANTITY = "included_angle_3d_deg"
# (proximal landmark, joint landmark, distal landmark), MediaPipe indices. Publication §2.5: vectors from the joint to its
# proximal and distal landmarks. For MCP and thumb CMC the proximal landmark is the wrist (0) — the only proximal
# landmark in MediaPipe's chain; this choice is stated explicitly here (TRIPLET_STATUS).
TRIPLETS = {
    "Thumb_CMC": (0, 1, 2), "Thumb_MCP": (1, 2, 3), "Thumb_IP": (2, 3, 4),
    "Index_MCP": (0, 5, 6), "Index_PIP": (5, 6, 7), "Middle_MCP": (0, 9, 10), "Middle_PIP": (9, 10, 11),
    "Ring_MCP": (0, 13, 14), "Ring_PIP": (13, 14, 15), "Little_MCP": (0, 17, 18), "Little_PIP": (17, 18, 19)}
TRIPLET_STATUS = "definition CONFIRMED (publication §2.5); landmark triplets follow MediaPipe chain topology (wrist as proximal landmark for MCP/CMC)"
INTERPRETATION = {
    "I1_ids": {"statement": "files: Trial_ID = grasp-category block, Grasp_ID = running instance counter (repetition = (Grasp_ID-1)%5+1)",
               "publication_table5": "Trial_ID = trial index, Grasp_ID = grasp category",
               "status": "CONFLICT_RESOLVED_BY_DATA", "evidence": "docs/reports/m5-rgbhjk-semantics.md"},
    "I2_block_names": {"statement": "grasp names per block NOT assigned (posture signatures do not confirm the description order)",
                       "status": "UNRESOLVED"},
    "I1_status_owner": {"statement": "M6 owner decision: the data-driven mapping is the PROVISIONAL internal mapping; the paper-literal "
                                      "interpretation is kept as an explicit alternative; author clarification still requested",
                         "status": "PROVISIONAL_INTERNAL_MAPPING"},
    "participants_handedness": {"statement": "publication: 10 right-handed participants; hand side per recording not stated in the files. "
                                             "RGB-HJK does not independently validate left-hand performance", "status": "FROM_PUBLICATION"},
    "release": {"statement": "Kaggle archive (version DOI 10.34740/kaggle/dsv/16123762): Processed/*.xlsx rows are exactly the active "
                             "(non-NaN) rows of Raw/*.xlsx — 28,111 of 28,111 identical in values, Time_sec, Trial_ID and Grasp_ID",
                "status": "VERIFIED_FROM_FILES"},
    "I3_angle_definition": {"statement": "3D included angle at the joint between vectors to proximal and distal landmarks (180 deg = collinear)",
                            "status": "CONFIRMED_BY_PUBLICATION"}}
# What each observed included angle can and cannot tell about GOS-Hand-1 joints
OBSERVABILITY = {
    "Thumb_CMC": {"joints": ["thumb_cmc_flex", "thumb_cmc_abd"], "observable": "one scalar function of both; decomposition NOT inferred"},
    "Thumb_MCP": {"joints": ["thumb_mcp_flex"], "observable": "planar hinge in GOS-Hand-1: magnitude of flexion (sign ambiguous at 180 deg)"},
    "Thumb_IP": {"joints": ["thumb_ip_flex"], "observable": "planar hinge: magnitude of flexion (sign ambiguous at 180 deg)"},
    **{f"{F}_PIP": {"joints": [f"{f}_pip_flex"], "observable": "planar hinge: magnitude of flexion (sign ambiguous at 180 deg)"}
       for F, f in (("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Little", "pinky"))},
    **{f"{F}_MCP": {"joints": [f"{f}_mcp_flex", f"{f}_mcp_abd"],
                    "observable": "one scalar function of flexion, abduction and the wrist->MCP direction; NOT a flexion angle"}
       for F, f in (("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Little", "pinky"))}}
NOT_INFERRED = ["thumb_cmc_flex", "thumb_cmc_abd", "index_mcp_abd", "middle_mcp_abd", "ring_mcp_abd", "pinky_mcp_abd",
                "index_dip_flex", "middle_dip_flex", "ring_dip_flex", "pinky_dip_flex"]
CONDITIONAL_ASSUMPTION = {f"{f}_mcp_abd": 0.0 for f in ("index", "middle", "ring", "pinky")}
PLANAR = ["Thumb_MCP", "Thumb_IP", "Index_PIP", "Middle_PIP", "Ring_PIP", "Little_PIP"]
PLANAR_JOINT = {"Thumb_MCP": "thumb_mcp_flex", "Thumb_IP": "thumb_ip_flex", "Index_PIP": "index_pip_flex",
                "Middle_PIP": "middle_pip_flex", "Ring_PIP": "ring_pip_flex", "Little_PIP": "pinky_pip_flex"}
MCP = {"Index_MCP": "index", "Middle_MCP": "middle", "Ring_MCP": "ring", "Little_MCP": "pinky"}


def included_angles(L: np.ndarray, names=COLUMNS) -> np.ndarray:
    """Model-side observation function: included angles (rad) from 21 landmarks; mirror-invariant."""
    out = np.empty(len(names))
    for i, k in enumerate(names):
        a, b, c = TRIPLETS[k]
        u, v = L[a] - L[b], L[c] - L[b]
        out[i] = math.acos(max(-1.0, min(1.0, float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))))))
    return out


def rows_from_table(header: list[str], rows: list[tuple]) -> list[dict]:
    """Normalise a "Data" sheet. Keeps the ORIGINAL values verbatim (`included_angle_3d_deg`), the original IDs, an
    observability mask per angle, t_ns (int). An all-NaN row is kept (empty values, all-false mask) so gaps stay explicit."""
    idx = {h: i for i, h in enumerate(header)}
    missing = [c for c in ["Time_sec", "Trial_ID", "Grasp_ID"] + COLUMNS if c not in idx]
    if missing:
        raise ValueError(f"RGB-HJK table is missing columns {missing}")
    out = []
    for r in rows:
        t = r[idx["Time_sec"]]
        if t is None:
            continue
        raw, mask = {}, {}
        for c in COLUMNS:
            v = r[idx[c]]
            ok = v is not None and isinstance(v, (int, float)) and math.isfinite(v)
            if ok and not (0.0 <= v <= 180.0 + 1e-9):
                raise ValueError(f"{c}={v}: an included angle must lie in [0, 180] deg")
            mask[c] = bool(ok)
            if ok:
                raw[c] = float(v)
        g, tr = int(r[idx["Grasp_ID"]]), int(r[idx["Trial_ID"]])
        out.append({"t_ns": int(round(float(t) * 1e9)), "source_trial_id": tr, "source_grasp_id": g,
                    "observed_block_id": tr, "observed_repetition_id": (g - 1) % 5 + 1,
                    "paper_literal_alternative": {"trial_index": tr, "grasp_category": g},
                    "block": tr, "repetition": (g - 1) % 5 + 1, QUANTITY: raw, "valid": mask,
                    "angles_rad": {c: math.radians(v) for c, v in raw.items()}})
    return out


def to_reference_session(subject_id: str, frames: list[dict], kind: str, sigma_rad: dict | None = None,
                         max_hz: float | None = None) -> dict:
    """gesture-os/reference-session@1 (R1). Per frame: original values (`included_angle_3d_deg`, verbatim), radians in
    `derived_angles`, validity mask, original IDs. No joint_angles are written. Hand side is not stated by the files."""
    trials, last_t = {}, {}
    for f in frames:
        if not f[QUANTITY]:
            continue
        key = (f["block"], f["repetition"])
        if max_hz and key in last_t and f["t_ns"] - last_t[key] < 1e9 / max_hz:
            continue
        last_t[key] = f["t_ns"]
        tr = trials.setdefault(key, {"trial_id": f"B{f['block']}R{f['repetition']}", "task": "custom",
                                     "task_label": f"observed block {f['block']} (grasp name unresolved)", "task_label_status": "UNRESOLVED",
                                     "source_ids": {"Trial_ID": f["source_trial_id"], "Grasp_ID": f["source_grasp_id"]},
                                     "observed_block_id": f["observed_block_id"], "observed_repetition_id": f["observed_repetition_id"],
                                     "paper_literal_alternative": f["paper_literal_alternative"],
                                     "hand": "unknown", "effort": "comfortable", "repetition": f["repetition"], "frames": []})
        tr["frames"].append({"t_ns": f["t_ns"], QUANTITY: dict(f[QUANTITY]), "derived_angles": dict(f["angles_rad"]),
                             "derived_angle_valid": dict(f["valid"])})
    return {
        "schema": "gesture-os/reference-session@1", "units": {"length": "m", "angle": "rad", "time": "ns"},
        "session": {"session_id": f"RGBHJK-{subject_id}-{kind}", "participant_code": f"RGBHJK-S{subject_id}",
                    "protocol_version": "RGB-HJK (dataset authors' protocol)", "adapter": ADAPTER_VERSION, "mapping": MAPPING_VERSION},
        "consent": {"status": "granted", "form_version": "dataset authors' statement: informed consent, anonymised",
                    "retention_until": "per dataset licence (CC BY 4.0)", "allows_sharing": True},
        "subject": {"dominant_hand": "unknown", "hands_recorded": ["unknown"],
                    "note": "demographics file listed on Kaggle is absent from the archive; nothing else imported"},
        "reference_source": {**SOURCE, "kind": "external_dataset", "landmark_definition": "mediapipe-21 (landmarks not distributed)",
                             "coordinate_frame": {"description": "angles only (frame-free); no coordinates distributed", "handedness_of_axes": "right-handed"},
                             "calibration": {"note": "monocular RGB, no metric calibration"}},
        "derived_angle_definitions": {k: {"quantity": "included_angle_3d", "landmark_triplet": list(v), "status": TRIPLET_STATUS,
                                          "source_column": k, "source_unit": "deg", "uncertainty_rad": (sigma_rad or {}).get(k)}
                                      for k, v in TRIPLETS.items()},
        "interpretation": INTERPRETATION, "trials": [trials[k] for k in sorted(trials)],
    }


# ----------------------------------------------------------------------------------- observation-space comparison
class IncludedAngleModel:
    """GOS-Hand-1 in the measurement space of RGB-HJK.

    Two comparisons, kept separate:
    (a) PLANAR joints (thumb MCP/IP, finger PIP): in GOS-Hand-1 the included angle is exactly pi - |q| (FK-verified in
        tests), so the observation determines |q|; the fitted value is reported with that sign convention (q >= 0).
    (b) MCP and thumb CMC: one observed scalar for two DOF. NOT decomposed. Reported in observation space only:
        the model's included angle at the neutral configuration (q = 0), the reachable interval of the included angle
        over a stated joint box, and — clearly labelled CONDITIONAL — the flexion that reproduces the observation if
        abduction were exactly 0 (a diagnostic, never an estimate of the real joint).
    No visualization bound is used as a feasibility limit; proximity to those UI bounds is a separate diagnostic."""

    def __init__(self, model, sigma_rad: float = math.radians(1.0)):
        self.m, self.sigma = model, sigma_rad
        self.base = {**model.preset("neutral"), **CONDITIONAL_ASSUMPTION}

    def predict(self, q: dict) -> np.ndarray:
        return included_angles(self.m.forward({**self.base, **q}, "right").landmarks)

    def neutral_angles(self) -> dict:
        return dict(zip(COLUMNS, map(float, self.predict({}))))

    def mcp_curve(self, finger: str, flex: np.ndarray, abd: float = 0.0) -> np.ndarray:
        k = COLUMNS.index({"index": "Index_MCP", "middle": "Middle_MCP", "ring": "Ring_MCP", "pinky": "Little_MCP"}[finger])
        return np.array([self.predict({f"{finger}_mcp_flex": float(a), f"{finger}_mcp_abd": abd})[k] for a in flex])

    def conditional_mcp_flex(self, finger: str, obs_rad: float, grid=None) -> dict:
        """Flexion (abduction fixed at 0) whose model included angle equals the observation; both roots when the curve
        has a maximum. CONDITIONAL diagnostic only."""
        grid = np.radians(np.arange(-60.0, 120.01, 0.25)) if grid is None else grid
        y = self.mcp_curve(finger, grid)
        kmax = int(np.argmax(y))
        out = {"model_max_included_rad": float(y[kmax]), "flex_at_max_rad": float(grid[kmax]), "roots_rad": []}
        d = y - obs_rad
        for i in range(len(grid) - 1):
            if d[i] == 0 or d[i] * d[i + 1] < 0:
                t = d[i] / (d[i] - d[i + 1]) if d[i] != d[i + 1] else 0.0
                out["roots_rad"].append(float(grid[i] + t * (grid[i + 1] - grid[i])))
        out["reachable_with_zero_abduction"] = bool(out["roots_rad"])
        return out

    def planar_fit(self, obs_rad: dict) -> dict:
        """|q| = pi - observed included angle for planar joints (exact in GOS-Hand-1); residual computed by FK."""
        q = {PLANAR_JOINT[c]: math.pi - obs_rad[c] for c in PLANAR if c in obs_rad}
        pred = self.predict(q)
        return {"q": q, "residual_rad": {c: float(pred[COLUMNS.index(c)] - obs_rad[c]) for c in PLANAR if c in obs_rad},
                "sign_ambiguous": {c: bool(obs_rad[c] > math.pi - math.radians(2)) for c in PLANAR if c in obs_rad}}
