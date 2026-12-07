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

Plan revision 4 (M12, research/m12/e1_statistical_plan.json; architect directive M12 §3-§6). Revision-3 plans keep the M11b
behaviour.
  A1  PRIMARY claim = POOLED E1 feasibility of the acceptance strategy under pre-registered posture-balanced sampling
      (observation plan `a1_primary`: claim "pooled", acceptance_strategy, postures, posture_weights, gestures, inclusion,
      success_definition). The planned posture mix must equal the registered weights. A pooled result supports only the
      tested mixture. Registered secondary strata (frozen in the plan) are flagged REVIEW (< 0.99), SEVERE (< 0.95) or
      SYSTEMATIC (excess misses in a level, or a run of consecutive misses); flags never change 'demonstrated'. An optional
      per-posture claim needs each posture's own lower bound.
  P2  registered claim type (`p2_primary`): participant_specific (per-participant lower bound) or population_pooled
      (Clopper-Pearson on the design-effect-adjusted effective sample over participant or participant x session clusters).
      A diagnostic budget is DIAGNOSTIC_ONLY. Calibration trials must be documented as disjoint from evaluation trials.
  A6  strict per-event census (detected release -> receiver-confirmed stop <= 100 ms); p95 diagnostic only; the six release
      events reported separately when recorded.
  U1  unknown-episode SCREENING: potential commands per armed unknown episode on registered held-out categories, one-sided
      95 % upper bound <= 1 % (labelled separately); converted to an hourly rate against the 1-per-8-h requirement; never
      sufficient for external actions; not credited while intended success (A1 point estimate) is below 95 %.
  PS1 premature stops per engaged minute: PROVISIONAL levels 3 / 1 / 0.1, met through the upper bound, never credited while
      A6 has a deadline exceedance or a missing confirmation; reported with intended-action completion.

Plan revision 5 (M13, research/m13/e1_statistical_plan.json; architect directive M13 §3-§5). Revision-4 plans keep the M12
behaviour.
  A1  revision 4 + the approved controlled-test mixture: equal thirds seated_desk / standing_neutral / arm_raised, a
      registered short arm-raised interval, every posture reported separately. A result under this mixture does not
      demonstrate the same rate during natural daily use.
  P2  population_pooled primary for initial E1b shadow; participant-aware interval (larger Kish design effect of participant
      and participant x session clustering); per-participant, per-session/donning, recalibration duration, variability,
      worst cases, below-target lists, dataset and calibration sample sizes. Targets unchanged (90 %, <= 60 s).
  U1  >= 3 registered held-out categories covering the three families (deliberate unknown / near-miss, everyday activities,
      invalid while armed) excluded from training, tuning and selection; >= 299 armed episodes; cluster-aware one-sided bound
      (design effect with a registered ICC floor); per-category reporting without pass claims unless the category alone
      suffices; registered unarmed background-exposure periods; sensitivity at 1 / 10 / 100 episodes/h replaced by measured
      frequencies; governing <= 1 unintended action per 8 h; intended-command success co-primary. Never sufficient for
      external actions.
"""
from __future__ import annotations
import hashlib
import math

import numpy as np
from scipy.stats import beta as _beta, binom as _binom, chi2, chi2_contingency

from .gates import clopper_pearson, poisson_rate_ci, exposure_needed, quantile_ci
from .calibration import calibration_class, recognition_status, p2_planning_row

PLAN_SCHEMA = "gesture-os/e1-statistical-plan@1"
OBS_SCHEMA = "gesture-os/e1-observation-plan@1"
RESULTS_SCHEMA = "gesture-os/e1-results@2"
REPORT_SCHEMA = "gesture-os/e1-gate-report@2"
REPORT_SCHEMA_R2 = "gesture-os/e1-gate-report@3"
REPORT_SCHEMA_R3 = "gesture-os/e1-gate-report@4"
REPORT_SCHEMA_R4 = "gesture-os/e1-gate-report@5"
REPORT_SCHEMA_R5 = "gesture-os/e1-gate-report@6"
# M14a (audit finding D): revision-5 reports carry an explicit APPROXIMATE label on the clustered intervals (U1, P2). Values
# are computed exactly as in @6; only the labels are new, hence a new report version. No @6 report was ever stored.
REPORT_SCHEMA_R5_1 = "gesture-os/e1-gate-report@7"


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



# ============================================================================ revision 4 (M12)
A1_SECONDARY_R4 = ("posture", "gesture", "participant", "session", "background", "movement")


def _max_run(outcomes) -> int:
    run = best = 0
    for o in outcomes or []:
        run = run + 1 if not o else 0
        best = max(best, run)
    return best


def _a1_rev4(G: dict, conf: float, P: dict, observation: dict, ab_plan: dict, reg_at: str, obs_sha: str) -> tuple[dict, list, dict]:
    """Revision-4 A1: pooled claim under registered posture-balanced sampling + frozen secondary flags."""
    g = G["A1-activation"]
    t1, sec_cfg = g["target"], g.get("secondary", {})
    prim = observation.get("a1_primary") or {}
    acc_s, postures = prim.get("acceptance_strategy"), list(prim.get("postures") or [])
    weights, gestures = prim.get("posture_weights") or {}, list(prim.get("gestures") or [])
    reasons, excluded, incomplete, seen = [], [], [], set()
    need = ("claim", "acceptance_strategy", "postures", "posture_weights", "gestures", "inclusion", "success_definition")
    miss_keys = [k for k in need if not prim.get(k)]
    if miss_keys or prim.get("claim") != "pooled":
        reasons.append(f"A1 pooled claim not fully pre-registered (a1_primary missing/invalid: {miss_keys or ['claim != pooled']})")
    if weights and (set(weights) != set(postures) or abs(sum(weights.values()) - 1.0) > 1e-6):
        reasons.append("registered posture_weights do not match the registered postures or do not sum to 1")
    reg2 = observation.get("a1_secondary") or {}
    strata = list(reg2.get("strata") or [])
    bad_strata = [x for x in strata if x not in A1_SECONDARY_R4]
    if not strata or bad_strata:
        reasons.append(f"A1 secondary strata not pre-registered or not allowed: {bad_strata or 'none registered'}")
    planned_by_posture, cells, comp, runs = {}, {}, {}, []
    sec = {k: {} for k in strata if k in A1_SECONDARY_R4}
    K = N = 0
    for (pid, bid), pb in ab_plan.items():
        if pb.get("strategy") == acc_s:
            planned_by_posture[pb.get("posture")] = planned_by_posture.get(pb.get("posture"), 0) + int(pb["planned_attempts"])
    for pid, d in P.items():
        for b in d.get("activation_blocks", []):
            key = (pid, b.get("block_id"))
            why = _registered(key, b.get("started_utc"), ab_plan, reg_at)
            if why:
                excluded.append({"participant": pid, "block_id": b.get("block_id"), "reason": why, "attempts": b.get("attempts"), "detected": b.get("detected")})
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
            if pb.get("strategy") != acc_s:
                c = comp.setdefault(str(pb.get("strategy")), [0, 0]); c[0] += k; c[1] += n
                continue
            if pb.get("posture") not in postures or (gestures and pb.get("gesture") not in gestures):
                excluded.append({"participant": pid, "block_id": b["block_id"], "reason": "posture or gesture outside the registered claim"})
                continue
            K += k; N += n
            c = cells.setdefault(str(pb.get("posture")), [0, 0]); c[0] += k; c[1] += n
            for sname in sec:
                lvl = pid if sname == "participant" else pb.get(sname)
                s2 = sec[sname].setdefault("unspecified" if lvl is None else str(lvl), [0, 0]); s2[0] += k; s2[1] += n
            r = _max_run(b.get("outcomes"))
            if r:
                runs.append({"participant": pid, "block_id": b["block_id"], "max_consecutive_misses": r})
    missing = [{"participant": p_, "block_id": b_} for (p_, b_) in ab_plan if (p_, b_) not in seen]
    tot_planned = sum(planned_by_posture.values())
    mix = {po: (planned_by_posture.get(po, 0) / tot_planned if tot_planned else 0.0) for po in postures}
    balanced = bool(tot_planned) and all(abs(mix[po] - float(weights.get(po, -1))) <= 0.005 for po in postures)
    if not balanced:
        reasons.append("planned posture sampling does not equal the registered posture_weights")
    if missing or incomplete:
        reasons.append("observation plan not completed (missing or incomplete activation blocks)")
    pooled = _prop(K, N, t1, conf)
    if not pooled["demonstrated"]:
        reasons.append("pooled lower bound below target")
    per_posture = {po: _prop(*cells.get(po, [0, 0]), t1, conf) for po in postures}
    ppc = None
    if prim.get("per_posture_claim"):
        fail = [po for po, v in per_posture.items() if not v["demonstrated"]]
        ppc = {"registered": True, "demonstrated": not fail and not missing and not incomplete, "failing_postures": fail,
               "zero_miss_attempts_per_posture": trials_needed_given_failures(t1, 0, conf)}
    secp = {k: {lvl: _prop(a, n, t1, conf) for lvl, (a, n) in d.items()} for k, d in sec.items()}
    rv, sv, mm = float(sec_cfg.get("review_below", t1)), float(sec_cfg.get("severe_below", 0.95)), int(sec_cfg.get("systematic_min_misses", 3))
    miss_rate = (N - K) / N if N else 0.0
    flags = {"REVIEW": {}, "SEVERE": {}, "SYSTEMATIC": {}}
    for sname, d in secp.items():
        for lvl, v in d.items():
            if not v["n"]:
                continue
            if v["value"] < rv:
                flags["REVIEW"].setdefault(sname, []).append(lvl)
            if v["value"] < sv:
                flags["SEVERE"].setdefault(sname, []).append(lvl)
            m = v["n"] - v["k"]
            if m >= mm and miss_rate > 0 and float(_binom.sf(m - 1, v["n"], miss_rate)) < 0.05:
                flags["SYSTEMATIC"].setdefault(sname, []).append(lvl)
    run_flags = [r for r in runs if r["max_consecutive_misses"] >= mm]
    if run_flags:
        flags["SYSTEMATIC"]["consecutive_misses_in_block"] = [f"{r['participant']}/{r['block_id']}" for r in run_flags]
    het = {k: _homogeneity([tuple(v) for v in d.values()]) for k, d in sec.items()}
    review = bool(flags["REVIEW"] or flags["SEVERE"] or flags["SYSTEMATIC"] or any(h is not None and h["flag"] for h in het.values()))
    fields = {"primary": {"claim": "POOLED E1 feasibility under pre-registered posture-balanced sampling (APPROVED, M12 §3)",
                          "registered": prim or None, "acceptance_strategy": acc_s, "pooled": pooled,
                          "posture_mix": {"registered_weights": weights, "planned": mix, "balanced": balanced},
                          "per_posture_point_estimates": per_posture,
                          "supports": f"only the tested mixture: postures {weights}, gestures {gestures}, participants {sorted(P)}",
                          "zero_miss_attempts": trials_needed_given_failures(t1, 0, conf)},
              "per_posture_claim": ppc,
              "comparison_strategies": {k: _prop(a, n, t1, conf) for k, (a, n) in comp.items()},
              "secondary": {"label": "subgroup consistency: REVIEW < {:.2f} (not an automatic failure), SEVERE engineering concern < {:.2f}, "
                                     "SYSTEMATIC = excess misses or consecutive misses; flags require review and never change "
                                     "'demonstrated'".format(rv, sv),
                            "strata": secp, "heterogeneity": het, "flags": flags,
                            "subgroup_definitions_frozen_by": {"observation_plan_sha256": obs_sha, "registered_at_utc": reg_at}},
              "review_required": review, "severe_engineering_concern": bool(flags["SEVERE"]),
              "excluded_blocks": excluded, "incomplete_blocks": incomplete, "missing_blocks": missing}
    return fields, reasons, {"pooled": pooled}


RELEASE_EVENTS = ("physical_release", "first_indication", "software_detection", "release_decision", "receiver_stop_command", "receiver_confirmed_stop")


def _release_events(P: dict, deadline_s: float) -> dict:
    """Six-event release decomposition (event names as in rt/release.py) from optional per-participant `release_events`
    [{event: time in s, None if not recorded}]. A6 = software_detection -> receiver_confirmed_stop; the rest is diagnostic."""
    rows = [(pid, e) for pid, d in P.items() for e in (d.get("release_events") or [])]
    if not rows:
        return {"recorded": 0, "note": "six-event timestamps not recorded; A6 uses the end-to-end receiver census only"}
    pairs = list(zip(RELEASE_EVENTS[:-1], RELEASE_EVENTS[1:])) + [("software_detection", "receiver_confirmed_stop"),
                                                                   ("physical_release", "software_detection")]
    iv, missing = {}, {k: 0 for k in RELEASE_EVENTS}
    for _, e in rows:
        for k in RELEASE_EVENTS:
            if e.get(k) is None:
                missing[k] += 1
        for a, b in pairs:
            if e.get(a) is not None and e.get(b) is not None:
                iv.setdefault(f"{a}->{b}", []).append(float(e[b]) - float(e[a]))
    a6 = iv.get("software_detection->receiver_confirmed_stop", [])
    return {"recorded": len(rows), "missing_per_event": missing,
            "intervals_s": {k: distribution(v) for k, v in iv.items()},
            "a6_interval_exceedances": sum(v > deadline_s for v in a6),
            "note": "A6 = software_detection -> receiver_confirmed_stop (strict census); physical_release -> software_detection "
                    "is the detector latency (diagnostic)"}


def _design_effect(groups: list[tuple[int, int]]) -> dict:
    """Kish design effect with the one-way ANOVA intraclass correlation for binary outcomes over clusters [(k, n)]."""
    g = [(k, n) for k, n in groups if n > 0]
    G_, N = len(g), sum(n for _, n in g)
    if G_ < 2 or N <= G_:
        return {"clusters": G_, "icc": None, "deff": None, "n_eff": None}
    p = sum(k for k, _ in g) / N
    msb = sum(n * (k / n - p) ** 2 for k, n in g) / (G_ - 1)
    msw = sum(n * (k / n) * (1 - k / n) for k, n in g) / (N - G_)
    n0 = (N - sum(n * n for _, n in g) / N) / (G_ - 1)
    icc = 0.0 if (msb + (n0 - 1) * msw) <= 0 else max(0.0, min(1.0, (msb - msw) / (msb + (n0 - 1) * msw)))
    m = sum(n * n for _, n in g) / N                                    # size-weighted mean cluster size
    deff = 1.0 + (m - 1.0) * icc
    return {"clusters": G_, "icc": icc, "deff": deff, "n_eff": N / deff, "mean_cluster_size_weighted": m}


def _p2_rev4(G: dict, conf: float, P: dict, observation: dict) -> tuple[dict, list]:
    g = G["P2-after-redonning"]
    t = g["target"]
    reg = observation.get("p2_primary") or {}
    claim, diag, cluster = reg.get("claim"), bool(reg.get("diagnostic_budget")), reg.get("cluster", "participant")
    mn = int(reg.get("trials_per_participant") or g.get("min_trials_per_participant", 0))
    mn = max(mn, int(g.get("min_trials_per_participant", 0)))
    reasons = []
    if claim not in ("participant_specific", "population_pooled"):
        reasons.append("P2 claim type not pre-registered (p2_primary.claim: participant_specific | population_pooled)")
    per, stt, clusters, indep_missing = {}, {}, [], []
    for pid, d in P.items():
        rr = d.get("recognition", {}).get("after_recalibration", {}) or {}
        if not rr.get("trials"):
            continue
        per[pid] = _prop(int(rr.get("correct", 0)), int(rr["trials"]), t, conf)
        stt[pid] = recognition_status(per[pid]["k"], per[pid]["n"], t, conf)
        if rr.get("calibration_trials_disjoint") is not True:
            indep_missing.append(pid)
        ss = rr.get("sessions") or []
        if cluster == "participant_session" and ss:
            clusters += [(int(x["correct"]), int(x["trials"])) for x in ss]
        else:
            clusters.append((per[pid]["k"], per[pid]["n"]))
    if not per:
        reasons.append("no P2 trials")
    if indep_missing:
        reasons.append(f"calibration/evaluation trial independence not documented for {sorted(indep_missing)}")
    short = [pid for pid, v in per.items() if v["n"] < mn]
    if short:
        reasons.append(f"participants below the registered trial count ({mn}): {short}")
    kk, nn = sum(v["k"] for v in per.values()), sum(v["n"] for v in per.values())
    de = _design_effect(clusters)
    pooled_adj = None
    if claim == "population_pooled":
        if de["clusters"] < int(g.get("min_clusters_pooled", 5)) or de["deff"] is None:
            reasons.append(f"population-pooled claim needs >= {g.get('min_clusters_pooled', 5)} clusters (has {de['clusters']}); use participant_specific")
        else:
            ne = de["n_eff"]
            lo = float(_beta.ppf((1 - conf) / 2, kk / nn * ne, ne - kk / nn * ne + 1)) if kk else 0.0
            hi = float(_beta.ppf(1 - (1 - conf) / 2, kk / nn * ne + 1, ne - kk / nn * ne)) if kk < nn else 1.0
            pooled_adj = {"value": kk / nn, "n": nn, "n_eff": ne, "ci": [lo, hi], "demonstrated": lo >= t}
            if not pooled_adj["demonstrated"]:
                reasons.append("design-effect-adjusted pooled lower bound below target")
    elif claim == "participant_specific":
        nd = [pid for pid, v in stt.items() if v["status"] != "DEMONSTRATED"]
        if nd:
            reasons.append(f"participants not demonstrated: {sorted(nd)}")
    status = "DIAGNOSTIC_ONLY" if diag else ("DEMONSTRATED" if not reasons else "NOT_DEMONSTRATED")
    if diag:
        reasons.append("diagnostic budget: labelled, never a demonstration")
    fields = {"claim": claim, "registered": reg or None, "status": status, "per_participant": per,
              "participant_status": {pid: v["status"] for pid, v in stt.items()},
              "trials_needed_given_failures": {pid: v["trials_needed_given_failures"] for pid, v in stt.items()},
              "pooled_unadjusted": _prop(kk, nn, t, conf), "design_effect": de, "pooled_design_adjusted": pooled_adj,
              "min_trials_per_participant": mn, "min_trials_note": g.get("min_trials_note"),
              "planning": [p2_planning_row(n, g.get("planning", {}).get("true_accuracy", 0.95), t, conf) for n in (36, 231, 434)],
              "mode_after_calibration": {pid: ("eligible_for_e1b_gate" if v["status"] == "DEMONSTRATED" and status == "DEMONSTRATED" else "shadow")
                                         for pid, v in stt.items()}}
    return fields, reasons


def _u1_screening(G: dict, observation: dict, P: dict, a1_point: float | None) -> tuple[dict, list]:
    g = G["U1-unknown-screening"]
    reg = observation.get("unknown_screening") or {}
    cats = set(reg.get("heldout_categories") or [])
    reasons, k, n, outside, per = [], 0, 0, [], {}
    if not cats or not reg.get("planned_episodes"):
        reasons.append("held-out unknown categories and episode count not pre-registered (unknown_screening)")
    for pid, d in P.items():
        for e in d.get("unknown_episodes", []) or []:
            row = {"participant": pid, "category": e.get("category"), "episodes": int(e.get("episodes", 0)),
                   "potential_commands": int(e.get("potential_commands", 0))}
            if e.get("category") not in cats or e.get("armed") is False:
                outside.append(row)
                continue
            k += row["potential_commands"]; n += row["episodes"]
            c = per.setdefault(str(e.get("category")), [0, 0]); c[0] += row["potential_commands"]; c[1] += row["episodes"]
    ub = (1.0 if k >= n else float(_beta.ppf(0.95, k + 1, n - k))) if n else math.nan
    zero_n = math.ceil(math.log(0.05) / math.log(1 - g["target"]))
    if n < int(reg.get("planned_episodes", 0) or 0):
        reasons.append(f"registered episode count not reached ({n} < {reg.get('planned_episodes')})")
    if not n or ub > g["target"]:
        reasons.append("one-sided 95 % upper bound above 1 % (or no episodes)")
    if a1_point is None or a1_point < 0.95:
        reasons.append("intended activation success (A1 pooled point estimate) below 95 % or not measured: screening not credited")
    eph = reg.get("episodes_per_hour_assumed")
    hourly = None if not eph or not n else {"episodes_per_hour_assumed": eph, "potential_commands_per_hour_point": eph * k / n,
                                             "potential_commands_per_hour_upper": eph * ub,
                                             "governing_limit_per_hour": g["governing_requirement_per_hour"],
                                             "times_over_limit_at_upper": eph * ub / g["governing_requirement_per_hour"]}
    return {"label": "SCREENING ONLY: one-sided 95 % upper bound, separate from the two-sided E1 framework; never sufficient for external actions",
            "potential_commands": k, "episodes": n, "value": k / n if n else None, "upper_one_sided_95": ub,
            "zero_event_episodes_needed": zero_n, "per_category": {c: {"k": a, "n": b} for c, (a, b) in per.items()},
            "outside_registered_categories": outside, "hourly_conversion": hourly, "intended_success_point": a1_point,
            "sufficient_for_external_actions": False}, reasons


def _ps1(G: dict, conf: float, P: dict, a6_clean: bool) -> tuple[dict, list]:
    g = G["PS1-premature-stops"]
    rows, ev, mins, ia, ca = [], 0, 0.0, 0, 0
    for pid, d in P.items():
        for h in d.get("hold_control", []) or []:
            e, m = int(h.get("premature_stops", 0)), float(h.get("engaged_minutes", 0.0))
            lo, hi = poisson_rate_ci(e, m, conf) if m > 0 else (math.nan, math.nan)
            rows.append({"participant": pid, "session": h.get("session"), "events": e, "engaged_minutes": m,
                         "rate": e / m if m > 0 else None, "ci": [lo, hi],
                         "intended_actions": int(h.get("intended_actions", 0)), "completed_actions": int(h.get("completed_actions", 0))})
            ev += e; mins += m; ia += int(h.get("intended_actions", 0)); ca += int(h.get("completed_actions", 0))
    lo, hi = poisson_rate_ci(ev, mins, conf) if mins > 0 else (math.nan, math.nan)
    levels = {k: {"limit": v, "met_by_upper_bound": bool(mins > 0 and hi <= v and a6_clean)} for k, v in g["levels"].items()}
    reasons = []
    if not mins:
        reasons.append("no engaged minutes recorded")
    if not a6_clean:
        reasons.append("A6 has deadline exceedances or missing confirmations: no premature-stop level is credited")
    if not (mins > 0 and hi <= g["target"]):
        reasons.append("upper bound above the E1b shadow-readiness level (1 per engaged minute)")
    reached = [k for k, v in sorted(levels.items(), key=lambda kv: -kv[1]["limit"]) if v["met_by_upper_bound"]]
    return {"status": g.get("status"), "pooled": {"events": ev, "engaged_minutes": mins, "rate": ev / mins if mins else None, "ci": [lo, hi]},
            "levels": levels, "strictest_level_met": reached[-1] if reached else None,
            "per_participant_session": rows, "distribution_across_sessions": distribution([r["rate"] for r in rows if r["rate"] is not None]),
            "dispersion": _dispersion([r["events"] for r in rows], [r["engaged_minutes"] for r in rows]),
            "intended_action_completion": _prop(ca, ia, 0.0, conf) if ia else None}, reasons


# ============================================================================ revision 5 (M13)
U1_FAMILIES_R5 = ("deliberate_unknown_and_near_miss", "everyday_activities", "invalid_while_armed")
A1_POSTURES_R5 = ("seated_desk", "standing_neutral", "arm_raised")


CLUSTERED_INTERVAL_STATUS = {
    "status": "APPROXIMATE",
    "coverage_demonstrated": False,
    "why": ["Clopper-Pearson guarantees coverage only for independent Bernoulli trials; dividing counts by a Kish design effect "
            "(effective sample, non-integer counts) is an approximation for clustered binary outcomes",
            "the intraclass correlation is estimated (one-way ANOVA) or set by the registered floor; its uncertainty is not "
            "propagated into the bound",
            "with zero or very few events the ICC is not estimable from the data and the registered floor determines the "
            "design effect"],
    "use": "report and screen only; do not describe as an exact or guaranteed-conservative confidence bound until a "
           "pre-registered coverage study (docs/m14a/clustered-intervals.md) has been run for the registered design",
}


def _upper_one_sided(k: float, n: float, q: float = 0.95) -> float:
    """Clopper-Pearson one-sided upper bound; k and n may be effective (non-integer) counts."""
    if n <= 0:
        return math.nan
    return 1.0 if k >= n else float(_beta.ppf(q, k + 1, n - k))


def _poisson_upper_one_sided(k: int, t: float, q: float = 0.95) -> float:
    return float(chi2.ppf(q, 2 * (k + 1)) / 2.0 / t) if t > 0 else math.nan


def _a1_rev5(G: dict, conf: float, P: dict, observation: dict, ab_plan: dict, reg_at: str, obs_sha: str) -> tuple[dict, list, dict]:
    """Revision-5 A1 = revision 4 + the approved controlled-test mixture: equal thirds seated desk / standing neutral / arm
    raised (short intervals), frozen before acceptance data, every posture reported separately (M13 §5)."""
    fields, reasons, x = _a1_rev4(G, conf, P, observation, ab_plan, reg_at, obs_sha)
    g = G["A1-activation"].get("controlled_mixture_r5", {})
    req = tuple(g.get("postures", A1_POSTURES_R5))
    prim = observation.get("a1_primary") or {}
    w = prim.get("posture_weights") or {}
    if set(prim.get("postures") or []) != set(req) or any(abs(float(w.get(p, -1)) - 1 / len(req)) > 1e-6 for p in req):
        reasons.append(f"revision 5: the registered mixture must be equal thirds of {list(req)} (controlled-test weights, M13 §5)")
    mx = prim.get("arm_raised_max_interval_s")
    if mx is None or float(mx) > float(g.get("arm_raised_max_interval_s_limit", 120.0)):
        reasons.append("revision 5: a short, comfortable arm-raised interval (arm_raised_max_interval_s) must be registered "
                       f"(<= {g.get('arm_raised_max_interval_s_limit', 120.0)} s)")
    fields["per_posture"] = {"label": "every posture reported separately (M13 §5); a per-posture claim needs its own lower bound",
                             "results": fields["primary"]["per_posture_point_estimates"]}
    fields["controlled_mixture_statement"] = g.get("statement", "controlled-test weights; a result under this mixture does not "
                                                   "demonstrate the same rate during natural daily use")
    return fields, reasons, x


def _p2_rev5(G: dict, conf: float, P: dict, observation: dict) -> tuple[dict, list]:
    """Revision-5 P2: population-pooled primary for initial E1b shadow with participant-aware intervals and the full
    per-participant / per-session report (M13 §4). Targets unchanged (90 %, quick recalibration <= 60 s)."""
    g = G["P2-after-redonning"]
    t, t3 = g["target"], G["P3-recalibration-time"]["target"]
    reg = observation.get("p2_primary") or {}
    fields, reasons = _p2_rev4(G, conf, P, observation)
    if reg.get("claim") != "population_pooled":
        reasons.append("revision 5: the initial E1b shadow primary is population_pooled (participant-specific acceptance is a later stage)")
    sessions, part_cl, sess_cl, cal_n, ev_n = [], [], [], [], []
    for pid, d in P.items():
        rr = d.get("recognition", {}).get("after_recalibration", {}) or {}
        if not rr.get("trials"):
            continue
        part_cl.append((int(rr.get("correct", 0)), int(rr["trials"])))
        for s in rr.get("sessions") or []:
            k, n = int(s["correct"]), int(s["trials"])
            row = {"participant": pid, "session": s.get("session"), "donning": s.get("donning"), "k": k, "n": n,
                   "value": k / n if n else None, "ci": list(clopper_pearson(k, n, conf)) if n else [math.nan, math.nan],
                   "recalibration_s": s.get("recalibration_s"), "calibration_trials": s.get("calibration_trials"),
                   "recalibration_within_target": None if s.get("recalibration_s") is None else float(s["recalibration_s"]) <= t3}
            sessions.append(row)
            sess_cl.append((k, n))
            if s.get("calibration_trials") is not None:
                cal_n.append(int(s["calibration_trials"]))
            ev_n.append(n)
    de_p, de_s = _design_effect(part_cl), _design_effect(sess_cl)
    deffs = [d["deff"] for d in (de_p, de_s) if d["deff"] is not None]
    kk, nn = sum(k for k, _ in part_cl), sum(n for _, n in part_cl)
    aware = None
    if deffs and nn:
        deff = max(deffs)
        ne, ke = nn / deff, kk / deff
        lo = float(_beta.ppf((1 - conf) / 2, ke, ne - ke + 1)) if kk else 0.0
        hi = float(_beta.ppf(1 - (1 - conf) / 2, ke + 1, ne - ke)) if kk < nn else 1.0
        aware = {"value": kk / nn, "n": nn, "deff_used": deff, "n_eff": ne, "ci": [lo, hi], "demonstrated": lo >= t,
                 "method": "Clopper-Pearson on the effective sample with the LARGER Kish design effect of participant and "
                           "participant x session clustering (participant-aware; APPROXIMATE, coverage not demonstrated)",
                 "interval_method": {"name": "Kish design-effect effective-sample Clopper-Pearson (two-sided)",
                                     **CLUSTERED_INTERVAL_STATUS}}
        if reg.get("claim") == "population_pooled" and not aware["demonstrated"]:
            reasons.append("participant-aware pooled lower bound below 90 %")
    elif reg.get("claim") == "population_pooled":
        reasons.append("participant-aware interval not estimable (needs >= 2 participants or sessions)")
    per = fields["per_participant"]
    sv = [r["value"] for r in sessions if r["value"] is not None]
    pv = [v["value"] for v in per.values() if v["value"] is not None]
    rec = [float(r["recalibration_s"]) for r in sessions if r["recalibration_s"] is not None]
    fields["revision5"] = {
        "primary": "population_pooled (initial E1b shadow); participant-specific acceptance later",
        "participant_aware_pooled": aware, "design_effect_participant": de_p, "design_effect_participant_session": de_s,
        "per_session": sessions,
        "variability": {"between_participant_sd": float(np.std(pv, ddof=1)) if len(pv) > 1 else None,
                        "between_session_sd": float(np.std(sv, ddof=1)) if len(sv) > 1 else None,
                        "icc_participant": de_p["icc"], "icc_participant_session": de_s["icc"]},
        "worst_cases": {"participant": min(per, key=lambda p: per[p]["value"]) if per else None,
                        "sessions": sorted(sessions, key=lambda r: (r["value"] if r["value"] is not None else 2.0))[:3]},
        "below_target": {"point_below_90": sorted(p for p, v in per.items() if not v["point_pass"]),
                         "lower_bound_below_90": sorted(p for p, v in per.items() if not v["demonstrated"]),
                         "sessions_point_below_90": [f"{r['participant']}/{r['session']}" for r in sessions if r["value"] is not None and r["value"] < t]},
        "recalibration": {"durations": distribution(rec), "target_s": t3, "over_target": sum(v > t3 for v in rec)},
        "sample_sizes": {"participants": len(per), "sessions": len(sessions), "evaluation_trials": nn,
                         "evaluation_trials_per_session": distribution(ev_n), "calibration_trials_per_session": distribution(cal_n)},
        "statement": g.get("statement_r5", "Population-pooled feasibility does not mean every user meets the 90% target."),
        "targets_unchanged": {"accuracy": t, "quick_recalibration_s": t3}}
    fields["status"] = "DIAGNOSTIC_ONLY" if reg.get("diagnostic_budget") else ("DEMONSTRATED" if not reasons else "NOT_DEMONSTRATED")
    return fields, reasons


def _u1_rev5(G: dict, conf: float, observation: dict, results: dict, P: dict, a1_point: float | None) -> tuple[dict, list]:
    """Revision-5 U1 screening (M13 §3): >= 3 registered held-out categories covering the three families, >= 299 armed
    episodes, cluster-aware one-sided bound, per-category reporting without pass claims, unarmed background exposure,
    sensitivity at 1/10/100 episodes/h (replaced by measured frequencies), intended-command success co-primary."""
    g = G["U1-unknown-screening"]
    r5 = g.get("revision5", {})
    target, gov = g["target"], g["governing_requirement_per_hour"]
    reg = observation.get("unknown_screening") or {}
    reasons = []
    cats = {c.get("category"): c for c in (reg.get("categories") or []) if isinstance(c, dict)}
    fams = {c.get("family") for c in cats.values()}
    if len(cats) < int(r5.get("min_categories", 3)) or not set(U1_FAMILIES_R5) <= fams:
        reasons.append(f"revision 5: >= {r5.get('min_categories', 3)} held-out categories covering {list(U1_FAMILIES_R5)} must be registered")
    bad = [c for c, v in cats.items() if v.get("family") not in U1_FAMILIES_R5 or v.get("excluded_from_training_tuning_selection") is not True]
    if bad:
        reasons.append(f"categories without a valid family or without a registered exclusion from training/tuning/selection: {sorted(map(str, bad))}")
    used = set(results.get("unknown_categories_used_in_development") or [])
    if used & set(cats):
        reasons.append(f"held-out categories used in training, tuning or selection: {sorted(map(str, used & set(cats)))}")
    planned = int(reg.get("planned_episodes", 0) or 0)
    if planned < int(r5.get("min_episodes", 299)):
        reasons.append(f"registered armed-episode count below {r5.get('min_episodes', 299)}")
    icc_floor = reg.get("icc_floor")
    if icc_floor is None:
        reasons.append("revision 5: an ICC floor for the cluster-aware bound must be pre-registered (icc_floor, may be 0 with a reason)")
    per, clusters, outside, K, N, PC = {}, {}, [], 0, 0, 0
    for pid, d in P.items():
        for e in d.get("unknown_episodes", []) or []:
            n = int(e.get("episodes", 0))
            kc = e.get("episodes_with_command")
            k = min(n, int(kc if kc is not None else e.get("potential_commands", 0)))
            row = {"participant": pid, "session": e.get("session"), "category": e.get("category"), "episodes": n, "k": k}
            if e.get("category") not in cats or e.get("armed") is not True:
                outside.append(row)
                continue
            K += k; N += n; PC += int(e.get("potential_commands", k))
            c = per.setdefault(str(e.get("category")), [0, 0]); c[0] += k; c[1] += n
            cl = clusters.setdefault((pid, e.get("session")), [0, 0]); cl[0] += k; cl[1] += n
    de = _design_effect([tuple(v) for v in clusters.values()])
    m = de.get("mean_cluster_size_weighted") or (N / len(clusters) if clusters else 1.0)
    icc_used = max(float(de["icc"] or 0.0), float(icc_floor or 0.0))
    deff = 1.0 + (m - 1.0) * icc_used if clusters else 1.0
    n_eff, k_eff = (N / deff, K / deff) if N else (0.0, 0.0)
    ub_naive, ub = _upper_one_sided(K, N), _upper_one_sided(k_eff, n_eff)
    zero_n = math.ceil(math.log(0.05) / math.log(1 - target))
    parts = {p for p, _ in clusters}
    if N < planned:
        reasons.append(f"registered episode count not reached ({N} < {planned})")
    if len(parts) < int(r5.get("min_participants", 5)):
        reasons.append(f"fewer than {r5.get('min_participants', 5)} participants contribute armed unknown episodes ({len(parts)})")
    if not N or not (ub <= target):
        reasons.append("cluster-aware one-sided 95 % upper bound above 1 % (or no episodes)")
    for c, v in cats.items():
        if int(v.get("planned_episodes", 0) or 0) > per.get(str(c), [0, 0])[1]:
            reasons.append(f"category {c}: registered episode count not reached")
    per_cat = {}
    for c, (a, b) in per.items():
        ubc = _upper_one_sided(a / deff, b / deff)
        enough = b / deff >= zero_n
        per_cat[c] = {"family": cats.get(c, {}).get("family"), "k": a, "n": b, "upper_one_sided_95_cluster_aware": ubc,
                      "category_claim": ("supported" if enough and ubc <= target else
                                         "NO CATEGORY-SPECIFIC CLAIM: insufficient evidence" if not enough else "above target")}
    # unarmed background exposure (registered periods only)
    bplan = {(b.get("participant"), b.get("period_id")): b for b in (observation.get("background_exposure_periods") or [])}
    if not bplan:
        reasons.append("revision 5: continuous unarmed background-exposure periods must be registered (background_exposure_periods)")
    bh = bev = barm = 0.0
    brows, bout = [], []
    for pid, d in P.items():
        for b in d.get("background_exposure", []) or []:
            row = {"participant": pid, "period_id": b.get("period_id"), "hours": float(b.get("hours", 0.0)),
                   "unintended_activations": int(b.get("unintended_activations", 0)), "potential_commands": int(b.get("potential_commands", 0))}
            if (pid, b.get("period_id")) not in bplan or b.get("armed") is not False:
                bout.append(row)
                continue
            brows.append(row)
            bh += row["hours"]; bev += row["potential_commands"]; barm += row["unintended_activations"]
    bg = {"hours": bh, "potential_commands": int(bev), "unintended_activations": int(barm),
          "potential_commands_per_hour_upper_one_sided_95": _poisson_upper_one_sided(int(bev), bh),
          "unintended_activations_per_hour_upper_one_sided_95": _poisson_upper_one_sided(int(barm), bh),
          "zero_event_hours_needed_for_governing": -math.log(0.05) / gov, "periods": brows, "outside_registered": bout}
    planned_h = sum(float(b.get("planned_hours", 0.0)) for b in bplan.values())
    if bh < planned_h:
        reasons.append(f"registered background-exposure hours not reached ({bh:.2f} < {planned_h:.2f})")
    # sensitivity at assumed frequencies, then measured frequencies
    meas = results.get("measured_armed_unknown_episodes_per_hour")
    bg_up = bg["potential_commands_per_hour_upper_one_sided_95"]
    sens = []
    for f in list(r5.get("sensitivity_episodes_per_hour", [1, 10, 100])) + ([("measured", float(meas))] if meas is not None else []):
        label, fv = (f if isinstance(f, tuple) else (f"assumed {f}/h", float(f)))
        tot = (fv * ub if N else math.nan) + (bg_up if bh > 0 else math.nan)
        sens.append({"frequency": label, "episodes_per_hour": fv, "armed_potential_commands_per_hour_upper": fv * ub if N else None,
                     "plus_unarmed_background_upper": tot if not math.isnan(tot) else None,
                     "governing_limit_per_hour": gov, "within_governing_limit": bool(not math.isnan(tot) and tot <= gov)})
    # co-primary: intended-command success
    ia = sum(int((d.get("intended_commands") or {}).get("attempted", 0)) for d in P.values())
    ic = sum(int((d.get("intended_commands") or {}).get("completed", 0)) for d in P.values())
    co = _prop(ic, ia, float(r5.get("intended_success_min", 0.95)), conf)
    if not ia or co["value"] < float(r5.get("intended_success_min", 0.95)):
        reasons.append("co-primary intended-command success below 95 % or not measured: screening not credited")
    if a1_point is None or a1_point < 0.95:
        reasons.append("intended activation success (A1 pooled point estimate) below 95 % or not measured: screening not credited")
    return {"label": "SCREENING ONLY (revision 5): cluster-aware one-sided 95 % upper bound; never sufficient for external actions",
            "registered_categories": {str(c): v.get("family") for c, v in cats.items()},
            "episodes": N, "episodes_with_command": K, "potential_commands": PC, "value": K / N if N else None,
            "upper_one_sided_95_naive": ub_naive, "upper_one_sided_95_cluster_aware": ub,
            "interval_method": {"name": "Kish design-effect effective-sample Clopper-Pearson (one-sided upper), "
                                        "max(observed ICC, registered icc_floor)", **CLUSTERED_INTERVAL_STATUS},
            "cluster_adjustment": {"clusters": len(clusters), "participants": len(parts), "icc_observed": de["icc"],
                                   "icc_floor_registered": icc_floor, "icc_used": icc_used, "deff": deff, "n_eff": n_eff,
                                   "note": "with zero events the ICC is not estimable; the registered floor then sets the design effect"},
            "zero_event_episodes_needed": zero_n, "zero_event_episodes_needed_with_deff": math.ceil(zero_n * deff),
            "per_category": per_cat, "outside_registered_categories": outside, "background_exposure": bg,
            "sensitivity": sens, "measured_frequency_per_hour": meas,
            "co_primary_intended_command_success": co, "intended_activation_success_point": a1_point,
            "governing_requirement_per_hour": gov, "sufficient_for_external_actions": False}, reasons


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

    out = {"schema": REPORT_SCHEMA_R5_1 if rev >= 5 else REPORT_SCHEMA_R4 if rev >= 4 else REPORT_SCHEMA_R3 if rev >= 3 else REPORT_SCHEMA_R2 if rev >= 2 else REPORT_SCHEMA, "plan_revision": rev, "confidence": conf, "n_participants": len(P), "dispatcher_mode": mode,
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
    a1_point = None
    if rev >= 4:
        a1f = _a1_rev5 if rev >= 5 else _a1_rev4
        fields, reasons, a1x = a1f(G, conf, P, observation, ab_plan, reg_at, sha256_bytes(observation_bytes))
        a1_point = a1x["pooled"]["value"]
        gate("A1-activation", **fields, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)
    elif rev >= 3:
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
    if rev >= 4:
        a6x["distribution_label"] = "p95 and the distribution are DIAGNOSTIC; the gate is the strict per-event census (every release <= 100 ms)"
        a6x["release_events"] = _release_events(P, t6)
        a6x["separability"] = {pid: (d.get("safe_stop") or {}).get("detector_separable") for pid, d in P.items()}
        nonsep = [pid for pid, v in a6x["separability"].items() if v is not True and (P[pid].get("safe_stop") or {}).get("events_s")]
        if nonsep:
            reasons.append("releases recorded without a documented separable stop-only release detector (session-separability "
                           f"gate; the classifier path is never a substitute): {nonsep}")
    gate("A6-safe-stop", n=n6, max_s=worst, failures=fails, **a6x, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)
    a6_clean = bool(n6) and not fails and not wrong_site

    # ---- P1 / P2 per participant; P3 maxima
    for gid, key in (("P1-within-session", "within_session"), ("P2-after-redonning", "after_recalibration")):
        t = G[gid]["target"]
        if rev >= 4 and gid.startswith("P2"):
            fields, reasons = (_p2_rev5 if rev >= 5 else _p2_rev4)(G, conf, P, observation)
            gate(gid, **fields, demonstrated=fields["status"] == "DEMONSTRATED" and not integrity, not_demonstrated_reasons=reasons)
            continue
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
    if rev >= 4:
        fields, reasons = _u1_rev5(G, conf, observation, results, P, a1_point) if rev >= 5 else _u1_screening(G, observation, P, a1_point)
        gate("U1-unknown-screening", **fields, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)
        fields, reasons = _ps1(G, conf, P, a6_clean)
        gate("PS1-premature-stops", **fields, demonstrated=not reasons and not integrity, not_demonstrated_reasons=reasons)
        out["screening_and_provisional"] = {g["id"]: g["demonstrated"] for g in out["gates"] if g["id"] in ("U1-unknown-screening", "PS1-premature-stops")}
        out["external_actions_permitted"] = False
    out["approved_gates_demonstrated"] = {g["id"]: g["demonstrated"] for g in out["gates"] if g["id"].startswith("A")}
    return out
