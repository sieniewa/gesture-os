"""E1 acceptance-gate evaluator (M9). Input: an E1 results log (schema gesture-os/e1-results@1); output: per-gate verdicts with
exact intervals, pooled and per participant. A point estimate never counts as 'demonstrated'.

E1 results log (per participant):
  {"schema": "gesture-os/e1-results@1", "vocabulary": [...gesture names...],
   "participants": {"<id>": {
      "activation": {"attempts": int, "detected": int},
      "false_actions": {"events": int, "monitored_hours": float, "background_hours": float},
      "recognition": {"within_session": {"trials": int, "correct": int}, "after_recalibration": {"trials": int, "correct": int}},
      "recalibration": {"duration_s": [float, ...]},
      "latency": {"action_s": [...], "feedback_s": [...], "safe_stop_s": [...]}}}}
"""
from __future__ import annotations
import math
import numpy as np
from scipy.stats import beta, chi2, binom

GATE_SCHEMA = "gesture-os/e1-acceptance-gates@1"
RESULTS_SCHEMA = "gesture-os/e1-results@1"


def clopper_pearson(k: int, n: int, conf: float = 0.95) -> tuple[float, float]:
    if n <= 0:
        return (math.nan, math.nan)
    a = 1 - conf
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


def poisson_rate_ci(events: int, exposure: float, conf: float = 0.95) -> tuple[float, float]:
    """Exact (Garwood) interval for a Poisson rate: events / exposure."""
    if exposure <= 0:
        return (math.nan, math.nan)
    a = 1 - conf
    lo = 0.0 if events == 0 else float(chi2.ppf(a / 2, 2 * events)) / 2
    hi = float(chi2.ppf(1 - a / 2, 2 * events + 2)) / 2
    return lo / exposure, hi / exposure


def exposure_needed(target_rate: float, events: int = 0, conf: float = 0.95) -> float:
    """Monitored exposure for which `events` events give an upper bound equal to target_rate (two-sided conf, upper tail)."""
    return float(chi2.ppf(1 - (1 - conf) / 2, 2 * events + 2)) / 2 / target_rate


def trials_needed_for_proportion(target: float, conf: float = 0.95) -> int:
    """Smallest n with zero failures whose Clopper-Pearson lower bound reaches target."""
    a = (1 - conf) / 2
    return int(math.ceil(math.log(a) / math.log(target)))


def quantile_ci(x, q: float, conf: float = 0.95) -> tuple[float, float, float]:
    """Point estimate and distribution-free order-statistic interval for the q-quantile (nan bounds if n too small)."""
    x = np.sort(np.asarray(x, float)); n = len(x)
    if n == 0:
        return (math.nan, math.nan, math.nan)
    point = float(np.quantile(x, q, method="higher"))
    a = (1 - conf) / 2
    lo_i = int(binom.ppf(a, n, q)) - 1          # order statistics (0-based)
    hi_i = int(binom.ppf(1 - a, n, q))
    lo = float(x[lo_i]) if 0 <= lo_i < n else math.nan
    hi = float(x[hi_i]) if hi_i < n else math.nan
    return point, lo, hi


def _get(d: dict, path: str):
    for k in path.split("."):
        d = d.get(k, {}) if isinstance(d, dict) else {}
    return d


def evaluate(gates: dict, results: dict) -> dict:
    if gates.get("schema") != GATE_SCHEMA or results.get("schema") != RESULTS_SCHEMA:
        raise ValueError("unexpected gate or results schema")
    conf = gates["statistics"]["confidence"]
    P = results.get("participants", {})
    out = {"schema": "gesture-os/e1-gate-report@1", "confidence": conf, "n_participants": len(P), "gates": []}
    for g in gates["gates"]:
        r = {"id": g["id"], "status": g["status"], "kind": g.get("kind", "gate"), "target": g["target"], "comparator": g["comparator"], "unit": g["unit"]}
        if g["id"].startswith("A3"):
            n = len(results.get("vocabulary", []))
            r.update(value=n, point_pass=g["target"][0] <= n <= g["target"][1], demonstrated=g["target"][0] <= n <= g["target"][1])
        elif g["unit"] == "proportion":
            key = g["data"].split(" ")[0]
            per = {}
            K = N = 0
            for pid, d in P.items():
                v = _get(d, key) if "." in key else {}
                if key.startswith("activation"):
                    v = d.get("activation", {}); k, n = v.get("detected", 0), v.get("attempts", 0)
                else:
                    k, n = v.get("correct", 0), v.get("trials", 0)
                if n:
                    lo, hi = clopper_pearson(k, n, conf)
                    per[pid] = {"k": k, "n": n, "value": k / n, "ci": [lo, hi], "point_pass": k / n >= g["target"], "demonstrated": lo >= g["target"]}
                    K += k; N += n
            lo, hi = clopper_pearson(K, N, conf) if N else (math.nan, math.nan)
            r.update(value=K / N if N else None, n=N, ci=[lo, hi], per_participant=per,
                     point_pass=bool(N) and K / N >= g["target"] and all(p["point_pass"] for p in per.values()),
                     demonstrated=bool(N) and lo >= g["target"] and all(p["demonstrated"] for p in per.values()),
                     participants_below_target=[p for p, v in per.items() if not v["point_pass"]])
            if g["id"].startswith("A1"):
                r["attempts_needed_zero_miss"] = trials_needed_for_proportion(g["target"], conf)
        elif g["unit"] == "events/hour":
            per = {}
            E = H = 0.0
            for pid, d in P.items():
                f = d.get("false_actions", {}); e, h = int(f.get("events", 0)), float(f.get("monitored_hours", 0.0))
                if h > 0:
                    lo, hi = poisson_rate_ci(e, h, conf)
                    per[pid] = {"events": e, "hours": h, "rate": e / h, "ci": [lo, hi], "background_hours": f.get("background_hours")}
                    E += e; H += h
            lo, hi = poisson_rate_ci(int(E), H, conf) if H else (math.nan, math.nan)
            r.update(events=int(E), monitored_hours=H, value=E / H if H else None, ci=[lo, hi], per_participant=per,
                     point_pass=bool(H) and E / H <= g["target"], demonstrated=bool(H) and hi <= g["target"],
                     hours_needed_if_zero_events=exposure_needed(g["target"], 0, conf),
                     hours_needed_given_events=exposure_needed(g["target"], int(E), conf))
        elif g["comparator"] == "<=" and "quantile" in g:
            key = g["data"].split(".")[1]
            allv = np.concatenate([np.asarray(d.get("latency", {}).get(key, []), float) for d in P.values()]) if P else np.zeros(0)
            pt, lo, hi = quantile_ci(allv, g["quantile"], conf)
            per = {pid: dict(zip(("p95", "ci_lo", "ci_hi"), quantile_ci(d.get("latency", {}).get(key, []), g["quantile"], conf)),
                             n=len(d.get("latency", {}).get(key, []))) for pid, d in P.items()}
            r.update(n=int(len(allv)), value=pt, ci=[lo, hi], per_participant=per,
                     point_pass=bool(len(allv)) and pt <= g["target"], demonstrated=bool(len(allv)) and not math.isnan(hi) and hi <= g["target"])
        elif g["comparator"] == "max<=":
            if g["data"].startswith("latency"):
                key = g["data"].split(".")[1]; get = lambda d: d.get("latency", {}).get(key, [])
            else:
                get = lambda d: d.get("recalibration", {}).get("duration_s", [])
            per = {pid: {"n": len(get(d)), "max": float(max(get(d))) if get(d) else None,
                         "exceedances": int(sum(v > g["target"] for v in get(d)))} for pid, d in P.items()}
            allv = [v for d in P.values() for v in get(d)]
            exc = int(sum(v > g["target"] for v in allv))
            r.update(n=len(allv), value=float(max(allv)) if allv else None, exceedances=exc, per_participant=per,
                     point_pass=bool(allv) and exc == 0, demonstrated=bool(allv) and exc == 0)
        if r.get("kind") == "warning":
            r["triggered"] = bool(r.get("participants_below_target"))
        out["gates"].append(r)
    hard = [g for g in out["gates"] if g["status"] == "APPROVED"]
    out["all_approved_demonstrated"] = all(g.get("demonstrated") for g in hard)
    out["warnings"] = [g["id"] for g in out["gates"] if g.get("triggered")]
    return out
