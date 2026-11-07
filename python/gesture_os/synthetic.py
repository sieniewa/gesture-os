"""Synthetic sequence generation. Output is ALWAYS labelled provenance.kind='synthetic'.
Synthetic prediction errors are artificial noise and say nothing about real sensing accuracy."""
from __future__ import annotations
import math
import numpy as np

from .kinematics import HandModel
from .schema import PoseFrame, PoseSequence, Provenance


def preset_tour(model: HandModel, order=("neutral", "open", "spread", "point", "pinch", "fist", "neutral"),
                frames_per_segment=30, fps=30.0, handedness="right") -> PoseSequence:
    frames = []
    names = model.spec.finger_joint_names
    dt = int(round(1e9 / fps))
    t = 0
    for a, b in zip(order[:-1], order[1:]):
        pa, pb = model.preset(a), model.preset(b)
        for k in range(frames_per_segment):
            s = k / frames_per_segment
            w = 0.5 - 0.5 * math.cos(math.pi * s)  # smooth ease
            frames.append(PoseFrame(t_ns=t, joints={n: (1 - w) * pa[n] + w * pb[n] for n in names}))
            t += dt
    pb = model.preset(order[-1])
    frames.append(PoseFrame(t_ns=t, joints={n: pb[n] for n in names}))
    return PoseSequence(handedness=handedness, frames=frames, label="Preset tour (synthetic)",
                        provenance=Provenance(kind="synthetic", source="gesture_os.synthetic.preset_tour",
                                              generator="gesture_os 0.5.0", notes="Smooth interpolation between presets."))


def noisy_prediction(model: HandModel, ref: PoseSequence, sigma_rad=0.06, bias_rad=0.03, seed=7,
                     dropout_joints=("pinky_dip_flex",), dropout_every=10, ambiguous_joint="thumb_cmc_abd") -> PoseSequence:
    """Artificial 'estimate': AR(1)-correlated noise + bias, clamped to VISUALIZATION bounds (not anatomical ROM); periodic unavailable joints."""
    rng = np.random.default_rng(seed)
    names = model.spec.finger_joint_names
    lim = model.spec.visualization_bounds
    state = np.zeros(len(names))
    out = []
    for i, f in enumerate(ref.frames):
        state = 0.85 * state + math.sqrt(1 - 0.85 ** 2) * rng.normal(0, sigma_rad, len(names))
        joints, status, unc = {}, {}, {}
        for k, n in enumerate(names):
            v = f.joints[n] + bias_rad + state[k]
            joints[n] = round(float(min(max(v, lim[n][0]), lim[n][1])), 9)
            status[n] = "estimated"
            unc[n] = sigma_rad
        if dropout_every and i % dropout_every == 0:
            for n in dropout_joints:
                joints[n] = None
                status[n] = "unavailable"
                unc.pop(n, None)
        if ambiguous_joint and i % 25 == 5:
            status[ambiguous_joint] = "ambiguous"
            unc[ambiguous_joint] = 3 * sigma_rad
        out.append(PoseFrame(t_ns=f.t_ns, joints=joints, status=status, uncertainty=unc,
                             tracking_valid=not (i % 60 == 59)))
    return PoseSequence(handedness=ref.handedness, frames=out, label="Synthetic noisy estimate",
                        provenance=Provenance(kind="synthetic", source="gesture_os.synthetic.noisy_prediction",
                                              generator="gesture_os 0.5.0", sensing_modality="none",
                                              notes=f"AR(1) noise sigma={sigma_rad} rad, bias={bias_rad} rad, seed={seed}. "
                                                    "Errors are artificial and NOT indicative of any sensor."))
