"""M2b matched study: variants B and E under identical solver budgets, contact geometry and seeds, one factor at a time.

  python tools/m2b_study.py [--quick]   -> web/samples/opposition_study.json, docs/reports/m2b-study.md

Factors (each varied alone from the BASELINE = R0, visualization bounds, legacy CMC, pulp pinch, provisional checks):
  cmc_local   CMC base position +-5 mm in X, Y, Z (exploratory perturbation)
  cmc_stress  CMC base position +-10 mm in X, Y, Z (explicitly labelled geometry stress test)
  hyperext    exploration bounds (thumb MCP -15..90, IP -20..95) and thumb lower bounds -10 / -20 / -35 deg
  relax       R1 (non-target fixed modest flexion), R2 (non-target optimised)
  curl        curl limit 120 / 150 / 190 deg (170 = baseline), RE-OPTIMISED
  tilt        sideways-tilt limit 25 / 35 deg (15 = baseline), RE-OPTIMISED
  pinch_type  tip-to-tip (all fingers), lateral (index)
Every case: 6 independent starts (seeds 0-5), 250 samples, 8000 evaluations max. Reports best / median / worst.
"""
from __future__ import annotations
import copy, json, math, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.spec import load_spec, HandSpec  # noqa: E402
from gesture_os.opposition import PARAMS, evaluate_pinch, solve_pinch, solver_bounds  # noqa: E402

QUICK = "--quick" in sys.argv
VARIANTS = ["B", "E"]
FINGERS = ["index", "middle", "ring", "pinky"]
SEEDS = list(range(2 if QUICK else 6))
BUDGET = dict(n_samples=40, max_evals=600) if QUICK else dict(n_samples=250, max_evals=8000)
D = math.radians


def conditions():
    c = [{"id": "baseline", "factor": "baseline"}]
    for scale, fac in ((0.005, "cmc_local"), (0.010, "cmc_stress")):
        for ax, name in enumerate("XYZ"):
            for sgn in (-1, 1):
                off = [0.0, 0.0, 0.0]; off[ax] = sgn * scale
                c.append({"id": f"cmc_{name}{'+' if sgn > 0 else '-'}{round(scale * 1000)}mm", "factor": fac, "cmc_offset_m": off})
    c.append({"id": "hyperext_exploration", "factor": "hyperext", "bounds": ["exploration", None]})
    for lo in (-10, -20, -35):
        c.append({"id": f"hyperext_lower{lo}", "factor": "hyperext", "bounds": ["visualization", lo]})
    c += [{"id": "relax_R1", "factor": "relax", "relax": "R1"}, {"id": "relax_R2", "factor": "relax", "relax": "R2"}]
    for v in (120, 150, 190):
        c.append({"id": f"curl_{v}", "factor": "curl", "curl_max_deg": v})
    for v in (25, 35):
        c.append({"id": f"tilt_{v}", "factor": "tilt", "tilt_max_deg": v})
    c += [{"id": "type_tip", "factor": "pinch_type", "pinch_type": "tip"}, {"id": "type_lateral", "factor": "pinch_type", "pinch_type": "lateral"}]
    if QUICK:
        keep = {"baseline", "cmc_X+5mm", "hyperext_exploration", "relax_R1", "curl_190", "type_tip"}
        c = [x for x in c if x["id"] in keep]
    return c


def model_for(vid, cond):
    raw = copy.deepcopy(load_spec(variant=vid).raw)
    if "cmc_offset_m" in cond:
        th = next(ch for ch in raw["chains"] if ch["name"] == "thumb")
        th["base_position"] = [a + b for a, b in zip(th["base_position"], cond["cmc_offset_m"])]
    return HandModel(HandSpec(raw))


def checks_for(cond):
    ck = copy.deepcopy(PARAMS["checks"])
    if "curl_max_deg" in cond:
        ck["curl"]["max_rad"] = D(cond["curl_max_deg"])
    if "tilt_max_deg" in cond:
        ck["sideways_tilt"]["abs_max_rad"] = D(cond["tilt_max_deg"])
    return ck


def cmc_geometry(m):
    """CMC displacement relative to landmarks and simple plausibility indicators (reported, not enforced)."""
    L = m.forward(m.preset("neutral")).landmarks
    cmc, w, imcp = L[1], L[0], L[5]
    d = imcp - w
    radial_side = float(np.cross(d, cmc - w)[2] / np.linalg.norm(d))      # < 0 when the CMC lies radial (+X side) of the line
    return {"cmc_m": cmc.tolist(), "from_wrist_m": (cmc - w).tolist(), "from_index_mcp_m": (cmc - imcp).tolist(),
            "dist_to_finger_bases_m": {f: float(np.linalg.norm(cmc - L[i])) for f, i in (("index", 5), ("middle", 9), ("ring", 13), ("pinky", 17))},
            "signed_dist_to_index_metacarpal_line_m": -radial_side,
            "proximal_of_index_mcp": bool(cmc[1] < imcp[1])}


def job(args):
    vid, cid, finger, seed = args
    cond = next(c for c in conditions() if c["id"] == cid)
    m = model_for(vid, cond)
    ptype = cond.get("pinch_type", "pulp")
    relax = cond.get("relax", "R0")
    bmode, blo = cond.get("bounds", ["visualization", None])
    bnd = solver_bounds(m, bmode, blo)
    ck = checks_for(cond)
    t0 = time.time()
    r = solve_pinch(m, finger, pinch_type=ptype, relax=relax, bounds=bnd, seed=seed, checks=ck, **BUDGET, geometry="sphere-v0")
    ev = evaluate_pinch(m, r["q"], finger, pinch_type=ptype, bounds=bnd, relax=relax, sensitivity=True, checks=ck, geometry="sphere-v0")
    return {"variant": vid, "condition": cid, "finger": finger, "seed": seed, "cost": r["cost"], "evaluations": r["evaluations"],
            "termination": r["termination"], "runtime_s": round(time.time() - t0, 2), "q": r["q"], "metrics": ev}


def compact(row):
    m = row["metrics"]
    return {k: row[k] for k in ("seed", "cost", "evaluations", "termination", "runtime_s")} | {
        "passes": m["passes_provisional_checks"], "failed_checks": [k for k, v in m["checks"].items() if not v],
        "surface_separation_mm": m["surface_separation_m"] * 1000, "normal_mismatch_deg": math.degrees(m["normal_mismatch_rad"]),
        "facing_deg": math.degrees(m["pad_facing_angle_rad"]), "curl_deg": math.degrees(m["curl_rad"]),
        "tilt_deg": math.degrees(m["sideways_tilt_rad"]), "penetration_mm": m["max_penetration_m"] * 1000,
        "min_margin": m["min_limit_margin_fraction"], "limiting_joint": m["limiting_joint"],
        "thumb_hyperextension_deg": {k: math.degrees(v) for k, v in m["thumb_hyperextension"].items()}}


def main():
    t0 = time.time()
    conds = conditions()
    jobs = [(v, c["id"], f, s) for c in conds for v in VARIANTS for f in FINGERS for s in SEEDS
            if not (c.get("pinch_type") == "lateral" and f != "index")]
    print(f"{len(jobs)} solver starts", flush=True)
    rows = []
    with Pool(4) as p:
        for i, r in enumerate(p.imap_unordered(job, jobs, chunksize=1)):
            rows.append(r)
            if i % 50 == 0:
                print(f"{i}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    results, parity = {}, []
    for c in conds:
        results[c["id"]] = {}
        for v in VARIANTS:
            results[c["id"]][v] = {}
            for f in FINGERS:
                rr = sorted([r for r in rows if r["condition"] == c["id"] and r["variant"] == v and r["finger"] == f], key=lambda r: r["cost"])
                if not rr:
                    continue
                best = rr[0]
                costs = [r["cost"] for r in rr]
                results[c["id"]][v][f] = {
                    "best": {"q": best["q"], "metrics": best["metrics"], "seed": best["seed"]},
                    "starts": [compact(r) for r in sorted(rr, key=lambda r: r["seed"])],
                    "cost_best": costs[0], "cost_median": float(np.median(costs)), "cost_worst": costs[-1],
                    "passing_starts": sum(r["metrics"]["passes_provisional_checks"] for r in rr), "n_starts": len(rr)}
                if c["id"] in ("baseline", "relax_R2", "type_lateral", "hyperext_exploration") and f in ("index", "pinky"):
                    parity.append({"id": f"{c['id']}:{v}:{f}", "variant": v, "finger": f, "q": best["q"],
                                   "pinch_type": c.get("pinch_type", "pulp"), "relax": c.get("relax", "R0"),
                                   "bounds": c.get("bounds", ["visualization", None])})
    geom = {c["id"]: {v: cmc_geometry(model_for(v, c)) for v in VARIANTS} for c in conds if "cmc" in c["factor"] or c["id"] == "baseline"}
    out = {"schema": "gesture-os/opposition-study@2", "milestone": "M2b", "quick": QUICK, "opposition_revision": PARAMS["revision"],
           "model_version": load_spec().raw["model_version"], "variants": {v: load_spec(variant=v).raw["variant"] for v in VARIANTS},
           "budget": BUDGET, "seeds": SEEDS, "conditions": conds, "cmc_geometry": geom, "results": results,
           "cases_for_parity": parity, "runtime_s": round(time.time() - t0, 1),
           "disclaimer": "Exploratory kinematic study: illustrative geometry and radii, provisional/undecided checks, heuristic "
                         "optimizer. 'passes' is not a validated natural pinch."}
    (ROOT / "web/samples/opposition_study.json").write_text(json.dumps(out, indent=1))
    write_report(out)
    print(f"done in {out['runtime_s']} s")


def write_report(o):
    L = ["# M2b study: variants B and E, one factor at a time (generated by `python/tools/m2b_study.py`)", "", "> " + o["disclaimer"], "",
         f"Model {o['model_version']} · opposition revision {o['opposition_revision']} · seeds {o['seeds']} · budget {o['budget']} · "
         f"runtime {o['runtime_s']} s" + (" · **QUICK RUN**" if o["quick"] else ""), "",
         "Cell = starts passing all provisional checks / starts · best cost · median · worst. Failing checks listed for the best start.", ""]
    factors = []
    for c in o["conditions"]:
        if c["factor"] not in factors:
            factors.append(c["factor"])
    for fac in factors:
        L += [f"## Factor: {fac}", "", "| Condition | Variant | " + " | ".join(FINGERS) + " |", "|---|---|" + "---|" * len(FINGERS)]
        for c in o["conditions"]:
            if c["factor"] != fac and not (c["id"] == "baseline"):
                continue
            for v in VARIANTS:
                cells = []
                for f in FINGERS:
                    r = o["results"][c["id"]][v].get(f)
                    if not r:
                        cells.append("—"); continue
                    bm = r["best"]["metrics"]
                    fails = ",".join(k.replace("_within_limit", "").replace("_", " ") for k, ok in bm["checks"].items() if not ok) or "all pass"
                    cells.append(f"{r['passing_starts']}/{r['n_starts']} · {r['cost_best']:.2f}/{r['cost_median']:.2f}/{r['cost_worst']:.2f} · "
                                 f"mis {math.degrees(bm['normal_mismatch_rad']):.0f}° · curl {math.degrees(bm['curl_rad']):.0f}° · "
                                 f"tilt {math.degrees(bm['sideways_tilt_rad']):+.0f}° · {fails}")
                L.append(f"| {c['id']} | {v} | " + " | ".join(cells) + " |")
        L.append("")
    L += ["## CMC geometry per condition (neutral pose)", "", "| Condition | Variant | CMC (mm) | from index MCP (mm) | signed dist. to index-metacarpal line (mm, + radial) | proximal of index MCP |", "|---|---|---|---|---:|---|"]
    for cid, per in o["cmc_geometry"].items():
        for v, g in per.items():
            mm = lambda x: "(" + ", ".join(f"{1000 * a:.0f}" for a in x) + ")"
            L.append(f"| {cid} | {v} | {mm(g['cmc_m'])} | {mm(g['from_index_mcp_m'])} | {1000 * g['signed_dist_to_index_metacarpal_line_m']:.1f} | {g['proximal_of_index_mcp']} |")
    term = {}
    for cid, per in o["results"].items():
        for v, pf in per.items():
            for f, r in pf.items():
                for s in r["starts"]:
                    term[s["termination"]] = term.get(s["termination"], 0) + 1
    L += ["", f"Solver terminations over all starts: {term}", ""]
    (ROOT / "docs/reports/m2b-study.md").write_text("\n".join(L))


if __name__ == "__main__":
    main()
