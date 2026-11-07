"""M2b solver verification on KNOWN-REACHABLE synthetic targets (same optimizer engine as the opposition study).

  python tools/solver_benchmark.py [--quick]   -> web/samples/solver_benchmark.json, docs/reports/m2b-solver-benchmark.md

1. Landmark IK recovery: random pose q* within visualization bounds (thumb + target finger joints); target = thumb and
   target-finger landmarks of q*. Cost = mean squared landmark error. Success: RMS error < 1 mm.
2. Planted pinch: random q*; its pinch metrics m* define planted check thresholds that q* satisfies by construction
   (separation target = m*, angles/curl/tilt limits = m* + 5 deg, penetration = m* + 1 mm, margins/palmar relaxed to m*).
   Success: the solver returns ANY pose passing all planted checks with |separation - target| <= 2 mm.
Both use coordinate_descent(): random sampling + coordinate descent, the engine used by m2b_study.py.
"""
from __future__ import annotations
import copy, json, math, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.spec import load_spec  # noqa: E402
from gesture_os.opposition import (PARAMS, CHAIN_LM, coordinate_descent, evaluate_pinch, pinch_joints, solve_pinch,  # noqa: E402
                                   solver_bounds)

QUICK = "--quick" in sys.argv
VARIANTS = ["B", "E"]
FINGERS = ["index", "middle", "ring", "pinky"]
N_TARGETS = 2 if QUICK else 5
STARTS = [0, 1, 2]
BUDGET = dict(n_samples=250, max_evals=6000) if not QUICK else dict(n_samples=40, max_evals=800)


def _model(vid):
    return HandModel(load_spec(variant=vid))


def planted_target(m, finger, seed):
    rng = np.random.default_rng(1000 + seed)
    b = solver_bounds(m)
    js = pinch_joints(m, finger)
    q = m.preset("neutral")
    q.update({j: float(rng.uniform(*b[j])) for j in js})
    return q


def ik_job(args):
    vid, finger, t, s = args
    m = _model(vid)
    qstar = planted_target(m, finger, t)
    lm = CHAIN_LM["thumb"][1:] + CHAIN_LM[finger][1:]
    target = m.forward(qstar).landmarks[lm]
    b = solver_bounds(m)
    js = pinch_joints(m, finger)
    base = m.preset("neutral")
    cost = lambda v: float(np.mean(np.sum((m.forward({**base, **dict(zip(js, v))}).landmarks[lm] - target) ** 2, axis=1))) / 1e-6
    r = coordinate_descent(cost, [b[j][0] for j in js], [b[j][1] for j in js], seed=s, **BUDGET)
    rms_mm = math.sqrt(r["cost"] * 1e-6) * 1000
    return {"variant": vid, "finger": finger, "target": t, "seed": s, "rms_mm": rms_mm, "success": rms_mm < 1.0,
            "evaluations": r["evaluations"], "termination": r["termination"]}


def planted_checks(mstar):
    ck = copy.deepcopy(PARAMS["checks"])
    deg5 = math.radians(5)
    ck["surface_contact"]["abs_max_m"] = 0.002
    ck["surface_contact"]["target_m"] = mstar["surface_separation_m"]
    ck["normal_mismatch"]["max_rad"] = mstar["normal_mismatch_rad"] + deg5
    ck["normal_mismatch"]["target_rad"] = mstar["normal_mismatch_rad"]
    ck["facing"]["max_rad"] = mstar["pad_facing_angle_rad"] + deg5
    ck["facing"]["target_rad"] = mstar["pad_facing_angle_rad"]
    ck["no_hook"]["dip_minus_pip_max_rad"] = max(ck["no_hook"]["dip_minus_pip_max_rad"], mstar["dip_minus_pip_rad"] + deg5)
    ck["curl"]["max_rad"] = max(ck["curl"]["max_rad"], mstar["curl_rad"] + deg5)
    ck["sideways_tilt"]["abs_max_rad"] = max(ck["sideways_tilt"]["abs_max_rad"], abs(mstar["sideways_tilt_rad"]) + deg5)
    ck["self_intersection"]["penetration_max_m"] = mstar["max_penetration_m"] + 0.001
    ck["limit_margin"]["min_fraction"] = min(ck["limit_margin"]["min_fraction"], 0.5 * mstar["min_limit_margin_fraction"])
    ck["thumb_palmar"]["min_z_m"] = min(ck["thumb_palmar"]["min_z_m"], mstar["thumb_min_palmar_z_m"] - 0.002)
    return ck


def planted_job(args):
    vid, finger, t, s = args
    m = _model(vid)
    qstar = planted_target(m, finger, t)
    mstar = evaluate_pinch(m, qstar, finger, sensitivity=False, geometry="sphere-v0")
    ck = planted_checks(mstar)
    assert evaluate_pinch(m, qstar, finger, sensitivity=False, checks=ck, geometry="sphere-v0")["passes_provisional_checks"]   # feasible by construction
    r = solve_pinch(m, finger, seed=s, checks=ck, gap_target_m=mstar["surface_separation_m"], **BUDGET, geometry="sphere-v0")
    ev = evaluate_pinch(m, r["q"], finger, sensitivity=False, checks=ck, geometry="sphere-v0")
    ok = ev["passes_provisional_checks"] and abs(ev["surface_separation_m"] - mstar["surface_separation_m"]) <= 0.002
    return {"variant": vid, "finger": finger, "target": t, "seed": s, "success": bool(ok), "cost": r["cost"],
            "failed_checks": [k for k, v in ev["checks"].items() if not v], "evaluations": r["evaluations"],
            "termination": r["termination"], "planted_separation_mm": mstar["surface_separation_m"] * 1000}


def summarise(rows):
    per_start = sum(r["success"] for r in rows) / len(rows)
    groups = {}
    for r in rows:
        groups.setdefault((r["variant"], r["finger"], r["target"]), []).append(r["success"])
    best_of = sum(any(v) for v in groups.values()) / len(groups)
    return {"runs": len(rows), "success_rate_per_start": per_start, "success_rate_best_of_starts": best_of,
            "terminations": {t: sum(1 for r in rows if r["termination"] == t) for t in ("step_tolerance", "max_evaluations")}}


def main():
    t0 = time.time()
    jobs = [(v, f, t, s) for v in VARIANTS for f in FINGERS for t in range(N_TARGETS) for s in STARTS]
    with Pool(4) as p:
        ik = p.map(ik_job, jobs)
        planted = p.map(planted_job, jobs)
    out = {"schema": "gesture-os/solver-benchmark@1", "quick": QUICK, "budget": BUDGET, "starts": STARTS, "targets_per_case": N_TARGETS,
           "ik": {"summary": summarise(ik), "rows": ik}, "planted": {"summary": summarise(planted), "rows": planted},
           "runtime_s": round(time.time() - t0, 1)}
    (ROOT / "web/samples/solver_benchmark.json").write_text(json.dumps(out, indent=1))
    L = ["# M2b solver benchmark on known-reachable targets (generated by `python/tools/solver_benchmark.py`)", "",
         f"Engine: `coordinate_descent` (same as the opposition study). Budget {BUDGET}, starts {STARTS}, "
         f"{N_TARGETS} random targets per variant × finger. Runtime {out['runtime_s']} s." + (" **QUICK RUN.**" if QUICK else ""), "",
         "| Benchmark | Runs | Success per start | Success best-of-3 starts | Terminations |", "|---|---:|---:|---:|---|"]
    for name, key in (("Landmark IK recovery (RMS < 1 mm)", "ik"), ("Planted pinch (all planted checks)", "planted")):
        s = out[key]["summary"]
        L.append(f"| {name} | {s['runs']} | {s['success_rate_per_start']:.0%} | {s['success_rate_best_of_starts']:.0%} | {s['terminations']} |")
    L += ["", "## Per variant and finger (success per start)", "| Variant | Finger | IK | Planted | IK median RMS mm |", "|---|---|---:|---:|---:|"]
    for v in VARIANTS:
        for f in FINGERS:
            a = [r for r in ik if r["variant"] == v and r["finger"] == f]
            b = [r for r in planted if r["variant"] == v and r["finger"] == f]
            L.append(f"| {v} | {f} | {sum(r['success'] for r in a)}/{len(a)} | {sum(r['success'] for r in b)}/{len(b)} | "
                     f"{float(np.median([r['rms_mm'] for r in a])):.2f} |")
    fails = {}
    for r in planted:
        for c in r["failed_checks"]:
            fails[c] = fails.get(c, 0) + 1
    L += ["", f"Planted-pinch failing checks (count over failed runs): {fails or 'none'}", ""]
    (ROOT / "docs/reports/m2b-solver-benchmark.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
