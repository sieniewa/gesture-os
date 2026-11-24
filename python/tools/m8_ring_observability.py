"""M8 ring observability on GOS-Hand-1 (R0: model analysis, not sensing evidence).

  python tools/m8_ring_observability.py
Writes web/samples/m8_ring_observability.json and docs/reports/m8-ring-observability.md.

Question: if a ring is tracked relative to a wristband, which of the 20 finger DOFs (+ 2 wrist DOFs) become identifiable?
The band sits on the distal forearm, so a ring pose measured in the BAND frame depends on the wrist angles too.
Sensing models (hypothetical, matched to published system classes, not to products):
  EM5   position (3) + ring-axis direction (2) of the ringed phalanx in the band frame (AuraRing-class electromagnetic tracking)
  POS3  position only (3) (e.g. magnet/magnetometer class, uTrack-class)
  ORI2  ring-axis direction only (2) relative to the band (IMU-pair class without heading; roll about the phalanx axis is not
        defined by this landmark model)
  WRIST band-only knowledge of the wrist angles (2), e.g. from a separate wrist sensor; can be combined with any of the above
Placement: ring on the proximal phalanx (midpoint MCP->PIP) of a finger, or on the thumb proximal phalanx (MCP->IP); a
hypothetical middle-phalanx placement is included as a contrast.
Method: finite-difference Jacobian of the stacked observations w.r.t. the 22 joint angles at several poses (presets), rank and
per-joint identifiability (joint column outside the numerical null space of the observation Jacobian). Wrist convention
R = Rz(-dev) Rx(flex) about the wrist landmark (approved software convention).
"""
from __future__ import annotations
import itertools, json, math, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402

M = HandModel()
JOINTS = [j for j in M.joint_names]                      # 20 finger + wrist_flex, wrist_dev
FINGER = {"thumb": (2, 3), "index": (5, 6), "middle": (9, 10), "ring": (13, 14), "pinky": (17, 18)}
MIDDLE_PHALANX = {"index": (6, 7), "middle": (10, 11), "ring": (14, 15), "pinky": (18, 19), "thumb": (3, 4)}
POSES = ("neutral", "open", "fist", "point", "spread", "pinch")
EPS = 1e-5


def rot_wrist(flex, dev):
    cx, sx, cz, sz = math.cos(flex), math.sin(flex), math.cos(-dev), math.sin(-dev)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]); Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Rx


def landmarks_band(q: dict) -> np.ndarray:
    qq = {k: (0.0 if v is None else v) for k, v in q.items()}
    L = np.asarray(M.forward({k: v for k, v in qq.items() if not k.startswith("wrist")}, "right").landmarks, float)
    return (L - L[0]) @ rot_wrist(qq.get("wrist_flex", 0.0), qq.get("wrist_dev", 0.0)).T


def observe(L: np.ndarray, rings, sensing: str) -> np.ndarray:
    out = []
    for finger, seg in rings:
        a, b = (MIDDLE_PHALANX if seg == "middle" else FINGER)[finger]
        p, u = 0.5 * (L[a] + L[b]), (L[b] - L[a]) / np.linalg.norm(L[b] - L[a])
        if sensing in ("EM5", "POS3"):
            out.append(p)
        if sensing in ("EM5", "ORI2"):
            out.append(u)                                  # unit vector: 2 independent components (rank shows it)
    return np.concatenate(out) if out else np.zeros(0)


def analyse(rings, sensing, wrist_known: bool, pose: str):
    q0 = {j: 0.0 for j in JOINTS}; q0.update({k: v for k, v in M.preset(pose).items() if v is not None})
    f0 = observe(landmarks_band(q0), rings, sensing)
    J = np.zeros((len(f0), len(JOINTS)))
    for i, j in enumerate(JOINTS):
        q = dict(q0); q[j] += EPS
        J[:, i] = (observe(landmarks_band(q), rings, sensing) - f0) / EPS
    if wrist_known:                                         # direct wrist observation adds identity rows for the wrist DOFs
        W = np.zeros((2, len(JOINTS))); W[0, JOINTS.index("wrist_flex")] = 1; W[1, JOINTS.index("wrist_dev")] = 1
        J = np.vstack([J * 10.0, W])                       # metres vs radians: scaling does not change rank / null space
    s = np.linalg.svd(J, compute_uv=False) if J.size else np.zeros(0)
    tol = (s.max() * 1e-6) if len(s) else 1.0
    _, sv, Vt = np.linalg.svd(J, full_matrices=True) if J.size else (None, np.zeros(0), np.eye(len(JOINTS)))
    full = np.zeros(len(JOINTS)); full[:len(sv)] = sv
    null = Vt[full <= tol]
    nw = np.sqrt((null ** 2).sum(0)) if len(null) else np.zeros(len(JOINTS))
    touched = np.abs(J).max(0) > 1e-9
    ident = [JOINTS[i] for i in range(len(JOINTS)) if touched[i] and nw[i] < 1e-6]
    partial = [JOINTS[i] for i in range(len(JOINTS)) if touched[i] and nw[i] >= 1e-6]
    return {"rank": int((full > tol).sum()), "n_obs": int(J.shape[0]), "identifiable": ident, "sensed_but_confounded": partial}


CONFIGS = {
    "index_ring": [("index", "proximal")],
    "thumb_ring": [("thumb", "proximal")],
    "thumb+index_rings": [("thumb", "proximal"), ("index", "proximal")],
    "index_ring_middle_phalanx (hypothetical)": [("index", "middle")],
    "rings_on_all_five": [(f, "proximal") for f in FINGER],
}


def main():
    res = {}
    for (name, rings), sensing, wk in itertools.product(CONFIGS.items(), ("EM5", "POS3", "ORI2"), (False, True)):
        per_pose = {p: analyse(rings, sensing, wk, p) for p in POSES}
        common = sorted(set.intersection(*(set(v["identifiable"]) for v in per_pose.values())), key=JOINTS.index)
        anyp = sorted(set.union(*(set(v["identifiable"]) for v in per_pose.values())), key=JOINTS.index)
        conf = sorted(set.union(*(set(v["sensed_but_confounded"]) for v in per_pose.values())) - set(common), key=JOINTS.index)
        res[f"{name} | {sensing} | wrist {'known' if wk else 'unknown'}"] = {
            "rings": rings, "sensing": sensing, "wrist_known": wk, "identifiable_at_all_poses": common, "identifiable_at_some_poses": anyp,
            "sensed_but_confounded": conf, "rank_by_pose": {p: v["rank"] for p, v in per_pose.items()}, "n_obs": per_pose["neutral"]["n_obs"],
            "n_identifiable_of_22": len(common)}
    out = {"schema": "gesture-os/m8-ring-observability@1", "milestone": "M8", "evidence_level": "R0 (model analysis)", "model_version": json.loads((ROOT / "spec/hand_model.json").read_text())["model_version"],
           "joints": JOINTS, "poses": list(POSES), "results": res, "method": __doc__.split("Method:", 1)[1].split('"""')[0].strip()}
    (ROOT / "web/samples/m8_ring_observability.json").write_text(json.dumps(out, indent=1))
    report(out)
    for k, v in res.items():
        print(f"{k}: {v['n_identifiable_of_22']} -> {', '.join(v['identifiable_at_all_poses'])}")


def short(js):
    return ", ".join(j.replace("_flex", "-f").replace("_abd", "-a").replace("_dev", "-d") for j in js) or "none"


def report(o):
    L = ["# M8: what a tracked ring can observe on GOS-Hand-1 (generated by `python/tools/m8_ring_observability.py`)", "",
         "> R0 model analysis (no sensing data). Identifiable = the joint's column lies outside the null space of the observation Jacobian "
         "at every tested pose (local, noise-free). It shows what a ring CAN determine in principle, not what any device achieves.", "",
         "| configuration | sensing | wrist | identifiable at all poses | sensed but confounded |", "|---|---|---|---|---|"]
    for k, v in o["results"].items():
        name = k.split(" | ")[0]
        L.append(f"| {name} | {v['sensing']} | {'known' if v['wrist_known'] else 'unknown'} | {short(v['identifiable_at_all_poses'])} ({v['n_identifiable_of_22']}/22) | {short(v['sensed_but_confounded'])} |")
    L += ["", "Sensing models and method:", "", o["method"], "",
          "**Reading.** A ring on a proximal phalanx sees only the joints proximal to it (the wrist and that finger's MCP; for the thumb the CMC "
          "and MCP). PIP/DIP (thumb IP) of the ringed finger and every un-ringed finger stay unobservable from the ring alone; with the wrist "
          "unknown, wrist and MCP are confounded unless the ring gives both position and direction. A ring therefore complements a wrist modality "
          "(it anchors one finger's MCP and the wrist in absolute geometric terms) but does not by itself make 20-DOF tracking identifiable."]
    (ROOT / "docs/reports/m8-ring-observability.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
