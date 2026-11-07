"""Thumb opposition *reachability* — a geometric plausibility check of the placeholder
model, NOT evidence of anatomical accuracy."""
import math
import numpy as np
import pytest

T = ["thumb_cmc_flex", "thumb_cmc_abd", "thumb_mcp_flex", "thumb_ip_flex"]
TIP = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}


def closest_thumb_reach(model, base, target_idx, n=2500, seed=0):
    lim = model.spec.limits
    rng = np.random.default_rng(seed)
    best = (np.inf, None)
    for _ in range(n):
        v = np.array([rng.uniform(*lim[t]) for t in T])
        L = model.forward({**base, **dict(zip(T, v))}).landmarks
        d = np.linalg.norm(L[4] - L[target_idx])
        if d < best[0]:
            best = (d, v)
    d, v = best
    step = 0.05
    while step > 1e-4:
        improved = False
        for k in range(4):
            for s in (-step, step):
                w = v.copy(); w[k] = np.clip(w[k] + s, *lim[T[k]])
                L = model.forward({**base, **dict(zip(T, w))}).landmarks
                dd = np.linalg.norm(L[4] - L[target_idx])
                if dd < d:
                    d, v, improved = dd, w, True
        if not improved:
            step /= 2
    return d, v


def test_pinch_preset_contact(model):
    L = model.forward(model.preset("pinch")).landmarks
    assert np.linalg.norm(L[4] - L[8]) < 0.010


@pytest.mark.parametrize("finger", list(TIP))
def test_thumb_can_oppose_each_fingertip(model, finger):
    base = model.preset("neutral")
    base.update({f"{finger}_mcp_flex": math.radians(55), f"{finger}_pip_flex": math.radians(50),
                 f"{finger}_dip_flex": math.radians(20)})
    d, v = closest_thumb_reach(model, base, TIP[finger])
    assert d < 0.010, f"thumb cannot reach {finger} tip (min {d*1000:.1f} mm)"
