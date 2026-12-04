"""E1 statistical acceptance evaluator v2 (M10): explicit assumptions, stratified activation results, shadow vs actual external
actions, pre-registered observation plans, receiver-side safe stop. Statistical plan: research/m10/e1_statistical_plan.json.

Inputs
  plan        gesture-os/e1-statistical-plan@1   (targets, methods, assumptions per gate)
  observation gesture-os/e1-observation-plan@1   (registered BEFORE data collection; its SHA256 is recorded in the results)
  results     gesture-os/e1-results@2:
    {"schema": "gesture-os/e1-results@2", "vocabulary": [...], "interaction_config_id": "...",
     "observation_plan": {"plan_id": "...", "sha256": "<sha256 of the observation-plan file bytes>"},
     "dispatcher": {"mode": "disabled" | "dry_run" | "enabled", "e1b_gate_ref": null | {"file": "...", "sha256": "..."}},
     "participants": {"<pid>": {
        "activation_blocks": [{"block_id", "gesture", "condition", "started_utc", "attempts", "detected", "completed", "stop_reason"}],
        "monitoring_periods": [{"period_id", "condition", "started_utc", "monitored_hours", "completed", "stop_reason",
                                "shadow_actions", "shadow_unintended", "executed_actions", "executed_unintended"}],
        "recognition": {"within_session": {"trials", "correct"}, "after_recalibration": {"trials", "correct"}},
        "recalibration": {"duration_s": [...]},
        "latency": {"action_s": [...], "feedback_s": [...]},
        "safe_stop": {"measured_at": "receiver", "events_s": [float | null, ...]}}}}   # null = release without a stop

A verdict never appears without its assumptions; 'demonstrated' is False whenever an integrity error exists.
"""
from __future__ import annotations
import hashlib
import math

import numpy as np
from scipy.stats import chi2, chi2_contingency

from .gates import clopper_pearson, poisson_rate_ci, exposure_needed, quantile_ci

PLAN_SCHEMA = "gesture-os/e1-statistical-plan@1"
OBS_SCHEMA = "gesture-os/e1-observation-plan@1"
RESULTS_SCHEMA = "gesture-os/e1-results@2"
REPORT_SCHEMA = "gesture-os/e1-gate-report@2"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def trials_needed_given_failures(target: float, failures: int, conf: float = 0.95) -> int:
    """Smallest n such that (n - failures)/n successes give a Clopper-Pearson lower bound >= target."""
    lb = lambda n: clopper_pearson(n - failures, n, conf)[0]
    lo, hi = failures + 1, max(2 * (failures + 1), 2)
    while lb(hi) < target:
        lo, hi = hi, hi * 2
        if hi > 10 ** 9:
            raise ValueError("target unreachable")
    while lo < hi:                                   # lb is increasing in n for fixed failures
        mid = (lo + hi) // 2
        if lb(mid) >= target:
            hi = mid
        else:
            lo = mid + 1
    return lo


def _prop(k: int, n: int, target: float, conf: float) -> dict:
    lo, hi = clopper_pearson(k, n, conf) if n else (math.nan, math.nan)
    return {"k": int(k), "n": int(n), "value": k / n if n else None, "ci": [lo, hi], "point_pass": bool(n) and k / n >= target,
            "demonstrated": bool(n) and lo >= target}


def _homogeneity(table: list[tuple[int, int]]) -> dict | None:
    """Chi-square homogeneity of success probability across groups [(k, n)]; None if not testable."""
    rows = [(k, n - k) for k, n in table if n > 0]
    if len(rows) < 2 or sum(f for _, f in rows) == 0 or sum(k for k, _ in rows) == 0:
        return None
    stat, p, dof, _ = chi2_contingency(np.array(rows), correction=False)
    return {"chi2": float(stat), "dof": int(dof), "p": float(p), "flag": bool(p < 0.05)}


def _dispersion(events: list[int], hours: list[float]) -> dict | None:
    if len(events) < 2 or sum(events) == 0:
        return None
    e, h = np.asarray(events, float), np.asarray(hours, float)
    exp = e.sum() / h.sum() * h
    stat = float(((e - exp) ** 2 / exp).sum())
    p = float(chi2.sf(stat, len(e) - 1))
    return {"chi2": stat, "dof": len(e) - 1, "p": p, "flag": bool(p < 0.05)}


def _registered(item_id, started, plan_index, registered_at):
    if item_id not in plan_index:
        return "not in the observation plan"
    if not started or started < registered_at:
        return "started before plan registration (or start time missing)"
    return None


def evaluate_v2(plan: dict, observation: dict, observation_bytes: bytes, results: dict) -> dict:
    if plan.get("schema") != PLAN_SCHEMA or observation.get("schema") != OBS_SCHEMA or results.get("schema") != RESULTS_SCHEMA:
        raise ValueError("unexpected plan, observation-plan or results schema")
    conf, G = plan["confidence"], plan["gates"]
    P = results.get("participants", {})
    integrity = []
    # ---- integrity: plan identity, frozen configuration, dispatcher
    ref = results.get("observation_plan") or {}
    if ref.get("sha256") != sha256_bytes(observation_bytes) or ref.get("plan_id") != observation.get("plan_id"):
        integrity.append("results do not reference this registered observation plan (plan_id/sha256 mismatch)")
    if results.get("interaction_config_id") != observation.get("interaction_config_id"):
        integrity.append("interaction_config_id differs from the registered (frozen) configuration")
    disp = results.get("dispatcher") or {}
    mode = disp.get("mode")
    if mode not in ("disabled", "dry_run", "enabled"):
        integrity.append(f"unknown dispatcher mode {mode!r}")
    executed_total = sum(int(m.get("executed_actions", 0)) for d in P.values() for m in d.get("monitoring_periods", []))
    if mode != "enabled" and executed_total:
        integrity.append(f"{executed_total} executed external actions recorded while the dispatcher was {mode!r}")
    if mode == "enabled" and not ((disp.get("e1b_gate_ref") or {}).get("file") and (disp.get("e1b_gate_ref") or {}).get("sha256")):
        integrity.append("dispatcher 'enabled' without a reviewed E1b gate reference")
    for d in P.values():
        for m in d.get("monitoring_periods", []):
            if int(m.get("executed_unintended", 0)) > int(m.get("executed_actions", 0)) or int(m.get("shadow_unintended", 0)) > int(m.get("shadow_actions", 0)):
                integrity.append(f"period {m.get('period_id')}: unintended count exceeds total count")
    reg_at = observation.get("registered_at_utc") or ""
    ab_plan = {(b["participant"], b["block_id"]): b for b in observation.get("activation_blocks", [])}
    mp_plan = {(m["participant"], m["period_id"]): m for m in observation.get("monitoring_periods", [])}

    out = {"schema": REPORT_SCHEMA, "confidence": conf, "n_participants": len(P), "dispatcher_mode": mode,
           "integrity_errors": integrity, "general_assumptions": plan.get("general_assumptions", []),
           "interpretation": plan.get("interpretation"), "gates": []}

    def gate(gid, **kw):
        g = G[gid]
        r = {"id": gid, "target": g["target"], "comparator": g["comparator"], "assumptions": g.get("assumptions", []),
             "method": g.get("method"), "demonstration_rule": g.get("demonstration_rule"), **kw}
        if integrity:
            r["demonstrated"] = False
            r.setdefault("not_demonstrated_reasons", []).append("integrity errors")
        out["gates"].append(r)
        return r

    # ---- A1: activation, stratified, registered blocks only
    t1 = G["A1-activation"]["target"]
    seen, excluded, incomplete = set(), [], []
    strata = {"participant": {}, "gesture": {}, "condition": {}, "gesture x condition": {}, "participant x gesture x condition": {}}
    K = N = 0
    for pid, d in P.items():
        for b in d.get("activation_blocks", []):
            key = (pid, b.get("block_id"))
            why = _registered(key, b.get("started_utc"), ab_plan, reg_at)
            if why:
                excluded.append({"participant": pid, "block_id": b.get("block_id"), "reason": why,
                                 "attempts": b.get("attempts"), "detected": b.get("detected")})
                continue
            pb = ab_plan[key]
            if b.get("gesture") != pb["gesture"] or b.get("condition") != pb["condition"]:
                excluded.append({"participant": pid, "block_id": b["block_id"], "reason": "gesture/condition differ from the plan"})
                continue
            seen.add(key)
            if not b.get("completed") or int(b.get("attempts", 0)) != int(pb["planned_attempts"]):
                incomplete.append({"participant": pid, "block_id": b["block_id"], "planned": pb["planned_attempts"],
                                   "attempts": b.get("attempts"), "stop_reason": b.get("stop_reason")})
            k, n = int(b.get("detected", 0)), int(b.get("attempts", 0))
            K += k; N += n
            for sname, skey in (("participant", pid), ("gesture", pb["gesture"]), ("condition", pb["condition"]),
                                ("gesture x condition", f"{pb['gesture']} | {pb['condition']}"),
                                ("participant x gesture x condition", f"{pid} | {pb['gesture']} | {pb['condition']}")):
                s = strata[sname].setdefault(skey, [0, 0]); s[0] += k; s[1] += n
    missing = [{"participant": p, "block_id": b} for (p, b) in ab_plan if (p, b) not in seen]
    pooled = _prop(K, N, t1, conf)
    strat = {s: {k: _prop(v[0], v[1], t1, conf) for k, v in d.items()} for s, d in strata.items()}
    below = {s: [k for k, v in d.items() if not v["point_pass"]] for s, d in strat.items()}
    reasons = []
    if missing or incomplete:
        reasons.append("observation plan not completed (missing or incomplete activation blocks)")
    if not pooled["demonstrated"]:
        reasons.append("pooled lower bound below target")
    if below["participant"] or below["gesture x condition"]:
        reasons.append("a participant or gesture x condition stratum has a point estimate below target")
    het = {"participant": _homogeneity([tuple(v) for v in strata["participant"].values()]),
           "gesture x condition": _homogeneity([tuple(v) for v in strata["gesture x condition"].values()])}
    gate("A1-activation", pooled=pooled, strata=strat, strata_below_target=below, heterogeneity=het,
         misses=N - K, trials_needed_given_failures=trials_needed_given_failures(t1, N - K, conf) if N else trials_needed_given_failures(t1, 0, conf),
         excluded_blocks=excluded, incomplete_blocks=incomplete, missing_blocks=missing,
         demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)

    # ---- A2: actual vs shadow, registered completed periods
    t2 = G["A2-accidental-actions"]["target"]
    seen, excluded, incomplete, per_period = set(), [], [], []
    ev_exec_all = ev_shadow_all = 0
    hours_ok = 0.0
    ev_exec_ok = ev_shadow_ok = 0
    per_part = {}
    for pid, d in P.items():
        for m in d.get("monitoring_periods", []):
            key = (pid, m.get("period_id"))
            ee, es, h = int(m.get("executed_unintended", 0)), int(m.get("shadow_unintended", 0)), float(m.get("monitored_hours", 0.0))
            ev_exec_all += ee; ev_shadow_all += es
            why = _registered(key, m.get("started_utc"), mp_plan, reg_at)
            row = {"participant": pid, "period_id": m.get("period_id"), "condition": m.get("condition"), "hours": h,
                   "executed_unintended": ee, "shadow_unintended": es}
            if why:
                excluded.append({**row, "reason": why})
                continue
            seen.add(key)
            pm = mp_plan[key]
            if not m.get("completed") or h < float(pm["planned_hours"]) * (1 - 1e-9):
                incomplete.append({**row, "planned_hours": pm["planned_hours"], "stop_reason": m.get("stop_reason")})
                continue
            per_period.append(row)
            hours_ok += h; ev_exec_ok += ee; ev_shadow_ok += es
            pp = per_part.setdefault(pid, {"hours": 0.0, "executed_unintended": 0, "shadow_unintended": 0})
            pp["hours"] += h; pp["executed_unintended"] += ee; pp["shadow_unintended"] += es
    missing = [{"participant": p, "period_id": i} for (p, i) in mp_plan if (p, i) not in seen]
    # conservative: events observed in ANY period count against the gate; exposure only from completed registered periods
    def rate(e, h):
        lo, hi = poisson_rate_ci(e, h, conf) if h > 0 else (math.nan, math.nan)
        return {"events": int(e), "hours": h, "value": e / h if h > 0 else None, "ci": [lo, hi],
                "point_pass": h > 0 and e / h <= t2, "upper_bound_pass": h > 0 and hi <= t2,
                "hours_needed_given_events": exposure_needed(t2, int(e), conf)}
    actual, shadow = rate(ev_exec_all, hours_ok), rate(ev_shadow_all, hours_ok)
    for pp in per_part.values():
        pp["executed_ci"] = list(poisson_rate_ci(pp["executed_unintended"], pp["hours"], conf))
        pp["shadow_ci"] = list(poisson_rate_ci(pp["shadow_unintended"], pp["hours"], conf))
    reasons = []
    if mode != "enabled":
        reasons.append(f"dispatcher {mode!r}: no external actions were possible; the shadow estimate is not an A2 demonstration")
    if missing or incomplete:
        reasons.append("observation plan not completed (missing or incomplete monitoring periods)")
    if not actual["upper_bound_pass"]:
        reasons.append("upper bound above target (or no completed exposure)")
    gate("A2-accidental-actions", actual_external=actual, shadow_estimate={**shadow, "label": "engineering estimate (shadow mode), NOT A2"},
         events_outside_completed_exposure={"executed": ev_exec_all - ev_exec_ok, "shadow": ev_shadow_all - ev_shadow_ok},
         per_participant=per_part, per_period=per_period, dispersion_actual=_dispersion([r["executed_unintended"] for r in per_period], [r["hours"] for r in per_period]),
         dispersion_shadow=_dispersion([r["shadow_unintended"] for r in per_period], [r["hours"] for r in per_period]),
         excluded_periods=excluded, incomplete_periods=incomplete, missing_periods=missing,
         demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)

    # ---- A3
    n = len(results.get("vocabulary", []))
    lo3, hi3 = G["A3-core-gestures"]["target"]
    gate("A3-core-gestures", value=n, demonstrated=lo3 <= n <= hi3 and not integrity)

    # ---- A4 / A5: p95 with interval, outliers listed
    for gid, key in (("A4-action-latency", "action_s"), ("A5-feedback-latency", "feedback_s")):
        g = G[gid]
        vals = [(pid, i, float(v)) for pid, d in P.items() for i, v in enumerate(d.get("latency", {}).get(key, []))]
        allv = np.array([v for _, _, v in vals])
        pt, lo, hi = quantile_ci(allv, g["quantile"], conf)
        per = {pid: dict(zip(("p95", "ci_lo", "ci_hi"), quantile_ci(d.get("latency", {}).get(key, []), g["quantile"], conf)),
                         n=len(d.get("latency", {}).get(key, []))) for pid, d in P.items()}
        outl = [{"participant": p, "index": i, "value_s": v} for p, i, v in vals if v > g["target"]]
        reasons = []
        if not len(allv) or math.isnan(hi) or hi > g["target"]:
            reasons.append("upper bound of p95 above target or not estimable (too few values)")
        if gid.startswith("A4") and mode != "enabled":
            reasons.append(f"dispatcher {mode!r}: dispatch path only, no local action executed")
        top = sorted(vals, key=lambda t: -t[2])[:5]
        gate(gid, n=int(len(allv)), p95=pt, ci=[lo, hi], per_participant=per, outliers_above_target=outl,
             largest_values=[{"participant": p, "index": i, "value_s": v} for p, i, v in top],
             demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)

    # ---- A6: receiver-side safe stop census
    t6 = G["A6-safe-stop"]["target"]
    fails, n6, worst, wrong_site = [], 0, None, []
    for pid, d in P.items():
        s = d.get("safe_stop") or {}
        if s.get("events_s") and s.get("measured_at") != "receiver":
            wrong_site.append(pid)
        for i, v in enumerate(s.get("events_s", [])):
            n6 += 1
            if v is None:
                fails.append({"participant": pid, "index": i, "value_s": None, "failure": "missing stop event"})
            else:
                worst = max(worst or 0.0, float(v))
                if v > t6:
                    fails.append({"participant": pid, "index": i, "value_s": float(v), "failure": "late"})
    reasons = []
    if wrong_site:
        reasons.append(f"not measured at the receiver for participants {wrong_site}")
    if not n6:
        reasons.append("no clutch releases recorded")
    if fails:
        reasons.append(f"{len(fails)} safe-stop failures")
    gate("A6-safe-stop", n=n6, max_s=worst, failures=fails, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)

    # ---- P1 / P2 per participant; P3 maxima
    for gid, key in (("P1-within-session", "within_session"), ("P2-after-redonning", "after_recalibration")):
        t = G[gid]["target"]
        per = {pid: _prop(int(d.get("recognition", {}).get(key, {}).get("correct", 0)), int(d.get("recognition", {}).get(key, {}).get("trials", 0)), t, conf)
               for pid, d in P.items() if d.get("recognition", {}).get(key, {}).get("trials")}
        kk, nn = sum(v["k"] for v in per.values()), sum(v["n"] for v in per.values())
        gate(gid, per_participant=per, pooled=_prop(kk, nn, t, conf), participants_below_target=[p for p, v in per.items() if not v["point_pass"]],
             point_pass=bool(per) and all(v["point_pass"] for v in per.values()),
             demonstrated=bool(per) and all(v["demonstrated"] for v in per.values()) and not integrity)
    t3 = G["P3-recalibration-time"]["target"]
    allr = [(pid, float(v)) for pid, d in P.items() for v in d.get("recalibration", {}).get("duration_s", [])]
    gate("P3-recalibration-time", n=len(allr), max_s=max((v for _, v in allr), default=None),
         exceedances=[{"participant": p, "value_s": v} for p, v in allr if v > t3],
         demonstrated=bool(allr) and all(v <= t3 for _, v in allr) and not integrity)
    out["approved_gates_demonstrated"] = {g["id"]: g["demonstrated"] for g in out["gates"] if g["id"].startswith("A")}
    return out
