"""Thumb opposition REACHABILITY within visualization bounds — geometric plausibility of the provisional
4-DOF thumb, NOT evidence of anatomical accuracy and not a contact model (no collision / soft tissue)."""
import numpy as np
import pytest

TIP = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}


def min_thumb_tip_distance(model, finger, n=1500, seed=0):
    lim = model.spec.visualization_bounds
    J = ["thumb_cmc_abd", "thumb_cmc_flex", "thumb_mcp_flex", "thumb_ip_flex",
         f"{finger}_mcp_flex", f"{finger}_pip_flex", f"{finger}_dip_flex"]
    base = model.preset("neutral")
    rng = np.random.default_rng(seed)
    def cost(v):
        L = model.forward({**base, **dict(zip(J, v))}).landmarks
        return float(np.linalg.norm(L[4] - L[TIP[finger]]))
    best = min(((cost(v), v) for v in (np.array([rng.uniform(*lim[j]) for j in J]) for _ in range(n))), key=lambda t: t[0])
    c, v = best
    step = 0.05
    while step > 1e-4:
        improved = False
        for k in range(len(J)):
            for s in (-step, step):
                w = v.copy(); w[k] = np.clip(w[k] + s, *lim[J[k]])
                cc = cost(w)
                if cc < c:
                    c, v, improved = cc, w, True
        if not improved:
            step /= 2
    return c


@pytest.mark.parametrize("finger", list(TIP))
def test_thumb_tip_can_meet_each_fingertip(model, finger):
    d = min_thumb_tip_distance(model, finger)
    assert d < 0.002, f"thumb-{finger} minimum distance {d*1000:.1f} mm"


def test_pinch_preset_geometric_contact(model):
    L = model.forward(model.preset("pinch")).landmarks
    assert np.linalg.norm(L[4] - L[8]) < 0.002
