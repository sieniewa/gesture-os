"""M2b stage 2: constraint-margin polish of every best solution (solver-formulation test).

The study objective uses one-sided hinge penalties that vanish AT a threshold, so optima can sit marginally beyond a
limit (e.g. curl 170.3 deg vs 170). This stage re-descends from each best solution with the OBJECTIVE thresholds moved
slightly inside the limits (interior margin), then re-evaluates with the UNCHANGED nominal checks of that condition.
Evaluation thresholds are never relaxed.

  python tools/m2b_polish.py   (after m2b_study.py) -> updates web/samples/opposition_study.json ("polished"), appends report
"""
from __future__ import annotations
import copy, json, math, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os.opposition import evaluate_pinch, moving_joints, solve_pinch, solver_bounds  # noqa: E402
from m2b_study import model_for, checks_for, VARIANTS, FINGERS  # noqa: E402

D = math.radians
MARGIN = {"curl_rad": D(2), "tilt_rad": D(1), "angle_rad": D(2), "hook_rad": D(1), "penetration_m": 0.0002, "limit_fraction": 0.01,
          "palmar_m": 0.0005}
STUDY = ROOT / "web/samples/opposition_study.json"


def interior(ck):
    o = copy.deepcopy(ck)
    o["curl"]["max_rad"] -= MARGIN["curl_rad"]
    o["sideways_tilt"]["abs_max_rad"] -= MARGIN["tilt_rad"]
    o["normal_mismatch"]["max_rad"] -= MARGIN["angle_rad"]
    o["facing"]["max_rad"] -= MARGIN["angle_rad"]
    o["no_hook"]["dip_minus_pip_max_rad"] -= MARGIN["hook_rad"]
    o["self_intersection"]["penetration_max_m"] -= MARGIN["penetration_m"]
    o["limit_margin"]["min_fraction"] += MARGIN["limit_fraction"]
    o["thumb_palmar"]["min_z_m"] += MARGIN["palmar_m"]
    return o


def job(args):
    cond, vid, finger, q = args
    m = model_for(vid, cond)
    ptype, relax = cond.get("pinch_type", "pulp"), cond.get("relax", "R0")
    bm, blo = cond.get("bounds", ["visualization", None])
    bnd = solver_bounds(m, bm, blo)
    nominal = checks_for(cond)
    js = moving_joints(m, finger, relax)
    r = solve_pinch(m, finger, pinch_type=ptype, relax=relax, bounds=bnd, checks=interior(nominal), init=[q[j] for j in js], max_evals=8000, geometry="sphere-v0")
    ev = evaluate_pinch(m, r["q"], finger, pinch_type=ptype, bounds=bnd, relax=relax, checks=nominal, geometry="sphere-v0")
    return cond["id"], vid, finger, {"q": r["q"], "metrics": ev, "evaluations": r["evaluations"], "termination": r["termination"]}


def main():
    t0 = time.time()
    o = json.loads(STUDY.read_text())
    jobs = []
    for c in o["conditions"]:
        for v in VARIANTS:
            for f in FINGERS:
                r = o["results"][c["id"]][v].get(f)
                if r:
                    jobs.append((c, v, f, r["best"]["q"]))
    with Pool(4) as p:
        out = p.map(job, jobs)
    pol = {}
    for cid, v, f, r in out:
        pol.setdefault(cid, {}).setdefault(v, {})[f] = r
    o["polished"] = {"description": __doc__.strip().splitlines()[0], "objective_interior_margin": MARGIN, "results": pol,
                     "runtime_s": round(time.time() - t0, 1)}
    for cid, per in pol.items():                                   # polished passing cases join the parity fixtures
        for v, pf in per.items():
            for f, r in pf.items():
                if r["metrics"]["passes_provisional_checks"]:
                    c = next(x for x in o["conditions"] if x["id"] == cid)
                    o["cases_for_parity"].append({"id": f"polished:{cid}:{v}:{f}", "variant": v, "finger": f, "q": r["q"],
                                                  "pinch_type": c.get("pinch_type", "pulp"), "relax": c.get("relax", "R0"),
                                                  "bounds": c.get("bounds", ["visualization", None])})
    STUDY.write_text(json.dumps(o, indent=1))
    L = ["", "## Stage 2: constraint-margin polish (objective thresholds moved inside; evaluation thresholds unchanged)", "",
         f"Interior margins: curl 2°, tilt 1°, mismatch/facing 2°, hook 1°, penetration 0.2 mm, limit margin +1 %, palmar 0.5 mm. "
         f"Runtime {o['polished']['runtime_s']} s.", "",
         "| Condition | Variant | " + " | ".join(FINGERS) + " |", "|---|---|" + "---|" * len(FINGERS)]
    for c in o["conditions"]:
        for v in VARIANTS:
            cells = []
            for f in FINGERS:
                r = pol.get(c["id"], {}).get(v, {}).get(f)
                if not r:
                    cells.append("—"); continue
                m = r["metrics"]
                fails = ",".join(k.replace("_within_limit", "").replace("_", " ") for k, ok in m["checks"].items() if not ok)
                cells.append(("**PASS**" if m["passes_provisional_checks"] else "fail") +
                             f" · mis {math.degrees(m['normal_mismatch_rad']):.0f}° · curl {math.degrees(m['curl_rad']):.0f}° · {fails or '—'}")
            L.append(f"| {c['id']} | {v} | " + " | ".join(cells) + " |")
    n_pass = sum(1 for _, _, _, r in out if r["metrics"]["passes_provisional_checks"])
    L += ["", f"Polished cases passing all provisional checks: {n_pass}/{len(out)}.", ""]
    rep = ROOT / "docs/reports/m2b-study.md"
    rep.write_text(rep.read_text() + "\n".join(L))
    print(f"{n_pass}/{len(out)} pass after polish; {o['polished']['runtime_s']} s")


if __name__ == "__main__":
    main()
