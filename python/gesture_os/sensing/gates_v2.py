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

Plan revision 2 (M11, research/m11/e1_statistical_plan.json; two-sided 95 % APPROVED) changes five gates. Revision-1 plans
keep the M10 behaviour, so historical reports are reproducible.
  A1  the strata and the consistency rule must be PRE-REGISTERED in the observation plan (`a1_consistency`):
      {"strata": [...], "min_point_estimate": x, "min_lower_bound": y | null}. A pooled pass never hides a failing stratum.
  A2  the primary denominator is valid, complete, pre-registered periods. Events are counted wherever they occur. Incomplete
      periods are reported separately and no longer void the gate. A partial-exposure sensitivity adds their hours. Missing
      (never started) periods still block. Independence and stationarity are assumed for the interval, never inferred.
  A4  never demonstrable unless the dispatcher is 'enabled'. Inference, dispatch scheduling and simulated transport
      (latency.action_components) are reported separately.
  A5  p95 with its interval plus the full distribution (quantiles, 25 ms histogram) and every outlier.
  A6  end-to-end receiver-side safe release. Failures are reported as 'missing confirmation' or 'deadline exceedance'.

Plan revision 3 (M11b, research/m11b/e1_statistical_plan.json; architect directive M11b §2 and §6). Revision-2 plans keep the
M11 behaviour.
  A1  the PRIMARY registered acceptance claim is stratified posture x strategy (observation plan `a1_primary`:
      acceptance_strategy, postures, strategies, rule). Rule 'each_cell': every posture cell of the acceptance strategy
      demonstrates the target through its lower bound. Rule 'pooled_with_cell_point_estimates': the strategy's pooled lower
      bound demonstrates AND every posture cell's point estimate >= min_cell_point_estimate. Comparison strategies get the
      same table. SECONDARY subgroup consistency (participant, gesture, session/donning, rest vs background, arm/wrist
      movement; detection latency distribution) is reported with intervals and heterogeneity tests; it never demands a
      per-stratum sample size and never changes 'demonstrated', but a flag sets review_required.
  A2  background activity categories are PRE-REGISTERED (`a2_background_categories`; the plan lists the required ones) and
      every monitoring period carries one. Actual and shadow rates are reported per category and per participant x
      category with full exposure (complete, incomplete, outside completed exposure). The primary claim is unchanged.
  P2  per participant DEMONSTRATED / POINT_ESTIMATE_ONLY / BELOW_TARGET (lower-bound rule); a participant below the
      registered minimum trial count cannot demonstrate by design; every non-demonstrated participant stays in shadow mode.
  P3  durations are classed QUICK (<= 60 s) / EXTENDED_CALIBRATION (<= 65 s, E1a and diagnostic E1b only) / NOT_APPROVED.
"""
from __future__ import annotations
import hashlib
import math

import numpy as np
from scipy.stats import chi2, chi2_contingency

from .gates import clopper_pearson, poisson_rate_ci, exposure_needed, quantile_ci
from .calibration import calibration_class, recognition_status

PLAN_SCHEMA = "gesture-os/e1-statistical-plan@1"
OBS_SCHEMA = "gesture-os/e1-observation-plan@1"
RESULTS_SCHEMA = "gesture-os/e1-results@2"
REPORT_SCHEMA = "gesture-os/e1-gate-report@2"
REPORT_SCHEMA_R2 = "gesture-os/e1-gate-report@3"
REPORT_SCHEMA_R3 = "gesture-os/e1-gate-report@4"


def distribution(v, target: float | None = None, bin_s: float = 0.025) -> dict:
    """Full distribution summary: quantiles, histogram (bin_s wide, from 0), count above target."""
    a = np.asarray(v, float)
    if not len(a):
        return {"n": 0}
    edges = np.arange(0.0, a.max() + bin_s, bin_s)
    if len(edges) < 2:
        edges = np.array([0.0, bin_s])
    h, e = np.histogram(a, edges)
    return {"n": int(len(a)), "min": float(a.min()), "p50": float(np.quantile(a, 0.5)), "p90": float(np.quantile(a, 0.9)),
            "p95": float(np.quantile(a, 0.95)), "p99": float(np.quantile(a, 0.99)), "max": float(a.max()), "mean": float(a.mean()),
            "histogram": {"bin_s": bin_s, "edges_s": [float(x) for x in e], "counts": [int(c) for c in h]},
            "above_target": None if target is None else int(np.sum(a > target))}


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


A1_SECONDARY = ("participant", "gesture", "session", "background", "movement")


def _a1_rev3(G: dict, conf: float, P: dict, observation: dict, ab_plan: dict, reg_at: str) -> tuple[dict, list, bool]:
    """Revision-3 A1: primary posture x strategy claim + secondary subgroup consistency. Returns (fields, reasons, review)."""
    t1 = G["A1-activation"]["target"]
    prim = observation.get("a1_primary") or {}
    rule, acc_s = prim.get("rule"), prim.get("acceptance_strategy")
    postures, strategies = list(prim.get("postures") or []), list(prim.get("strategies") or [])
    reasons, excluded, incomplete, seen = [], [], [], set()
    if rule not in ("each_cell", "pooled_with_cell_point_estimates") or not acc_s or not postures or not strategies:
        reasons.append("A1 primary claim not pre-registered (a1_primary: acceptance_strategy, postures, strategies, rule)")
    elif acc_s not in strategies:
        reasons.append(f"acceptance strategy {acc_s!r} is not among the registered strategies")
    cells, sec, lat_s, lat_c = {}, {k: {} for k in A1_SECONDARY}, {}, {}
    for pid, d in P.items():
        for b in d.get("activation_blocks", []):
            key = (pid, b.get("block_id"))
            why = _registered(key, b.get("started_utc"), ab_plan, reg_at)
            if why:
                excluded.append({"participant": pid, "block_id": b.get("block_id"), "reason": why,
                                 "attempts": b.get("attempts"), "detected": b.get("detected")})
                continue
            pb = ab_plan[key]
            if any(b.get(f) != pb.get(f) for f in ("gesture", "posture", "strategy")):
                excluded.append({"participant": pid, "block_id": b["block_id"], "reason": "gesture/posture/strategy differ from the plan"})
                continue
            seen.add(key)
            if not b.get("completed") or int(b.get("attempts", 0)) != int(pb["planned_attempts"]):
                incomplete.append({"participant": pid, "block_id": b["block_id"], "planned": pb["planned_attempts"],
                                   "attempts": b.get("attempts"), "stop_reason": b.get("stop_reason")})
            k, n = int(b.get("detected", 0)), int(b.get("attempts", 0))
            ck = f"{pb.get('posture')} | {pb.get('strategy')}"
            c = cells.setdefault(ck, [0, 0]); c[0] += k; c[1] += n
            for sname in A1_SECONDARY:
                lvl = pid if sname == "participant" else pb.get(sname)
                s2 = sec[sname].setdefault("unspecified" if lvl is None else str(lvl), [0, 0]); s2[0] += k; s2[1] += n
            lv = [float(x) for x in b.get("detection_latency_s", []) or []]
            lat_s.setdefault(str(pb.get("strategy")), []).extend(lv)
            lat_c.setdefault(ck, []).extend(lv)
    missing = [{"participant": p_, "block_id": b_} for (p_, b_) in ab_plan if (p_, b_) not in seen]
    cellp = {c: _prop(k, n, t1, conf) for c, (k, n) in cells.items()}
    reg_cells = [f"{po} | {st}" for po in postures for st in strategies]
    unregistered = sorted(c for c in cells if c not in reg_cells)
    per_strategy = {}
    for st in strategies:
        cs = [f"{po} | {st}" for po in postures]
        kk, nn = sum(cells.get(c, [0, 0])[0] for c in cs), sum(cells.get(c, [0, 0])[1] for c in cs)
        pooled_s = _prop(kk, nn, t1, conf)
        if rule == "each_cell":
            failing = [c for c in cs if not cellp.get(c, {}).get("demonstrated")]
            ok = not failing
        else:
            mp_ = float(prim.get("min_cell_point_estimate", t1))
            failing = [c for c in cs if c not in cellp or not cellp[c]["n"] or cellp[c]["value"] < mp_]
            ok = pooled_s["demonstrated"] and not failing
        per_strategy[st] = {"pooled": pooled_s, "failing_cells": failing, "demonstrated": bool(ok),
                            "role": "acceptance" if st == acc_s else "comparison"}
    if missing or incomplete:
        reasons.append("observation plan not completed (missing or incomplete activation blocks)")
    if unregistered:
        reasons.append(f"blocks in posture x strategy cells outside a1_primary: {unregistered}")
    if acc_s in per_strategy and not per_strategy[acc_s]["demonstrated"]:
        reasons.append(f"acceptance strategy {acc_s!r} fails the primary rule ({rule}) in cells {per_strategy[acc_s]['failing_cells']}")
    secp = {k: {lvl: _prop(a, n, t1, conf) for lvl, (a, n) in d.items()} for k, d in sec.items()}
    reg2 = observation.get("a1_secondary") or {}
    flag_at = float(reg2.get("flag_point_estimate", t1))
    flags = {k: [lvl for lvl, v in d.items() if v["n"] and v["value"] < flag_at] for k, d in secp.items()}
    het = {k: _homogeneity([tuple(v) for v in d.values()]) for k, d in sec.items()}
    review = any(flags.values()) or any(h is not None and h["flag"] for h in het.values())
    fields = {"primary": {"claim": "posture x strategy (APPROVED primary stratification, M11b §2)", "registered": prim or None,
                          "rule": rule, "acceptance_strategy": acc_s, "cells": cellp, "registered_cells": reg_cells,
                          "per_strategy": per_strategy,
                          "zero_miss_attempts_per_cell": trials_needed_given_failures(t1, 0, conf)},
              "secondary": {"label": "subgroup consistency analysis: reported, never an acceptance claim; no per-stratum sample size "
                                     "is required; a flag requires review before the primary claim is accepted",
                            "strata": secp, "heterogeneity": het, "flag_point_estimate": flag_at, "flags": flags,
                            "detection_latency_s": {"per_strategy": {k: distribution(v) for k, v in lat_s.items()},
                                                    "per_posture_x_strategy": {k: distribution(v) for k, v in lat_c.items()}}},
              "review_required": bool(review), "excluded_blocks": excluded, "incomplete_blocks": incomplete, "missing_blocks": missing}
    return fields, reasons, bool(review)


def _a2_rev3(plan_gate: dict, conf: float, t2: float, observation: dict, mp_plan: dict, per_period: list, incomplete: list,
             excluded: list) -> tuple[dict, list, bool]:
    """Revision-3 A2: pre-registered background categories; per-category and participant x category exposure tables."""
    required = list(plan_gate.get("required_background_categories", []))
    reg = list(observation.get("a2_background_categories") or [])
    reasons = []
    if not reg:
        reasons.append("A2 background categories not pre-registered (a2_background_categories)")
    miss_req = [c for c in required if c not in reg]
    if reg and miss_req:
        reasons.append(f"required background categories not pre-registered: {miss_req}")
    bad = [{"participant": p_, "period_id": i, "category": m.get("category")} for (p_, i), m in mp_plan.items() if m.get("category") not in reg]
    if bad:
        reasons.append(f"registered monitoring periods without a registered background category: {bad}")
    planned = {}
    for (p_, i), m in mp_plan.items():
        planned.setdefault(m.get("category"), []).append(float(m.get("planned_hours", 0.0)))
    no_period = [c for c in reg if c not in planned]
    if no_period:
        reasons.append(f"registered background categories without any registered monitoring period: {no_period}")

    def cat(r):
        return (mp_plan.get((r["participant"], r["period_id"])) or {}).get("category") or r.get("category") or "unregistered"

    T = {}

    def row(c):
        return T.setdefault(c, {"hours": 0.0, "executed_unintended": 0, "shadow_unintended": 0, "incomplete_hours": 0.0,
                                "excluded_hours": 0.0, "events_outside_completed": {"executed": 0, "shadow": 0}, "participants": {}})
    for r in per_period:
        t = row(cat(r))
        t["hours"] += r["hours"]; t["executed_unintended"] += r["executed_unintended"]; t["shadow_unintended"] += r["shadow_unintended"]
        pp = t["participants"].setdefault(r["participant"], {"hours": 0.0, "executed_unintended": 0, "shadow_unintended": 0})
        pp["hours"] += r["hours"]; pp["executed_unintended"] += r["executed_unintended"]; pp["shadow_unintended"] += r["shadow_unintended"]
    for lst, field in ((incomplete, "incomplete_hours"), (excluded, "excluded_hours")):
        for r in lst:
            t = row(cat(r))
            t[field] += float(r.get("hours", 0.0))
            t["events_outside_completed"]["executed"] += int(r.get("executed_unintended", 0))
            t["events_outside_completed"]["shadow"] += int(r.get("shadow_unintended", 0))

    def rate(e, h):
        lo, hi = poisson_rate_ci(e, h, conf) if h > 0 else (math.nan, math.nan)
        return {"events": int(e), "hours": h, "value": e / h if h > 0 else None, "ci": [lo, hi]}
    for c, t in T.items():
        e_act = t["executed_unintended"] + t["events_outside_completed"]["executed"]
        e_sh = t["shadow_unintended"] + t["events_outside_completed"]["shadow"]
        t["planned_hours"] = sum(planned.get(c, []))
        t["actual"] = rate(e_act, t["hours"])
        t["shadow"] = {**rate(e_sh, t["hours"]), "label": "engineering estimate (shadow mode), NOT A2"}
        for pp in t["participants"].values():
            pp["executed_ci"] = list(poisson_rate_ci(pp["executed_unintended"], pp["hours"], conf))
            pp["shadow_ci"] = list(poisson_rate_ci(pp["shadow_unintended"], pp["hours"], conf))
    flags = sorted(c for c, t in T.items() if t["actual"]["value"] is not None and t["actual"]["value"] > t2)
    shadow_flags = sorted(c for c, t in T.items() if t["shadow"]["value"] is not None and t["shadow"]["value"] > t2)
    fields = {"background_categories": {"registered": reg, "required": required, "per_category": T,
                                        "categories_with_actual_point_estimate_above_target": flags,
                                        "categories_with_shadow_point_estimate_above_target": shadow_flags,
                                        "label": "per-category results are secondary (no per-category exposure is required); a category "
                                                 "whose actual point estimate exceeds the target requires review"}}
    return fields, reasons, bool(flags)


def evaluate_v2(plan: dict, observation: dict, observation_bytes: bytes, results: dict) -> dict:
    if plan.get("schema") != PLAN_SCHEMA or observation.get("schema") != OBS_SCHEMA or results.get("schema") != RESULTS_SCHEMA:
        raise ValueError("unexpected plan, observation-plan or results schema")
    conf, G = plan["confidence"], plan["gates"]
    rev = int(plan.get("revision", 1))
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

    out = {"schema": REPORT_SCHEMA_R3 if rev >= 3 else REPORT_SCHEMA_R2 if rev >= 2 else REPORT_SCHEMA, "plan_revision": rev, "confidence": conf, "n_participants": len(P), "dispatcher_mode": mode,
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

    # ---- A1: activation
    if rev >= 3:
        fields, reasons, review = _a1_rev3(G, conf, P, observation, ab_plan, reg_at)
        gate("A1-activation", **fields, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)
    else:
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
        consistency = None
        if rev >= 2:
            reg = observation.get("a1_consistency")
            if not reg or not reg.get("strata"):
                reasons.append("A1 strata and consistency rule not pre-registered in the observation plan (a1_consistency)")
            else:
                mp_, mlb = float(reg.get("min_point_estimate", t1)), reg.get("min_lower_bound")
                failing = {sn: [k for k, v in strat.get(sn, {}).items() if v["n"] and (v["value"] < mp_ or (mlb is not None and v["ci"][0] < float(mlb)))]
                           for sn in reg["strata"]}
                unknown = [sn for sn in reg["strata"] if sn not in strat]
                consistency = {"registered": reg, "failing_strata": failing, "unknown_strata": unknown}
                if unknown:
                    reasons.append(f"registered strata not available: {unknown}")
                if any(failing.values()):
                    reasons.append("a pre-registered stratum fails the consistency rule (a pooled pass does not hide it)")
        elif below["participant"] or below["gesture x condition"]:
            reasons.append("a participant or gesture x condition stratum has a point estimate below target")
        het = {"participant": _homogeneity([tuple(v) for v in strata["participant"].values()]),
               "gesture x condition": _homogeneity([tuple(v) for v in strata["gesture x condition"].values()])}
        gate("A1-activation", pooled=pooled, strata=strat, strata_below_target=below, heterogeneity=het, consistency=consistency,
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
                   "executed_unintended": ee, "shadow_unintended": es, **({"category": m.get("category")} if rev >= 3 else {})}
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
    hours_incomplete = sum(float(r["hours"]) for r in incomplete)
    for pp in per_part.values():
        pp["executed_ci"] = list(poisson_rate_ci(pp["executed_unintended"], pp["hours"], conf))
        pp["shadow_ci"] = list(poisson_rate_ci(pp["shadow_unintended"], pp["hours"], conf))
    reasons = []
    if mode != "enabled":
        reasons.append(f"dispatcher {mode!r}: no external actions were possible; the shadow estimate is not an A2 demonstration")
    if rev >= 2:
        if missing:
            reasons.append("observation plan not completed (registered monitoring periods never started)")
    elif missing or incomplete:
        reasons.append("observation plan not completed (missing or incomplete monitoring periods)")
    if not actual["upper_bound_pass"]:
        reasons.append("upper bound above target (or no completed exposure)")
    a2x = {}
    if rev >= 3:
        a2x, r3, rv3 = _a2_rev3(G["A2-accidental-actions"], conf, t2, observation, mp_plan, per_period, incomplete, excluded)
        reasons += r3
        a2x["review_required"] = rv3
    gate("A2-accidental-actions", actual_external=actual, shadow_estimate={**shadow, "label": "engineering estimate (shadow mode), NOT A2"},
         events_outside_completed_exposure={"executed": ev_exec_all - ev_exec_ok, "shadow": ev_shadow_all - ev_shadow_ok},
         per_participant=per_part, per_period=per_period, dispersion_actual=_dispersion([r["executed_unintended"] for r in per_period], [r["hours"] for r in per_period]),
         dispersion_shadow=_dispersion([r["shadow_unintended"] for r in per_period], [r["hours"] for r in per_period]),
         excluded_periods=excluded, incomplete_periods=incomplete, missing_periods=missing, **a2x,
         **({"primary_denominator": "valid complete pre-registered periods only; events from every period counted",
             "sensitivity_partial_exposure": {"actual": rate(ev_exec_all, hours_ok + hours_incomplete),
                                              "shadow": rate(ev_shadow_all, hours_ok + hours_incomplete),
                                              "incomplete_hours_added": hours_incomplete,
                                              "label": "sensitivity only: incomplete periods' hours added to the denominator"},
             "inference_note": "the Poisson interval ASSUMES independent events at a constant rate; neither is inferred from the data. The "
                               "dispersion statistic is a check that can reveal clustering, never a proof of independence or stationarity"}
            if rev >= 2 else {}),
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
        extra = {}
        if rev >= 2:
            extra["distribution"] = distribution(allv, g["target"])
            if gid.startswith("A4"):
                comps = {}
                for cname in ("inference_s", "dispatch_scheduling_s", "simulated_transport_s"):
                    cv = [float(x) for d in P.values() for x in (d.get("latency", {}).get("action_components", {}) or {}).get(cname, [])]
                    cp, clo, chi = quantile_ci(np.array(cv), g["quantile"], conf) if cv else (math.nan, math.nan, math.nan)
                    comps[cname] = {"p95": cp, "ci": [clo, chi], "distribution": distribution(cv)}
                extra["components"] = comps
                extra["components_note"] = ("reported separately; 'simulated_transport_s' is simulated, never a measured transport; A4 is NOT "
                                            "DEMONSTRABLE in shadow mode (disabled or dry_run)")
                if mode != "enabled":
                    reasons = [r for r in reasons if not r.startswith("dispatcher")] + [
                        f"NOT DEMONSTRABLE in shadow mode (dispatcher {mode!r}): no local action is executed"]
        gate(gid, n=int(len(allv)), p95=pt, ci=[lo, hi], per_participant=per, outliers_above_target=outl, **extra,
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
                fails.append({"participant": pid, "index": i, "value_s": None,
                              "failure": "missing confirmation" if rev >= 2 else "missing stop event"})
            else:
                worst = max(worst or 0.0, float(v))
                if v > t6:
                    fails.append({"participant": pid, "index": i, "value_s": float(v), "failure": "deadline exceedance" if rev >= 2 else "late"})
    reasons = []
    if wrong_site:
        reasons.append(f"not measured at the receiver for participants {wrong_site}")
    if not n6:
        reasons.append("no clutch releases recorded")
    if fails:
        reasons.append(f"{len(fails)} safe-stop failures")
    a6x = {}
    if rev >= 2:
        allv6 = [float(v) for d in P.values() for v in (d.get("safe_stop") or {}).get("events_s", []) if v is not None]
        a6x = {"missing_confirmations": sum(f["failure"] == "missing confirmation" for f in fails),
               "deadline_exceedances": sum(f["failure"] == "deadline exceedance" for f in fails),
               "distribution": distribution(allv6, t6), "measured": "end-to-end, receiver side (release decision -> stop confirmed on the receiver)"}
    gate("A6-safe-stop", n=n6, max_s=worst, failures=fails, **a6x, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)

    # ---- P1 / P2 per participant; P3 maxima
    for gid, key in (("P1-within-session", "within_session"), ("P2-after-redonning", "after_recalibration")):
        t = G[gid]["target"]
        per = {pid: _prop(int(d.get("recognition", {}).get(key, {}).get("correct", 0)), int(d.get("recognition", {}).get(key, {}).get("trials", 0)), t, conf)
               for pid, d in P.items() if d.get("recognition", {}).get(key, {}).get("trials")}
        kk, nn = sum(v["k"] for v in per.values()), sum(v["n"] for v in per.values())
        px = {}
        if rev >= 3 and gid.startswith("P2"):
            mn = int(G[gid].get("min_trials_per_participant", 0))
            stt = {pid: recognition_status(v["k"], v["n"], t, conf) for pid, v in per.items()}
            px = {"status": {pid: v["status"] for pid, v in stt.items()},
                  "point_estimate_only": [pid for pid, v in stt.items() if v["status"] == "POINT_ESTIMATE_ONLY"],
                  "trials_needed_given_failures": {pid: v["trials_needed_given_failures"] for pid, v in stt.items()},
                  "insufficient_trials_by_design": [pid for pid, v in per.items() if v["n"] < mn],
                  "min_trials_per_participant": mn,
                  "mode_after_calibration": {pid: ("eligible_for_e1b_gate" if v["status"] == "DEMONSTRATED" else "shadow") for pid, v in stt.items()},
                  "rule": "a point estimate >= target without a lower bound >= target is NOT a demonstrated pass; such participants stay in shadow mode"}
        gate(gid, per_participant=per, pooled=_prop(kk, nn, t, conf), participants_below_target=[p for p, v in per.items() if not v["point_pass"]],
             point_pass=bool(per) and all(v["point_pass"] for v in per.values()), **px,
             demonstrated=bool(per) and all(v["demonstrated"] for v in per.values()) and not integrity)
    t3 = G["P3-recalibration-time"]["target"]
    allr = [(pid, float(v)) for pid, d in P.items() for v in d.get("recalibration", {}).get("duration_s", [])]
    p3x = {}
    if rev >= 3:
        allowed = set(G["P3-recalibration-time"].get("extended_allowed_for", []))
        ev = []
        for pid, d in P.items():
            rc = d.get("recalibration", {})
            types = list(rc.get("session_type") or [])            # optional, parallel to duration_s
            ev += [(pid, float(v), types[i] if i < len(types) else None) for i, v in enumerate(rc.get("duration_s", []))]
        cls = [(pid, v, st, calibration_class(v)) for pid, v, st in ev]
        p3x = {"class_counts": {c: sum(x[3] == c for x in cls) for c in ("QUICK", "EXTENDED_CALIBRATION", "NOT_APPROVED")},
               "extended_calibration": [{"participant": p_, "value_s": v, "session_type": st} for p_, v, st, c in cls if c == "EXTENDED_CALIBRATION"],
               "extended_outside_permitted_sessions": [{"participant": p_, "value_s": v, "session_type": st} for p_, v, st, c in cls
                                                       if c == "EXTENDED_CALIBRATION" and st not in allowed],
               "not_approved": [{"participant": p_, "value_s": v, "session_type": st} for p_, v, st, c in cls if c == "NOT_APPROVED"],
               "rule": "QUICK <= 60 s demonstrates P3; EXTENDED_CALIBRATION (<= 65 s) is approved only for "
                       f"{sorted(allowed)} sessions and is always labelled; NOT_APPROVED > 65 s"}
    gate("P3-recalibration-time", n=len(allr), max_s=max((v for _, v in allr), default=None),
         exceedances=[{"participant": p, "value_s": v} for p, v in allr if v > t3], **p3x,
         demonstrated=bool(allr) and all(v <= t3 for _, v in allr) and not integrity)
    out["approved_gates_demonstrated"] = {g["id"]: g["demonstrated"] for g in out["gates"] if g["id"].startswith("A")}
    return out
