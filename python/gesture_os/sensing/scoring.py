"""M8 feasibility scoring with explicit weights and sensitivity analysis (research tool; no component selection).

Inputs: research/m8/assessment.json (scores 0-5 with [low, high] ranges, claim type, evidence ids, justification) and
research/m8/evidence.json (sources). validate() enforces traceability: every score has a justification and a claim type,
every cited evidence id exists, every 'measured_fact' score cites at least one source, ranges contain the point value.
"""
from __future__ import annotations
import numpy as np

CLAIM_TYPES = ("measured_fact", "paper_claim", "engineering_estimate", "hypothesis")


def validate(assessment: dict, evidence: dict) -> list[str]:
    ids = {s["id"] for s in evidence["sources"]}
    crit = list(assessment["criteria"])
    errs = []
    for pname, w in assessment["weight_profiles"].items():
        if set(w) != set(crit):
            errs.append(f"profile {pname}: criteria mismatch")
        if abs(sum(w.values()) - 1.0) > 1e-3 or min(w.values()) < 0:
            errs.append(f"profile {pname}: weights must be >= 0 and sum to 1")
    for a, d in assessment["architectures"].items():
        if set(d["scores"]) != set(crit):
            errs.append(f"{a}: missing/extra criteria")
        for c, s in d["scores"].items():
            lo, hi = s["range"]
            if not (0 <= lo <= s["v"] <= hi <= 5):
                errs.append(f"{a}.{c}: range {s['range']} must contain v={s['v']} within 0..5")
            if s.get("type") not in CLAIM_TYPES:
                errs.append(f"{a}.{c}: claim type {s.get('type')!r}")
            if not s.get("why"):
                errs.append(f"{a}.{c}: no justification")
            for e in s.get("evidence", []):
                if e not in ids:
                    errs.append(f"{a}.{c}: unknown evidence id {e}")
            if s.get("type") == "measured_fact" and not s.get("evidence"):
                errs.append(f"{a}.{c}: measured_fact without evidence")
    for a, row in assessment.get("observability", {}).get("matrix", {}).items():
        if a not in assessment["architectures"]:
            errs.append(f"observability row {a} is not an architecture")
        for cap, (lvl, _) in row.items():
            if lvl not in assessment["observability"]["levels"]:
                errs.append(f"observability {a}.{cap}: level {lvl}")
    return errs


def matrices(assessment: dict):
    archs = list(assessment["architectures"]); crit = list(assessment["criteria"])
    V = np.array([[assessment["architectures"][a]["scores"][c]["v"] for c in crit] for a in archs], float)
    LO = np.array([[assessment["architectures"][a]["scores"][c]["range"][0] for c in crit] for a in archs], float)
    HI = np.array([[assessment["architectures"][a]["scores"][c]["range"][1] for c in crit] for a in archs], float)
    return archs, crit, V, LO, HI


def weighted(V: np.ndarray, w: np.ndarray) -> np.ndarray:
    return V @ (w / w.sum())


def ranks(scores: np.ndarray) -> np.ndarray:
    """1 = best; ties broken by order (stable)."""
    order = np.argsort(-scores, kind="stable")
    r = np.empty(len(scores), int); r[order] = np.arange(1, len(scores) + 1)
    return r


def sensitivity(V, LO, HI, w, n=5000, concentration=30.0, seed=0, vary_scores=True, vary_weights=True):
    """Monte Carlo: weights ~ Dirichlet(concentration * w + 0.05) around the profile, scores ~ triangular(lo, v, hi).
    Returns P(rank 1), P(top 2) and mean rank per architecture."""
    rng = np.random.default_rng(seed)
    k = len(V)
    first, top2, rsum = np.zeros(k), np.zeros(k), np.zeros(k)
    for _ in range(n):
        ww = rng.dirichlet(concentration * w + 0.05) if vary_weights else w
        S = rng.triangular(np.minimum(LO, V - 1e-9), V, np.maximum(HI, V + 1e-9)) if vary_scores else V
        r = ranks(weighted(S, ww))
        first += r == 1; top2 += r <= 2; rsum += r
    return {"p_first": first / n, "p_top2": top2 / n, "mean_rank": rsum / n}


def global_weight_sensitivity(V, n=5000, seed=1, mask=None):
    """Uniform random weights over the simplex (Dirichlet(1)); mask selects criteria allowed to carry weight."""
    rng = np.random.default_rng(seed)
    k, m = V.shape
    first = np.zeros(k)
    for _ in range(n):
        w = rng.dirichlet(np.ones(m))
        if mask is not None:
            w = w * mask
        first += ranks(weighted(V, w)) == 1
    return first / n
