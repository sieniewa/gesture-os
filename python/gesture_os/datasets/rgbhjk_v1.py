"""HISTORICAL — RGB-HJK adapter v1 (rgbhjk-adapter@1), status PRE_SEMANTIC_AUDIT (M5). Frozen to reproduce the M4
outputs; superseded by gesture_os/datasets/rgbhjk.py (rgbhjk-adapter@2). Do not use for new results.

RGB-HJK adapter (rgbhjk-adapter@1). Dataset: "A Markerless RGB-Based Dataset of Continuous Hand Joint Kinematics in
Functional Grasping Tasks" (Yadav & Narayan, Data 2026, 11(6):142, doi:10.3390/data11060142); files: Kaggle
shubham2770/hand-joint-data-for-daily-activities (doi:10.34740/kaggle/dsv/16123762), licence CC BY 4.0.

WHAT THE FILES CONTAIN (inspected, M4): per subject one workbook (Raw/ and Processed/), sheet "Data" with Time_sec,
Trial_ID, Grasp_ID and 11 angles in DEGREES: Thumb_CMC, Thumb_MCP, Thumb_IP, {Index,Middle,Ring,Little}_{MCP,PIP};
sheet "Metadata" (subject id, counts, fps, cleaning note). Raw rows outside active holds are NaN by design (all 11 angles).
The participants_demographics.csv and Grip_Legend.csv listed on the Kaggle page are NOT in the downloaded archive.

INTERPRETATION (explicit, versioned; each item carries a verification status):
  I1 Trial_ID is the grasp-type BLOCK and Grasp_ID a sequential repetition counter (1-25; repetition = (Grasp_ID-1)%5+1).
     Evidence: within-block posture distance 16 deg vs same-position-across-blocks 96 deg (all 10 subjects, M4 report).
     Status: INFERRED FROM DATA.
  I2 Block k corresponds to the k-th grasp in the dataset description order: 1 power grasp (bottle), 2 tripod (pen),
     3 static power hold (smartphone), 4 precision pinch (thin paper), 5 lateral pinch (book).
     Status: UNVERIFIED (the grip legend is missing from the archive).
  I3 (angle definition, hypothesis H1) each angle is the unsigned interior angle at the named MediaPipe landmark between
     the vectors to its proximal and distal neighbours (180 deg = straight), see ANGLE_DEFINITION.
     Status: UNVERIFIED (consistent with the value ranges; the publication's methods text could not be retrieved).
These are MediaPipe ESTIMATES from monocular RGB video (R1), not measured anatomy. DIP angles are not provided.
"""
from __future__ import annotations
import math
import numpy as np

ADAPTER_VERSION = "rgbhjk-adapter@1"
SOURCE = {"name": "RGB-HJK", "doi_publication": "10.3390/data11060142", "doi_dataset": "10.34740/kaggle/dsv/16123762",
          "kaggle_ref": "shubham2770/hand-joint-data-for-daily-activities", "licence": "CC BY 4.0",
          "estimator": "MediaPipe Hands (21 3D landmarks) on monocular RGB video", "evidence_level": "R1"}
COLUMNS = ["Thumb_CMC", "Thumb_MCP", "Thumb_IP", "Index_MCP", "Index_PIP", "Middle_MCP", "Middle_PIP",
           "Ring_MCP", "Ring_PIP", "Little_MCP", "Little_PIP"]
ANGLE_DEFINITION = {           # (proximal neighbour, vertex, distal neighbour) MediaPipe indices; hypothesis H1
    "Thumb_CMC": (0, 1, 2), "Thumb_MCP": (1, 2, 3), "Thumb_IP": (2, 3, 4),
    "Index_MCP": (0, 5, 6), "Index_PIP": (5, 6, 7), "Middle_MCP": (0, 9, 10), "Middle_PIP": (9, 10, 11),
    "Ring_MCP": (0, 13, 14), "Ring_PIP": (13, 14, 15), "Little_MCP": (0, 17, 18), "Little_PIP": (17, 18, 19)}
INTERPRETATION = {
    "I1_block_semantics": {"statement": "Trial_ID = grasp-type block; Grasp_ID = sequential repetition (1-25)", "status": "INFERRED_FROM_DATA"},
    "I2_block_to_grasp": {"statement": "blocks 1-5 = power, tripod, static power hold, precision pinch, lateral pinch", "status": "UNVERIFIED"},
    "I3_angle_definition": {"statement": "unsigned interior angle at the vertex landmark (H1), 180 deg = straight", "status": "UNVERIFIED"}}
GRASPS = {1: ("power_grasp", "custom"), 2: ("tripod", "custom"), 3: ("static_power_hold", "custom"),
          4: ("precision_pinch", "pinch_pulp"), 5: ("lateral_pinch", "pinch_lateral")}

# which GOS-Hand-1 joints each observed angle constrains (canonical model, MCP abduction held at an explicit assumption)
COMPARABLE = {
    "Thumb_CMC": {"joints": ["thumb_cmc_flex", "thumb_cmc_abd"], "note": "one scalar for two DOF: only a combination is observable"},
    "Thumb_MCP": {"joints": ["thumb_mcp_flex"], "note": "planar hinge in GOS-Hand-1: interior = pi - |q| (sign not observable)"},
    "Thumb_IP": {"joints": ["thumb_ip_flex"], "note": "planar hinge: interior = pi - |q| (sign not observable)"},
    **{f"{F}_PIP": {"joints": [f"{f}_pip_flex"], "note": "planar hinge: interior = pi - |q| (sign not observable)"}
       for F, f in (("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Little", "pinky"))},
    **{f"{F}_MCP": {"joints": [f"{f}_mcp_flex", f"{f}_mcp_abd"],
                    "note": "depends on flexion AND abduction and on the wrist-to-MCP direction; abduction not observable"}
       for F, f in (("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Little", "pinky"))}}
UNOBSERVED = ["index_dip_flex", "middle_dip_flex", "ring_dip_flex", "pinky_dip_flex",
              "index_mcp_abd", "middle_mcp_abd", "ring_mcp_abd", "pinky_mcp_abd"]
ASSUMPTIONS = {f"{f}_mcp_abd": 0.0 for f in ("index", "middle", "ring", "pinky")}   # declared, never presented as observed
FIT_JOINTS = ["thumb_cmc_flex", "thumb_cmc_abd", "thumb_mcp_flex", "thumb_ip_flex",
              "index_mcp_flex", "index_pip_flex", "middle_mcp_flex", "middle_pip_flex",
              "ring_mcp_flex", "ring_pip_flex", "pinky_mcp_flex", "pinky_pip_flex"]


def interior_angles(L: np.ndarray) -> np.ndarray:
    """Hypothesis-H1 angles (rad, COLUMNS order) from 21 landmarks (works for any handedness: mirror-invariant)."""
    out = np.empty(len(COLUMNS))
    for i, k in enumerate(COLUMNS):
        a, b, c = ANGLE_DEFINITION[k]
        u, v = L[a] - L[b], L[c] - L[b]
        out[i] = math.acos(max(-1.0, min(1.0, float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))))))
    return out


def rows_from_table(header: list[str], rows: list[tuple]) -> list[dict]:
    """Normalise a "Data" sheet into frames: t_ns (int), block, grasp_id, repetition, angles_rad {name: rad} (only
    finite values; an all-NaN row is kept with angles_rad = {} so time gaps stay explicit)."""
    idx = {h: i for i, h in enumerate(header)}
    missing = [c for c in ["Time_sec", "Trial_ID", "Grasp_ID"] + COLUMNS if c not in idx]
    if missing:
        raise ValueError(f"RGB-HJK table is missing columns {missing}")
    out = []
    for r in rows:
        t = r[idx["Time_sec"]]
        if t is None:
            continue
        ang = {}
        for c in COLUMNS:
            v = r[idx[c]]
            if v is not None and isinstance(v, (int, float)) and math.isfinite(v):
                if not (0.0 <= v <= 180.0 + 1e-9):
                    raise ValueError(f"{c}={v}: interior angles must lie in [0, 180] deg")
                ang[c] = math.radians(float(v))
        g = int(r[idx["Grasp_ID"]])
        out.append({"t_ns": int(round(float(t) * 1e9)), "block": int(r[idx["Trial_ID"]]), "grasp_id": g,
                    "repetition": (g - 1) % 5 + 1, "angles_rad": ang})
    return out


def to_reference_session(subject_id: str, frames: list[dict], kind: str, max_hz: float | None = None) -> dict:
    """Build a gesture-os/reference-session@1 document (R1). Observed angles go to frames[].derived_angles (with their
    definition); NO joint_angles are written (those would be model estimates). Hand side is not stated by the files."""
    trials = {}
    last_t = {}
    for f in frames:
        if not f["angles_rad"]:
            continue
        key = (f["block"], f["repetition"])
        if max_hz and key in last_t and f["t_ns"] - last_t[key] < 1e9 / max_hz:
            continue
        last_t[key] = f["t_ns"]
        name, task = GRASPS[f["block"]]
        tr = trials.setdefault(key, {"trial_id": f"B{f['block']}R{f['repetition']}", "task": task, "task_label": name,
                                     "task_label_status": INTERPRETATION["I2_block_to_grasp"]["status"],
                                     "hand": "unknown", "effort": "comfortable", "repetition": f["repetition"], "frames": []})
        tr["frames"].append({"t_ns": f["t_ns"], "derived_angles": dict(f["angles_rad"])})
    return {
        "schema": "gesture-os/reference-session@1", "units": {"length": "m", "angle": "rad", "time": "ns"},
        "session": {"session_id": f"RGBHJK-{subject_id}-{kind}", "participant_code": f"RGBHJK-S{subject_id}",
                    "protocol_version": "RGB-HJK (dataset authors' protocol)", "adapter": ADAPTER_VERSION},
        "consent": {"status": "granted", "form_version": "dataset authors' statement: informed consent, anonymised",
                    "retention_until": "per dataset licence (CC BY 4.0)", "allows_sharing": True},
        "subject": {"dominant_hand": "unknown", "hands_recorded": ["unknown"],
                    "note": "demographics file listed on Kaggle is absent from the archive; nothing else imported"},
        "reference_source": {**SOURCE, "kind": "external_dataset", "landmark_definition": "mediapipe-21 (landmarks not distributed)",
                             "coordinate_frame": {"description": "angles only (frame-free); no coordinates distributed",
                                                  "handedness_of_axes": "right-handed"},
                             "calibration": {"note": "monocular RGB, no metric calibration"}},
        "derived_angle_definitions": {k: {"vertex_landmarks": list(v), "definition": INTERPRETATION["I3_angle_definition"]["statement"],
                                          "status": INTERPRETATION["I3_angle_definition"]["status"]} for k, v in ANGLE_DEFINITION.items()},
        "interpretation": INTERPRETATION,
        "trials": [trials[k] for k in sorted(trials)],
    }


# --------------------------------------------------------------------------------------------- model fitting
class AngleFitter:
    """Per-frame least-squares fit of the canonical model to observed interior angles (H1 observation model).

    Unknowns: FIT_JOINTS. MCP abduction is held at ASSUMPTIONS (declared, not observed); DIP joints are UNOBSERVED and
    returned as None. Residual = (h(q) - observed) / sigma_obs; weak prior (q / sigma_prior) only to regularise the
    unobservable directions; soft penalty outside visualization bounds (not anatomical ROM). Identifiability per joint is
    judged from the observation rows only (std_from_data <= tol)."""

    def __init__(self, model, sigma_obs_rad: float = math.radians(3), sigma_prior_rad: float = math.radians(360),
                 tol_rad: float = math.radians(5), limit_weight: float = 10.0):
        self.m, self.so, self.sp, self.tol, self.lw = model, sigma_obs_rad, sigma_prior_rad, tol_rad, limit_weight
        self.base = {**model.preset("neutral"), **ASSUMPTIONS}
        vb = model.spec.visualization_bounds
        self.lo = np.array([vb[j][0] for j in FIT_JOINTS]); self.hi = np.array([vb[j][1] for j in FIT_JOINTS])

    def h(self, x) -> np.ndarray:
        return interior_angles(self.m.forward({**self.base, **dict(zip(FIT_JOINTS, x))}, "right").landmarks)

    def fit(self, obs: dict, x0=None) -> dict:
        from scipy.optimize import least_squares
        cols = [i for i, c in enumerate(COLUMNS) if c in obs]
        y = np.array([obs[COLUMNS[i]] for i in cols])

        def res(x):
            r = (self.h(x)[cols] - y) / self.so
            lim = self.lw * (np.maximum(self.lo - x, 0) + np.maximum(x - self.hi, 0))
            return np.concatenate([r, x / self.sp, lim])
        cold = [0.5 * (self.lo + self.hi), np.clip(np.full(len(FIT_JOINTS), 0.6), self.lo, self.hi)]
        starts = [np.asarray(x0, float)] if x0 is not None else cold
        best = None
        for k, s in enumerate(starts):
            r = least_squares(res, s, method="trf", x_scale=1.0, max_nfev=100, diff_step=1e-7)
            if best is None or r.cost < best.cost:
                best = r
        if x0 is not None and best.cost > 0.5 * len(cols):          # warm start poor (> 1 sigma rms): try cold starts too
            for s in cold:
                r = least_squares(res, s, method="trf", x_scale=1.0, max_nfev=100, diff_step=1e-7)
                if r.cost < best.cost:
                    best = r
        x = best.x
        # identifiability from the OBSERVATION model only, central differences at the solution (a straight joint sits on
        # the acos kink: its central derivative ~0 -> locally non-identifiable, sign ambiguous)
        hstep = 1e-6
        J = np.array([(self.h(x + e)[cols] - self.h(x - e)[cols]) / (2 * hstep) for e in np.eye(len(x)) * hstep]).T / self.so
        U, sv, Vt = np.linalg.svd(J, full_matrices=True)
        svf = np.zeros(Vt.shape[0]); svf[:len(sv)] = sv
        tol = max(sv.max() * 1e-6, 1e-12) if len(sv) else 1e-12
        with np.errstate(divide="ignore", over="ignore"):
            inv = np.where(svf > tol, 1.0 / np.maximum(svf, 1e-150) ** 2, 0.0)
        std = np.sqrt(np.maximum(np.diag((Vt.T * inv) @ Vt), 0.0))
        nullw = np.sqrt(((Vt[svf <= tol]) ** 2).sum(axis=0)) if (svf <= tol).any() else np.zeros(len(x))
        std = np.where(nullw > 0.1, np.inf, std)
        pred = self.h(x)
        resid = {COLUMNS[i]: float(pred[i] - obs[COLUMNS[i]]) for i in cols}
        return {"q": dict(zip(FIT_JOINTS, map(float, x))), "std_from_data": dict(zip(FIT_JOINTS, map(float, std))),
                "identifiable": {j: bool(s <= self.tol) for j, s in zip(FIT_JOINTS, std)},
                "residual_rad": resid, "predicted_rad": dict(zip(COLUMNS, map(float, pred))),
                "unobserved": {j: None for j in UNOBSERVED if j not in ASSUMPTIONS}, "assumed": dict(ASSUMPTIONS),
                "at_bound": [j for j, v, lo, hi in zip(FIT_JOINTS, x, self.lo, self.hi) if v <= lo + 1e-6 or v >= hi - 1e-6],
                "cost": float(best.cost)}

    def full_pose(self, fit_result: dict) -> dict:
        """Joint vector for display: fitted joints + DECLARED assumptions; unobserved DIP joints stay None (FK then marks
        the fingertips invalid - nothing is invented)."""
        q = {**self.base, **fit_result["q"]}
        for j in UNOBSERVED:
            if j not in ASSUMPTIONS:
                q[j] = None
        return q
