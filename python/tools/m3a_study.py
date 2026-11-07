"""M3a study: axis-corrected Bc vs Ec, constrained solver, one factor at a time.

  python tools/m3a_study.py [--quick]  -> web/samples/m3a_study.json, docs/reports/m3a-study.md

Baseline (CONTROL): no hyperextension (visualization bounds), legacy CMC, pad scale 1.0, curl 170 deg, pulp pinch,
non-target fingers straight (R0). Factors varied alone:
  ext      modest_a MCP -10 / IP -10 deg; modest_b MCP -15 / IP -20 deg; stress MCP -30 / IP -30 deg (not beyond -30)
  cmc      CMC base position +-5 mm in X, Y, Z
  pad      pad/tip radii x0.8, x1.2
  curl     curl limit 150, 190 deg (170 = baseline), re-optimised
  type     tip-to-tip (all fingers), lateral (index)
Every case: 6 independent constrained-solver starts (seeds 0-5), 8000 evaluations max, per-pinch-type checks.
The heuristic solver is run at the baseline with the same seeds and budget for comparison.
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
from gesture_os.opposition import (PARAMS, effective_checks, evaluate_pinch, solve_pinch, solve_pinch_constrained,  # noqa: E402
                                   solver_bounds)

QUICK = "--quick" in sys.argv
VARIANTS = ["Bc", "Ec"]
FINGERS = ["index", "middle", "ring", "pinky"]
SEEDS = [0, 1] if QUICK else list(range(6))
MAX_EVALS = 1500 if QUICK else 8000
D = math.radians
EXT_NEAR_BOUND_DEG = 2.0


def conditions():
    c = [{"id": "baseline", "factor": "baseline", "ext": "none (control)"}]
    for cid, lows, cat in (("ext_modest_a", [-10, -10], "modest"), ("ext_modest_b", [-15, -20], "modest"), ("ext_stress", [-30, -30], "stress")):
        c.append({"id": cid, "factor": "ext", "thumb_lower_deg": lows, "ext": cat})
    for ax, n in enumerate("XYZ"):
        for sgn in (-1, 1):
            off = [0.0, 0.0, 0.0]; off[ax] = 0.005 * sgn
            c.append({"id": f"cmc_{n}{'+' if sgn > 0 else '-'}5mm", "factor": "cmc", "cmc_offset_m": off})
    c += [{"id": "pad_x0.8", "factor": "pad", "pad_scale": 0.8}, {"id": "pad_x1.2", "factor": "pad", "pad_scale": 1.2}]
    c += [{"id": "curl_150", "factor": "curl", "curl_max_deg": 150}, {"id": "curl_190", "factor": "curl", "curl_max_deg": 190}]
    c += [{"id": "type_tip", "factor": "type", "pinch_type": "tip"}, {"id": "type_lateral", "factor": "type", "pinch_type": "lateral"}]
    if QUICK:
        c = [x for x in c if x["id"] in ("baseline", "ext_modest_b", "cmc_Z+5mm", "pad_x0.8", "type_tip")]
    return c


def model_for(vid, cond):
    raw = copy.deepcopy(load_spec(variant=vid).raw)
    if "cmc_offset_m" in cond:
        th = next(ch for ch in raw["chains"] if ch["name"] == "thumb")
        th["base_position"] = [a + b for a, b in zip(th["base_position"], cond["cmc_offset_m"])]
    return HandModel(HandSpec(raw))


def checks_for(cond):
    ck = copy.deepcopy(effective_checks(cond.get("pinch_type", "pulp")))
    if "curl_max_deg" in cond:
        ck["curl"]["max_rad"] = D(cond["curl_max_deg"])
    return ck


def extension_report(q, bnd):
    out = {}
    for j in ("thumb_mcp_flex", "thumb_ip_flex"):
        v = math.degrees(q[j])
        out[j] = {"deg": v, "extension": v < -0.5, "near_lower_bound": v - math.degrees(bnd[j][0]) < EXT_NEAR_BOUND_DEG}
    return out


def job(args):
    solver, vid, cid, finger, seed = args
    cond = next(c for c in conditions() if c["id"] == cid)
    m = model_for(vid, cond)
    pt = cond.get("pinch_type", "pulp")
    bnd = solver_bounds(m, "visualization", cond.get("thumb_lower_deg"))
    ck = checks_for(cond)
    ps = cond.get("pad_scale", 1.0)
    t0 = time.time()
    if solver == "constrained":
        r = solve_pinch_constrained(m, finger, pinch_type=pt, bounds=bnd, seed=seed, checks=ck, max_evals=MAX_EVALS, pad_scale=ps, geometry="sphere-v0")
    else:
        r = solve_pinch(m, finger, pinch_type=pt, bounds=bnd, seed=seed, checks=ck, max_evals=MAX_EVALS, pad_scale=ps, geometry="sphere-v0")
    ev = evaluate_pinch(m, r["q"], finger, pinch_type=pt, bounds=bnd, checks=ck, pad_scale=ps, geometry="sphere-v0")
    return {"solver": solver, "variant": vid, "condition": cid, "finger": finger, "seed": seed, "q": r["q"],
            "passes": ev["passes_provisional_checks"], "metrics": ev, "violations": r.get("violations"),
            "evaluations": r["evaluations"], "termination": r["termination"], "runtime_s": round(time.time() - t0, 2),
            "extension": extension_report(r["q"], bnd)}


def score(row):
    """Rank starts: passing first, then smallest total normalised violation, then best alignment."""
    m = row["metrics"]
    ck = m["checks"]
    v = (abs(m["surface_separation_m"]) / 0.002 if not ck["surface_contact"] else 0) + sum(0 if ok else 1 for ok in ck.values())
    return (0 if row["passes"] else 1, v, m["normal_mismatch_rad"])


def main():
    t0 = time.time()
    conds = conditions()
    jobs = [("constrained", v, c["id"], f, s) for c in conds for v in VARIANTS for f in FINGERS for s in SEEDS
            if not (c.get("pinch_type") == "lateral" and f != "index")]
    jobs += [("heuristic", v, "baseline", f, s) for v in VARIANTS for f in FINGERS for s in SEEDS]
    print(f"{len(jobs)} starts", flush=True)
    rows = []
    with Pool(4) as p:
        for i, r in enumerate(p.imap_unordered(job, jobs, chunksize=1)):
            rows.append(r)
            if i % 50 == 0:
                print(f"{i}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    res = {}
    for solver in ("constrained", "heuristic"):
        for c in conds:
            for v in VARIANTS:
                for f in FINGERS:
                    rr = [r for r in rows if r["solver"] == solver and r["condition"] == c["id"] and r["variant"] == v and r["finger"] == f]
                    if not rr:
                        continue
                    rr.sort(key=score)
                    b = rr[0]
                    res.setdefault(solver, {}).setdefault(c["id"], {}).setdefault(v, {})[f] = {
                        "passing_starts": sum(r["passes"] for r in rr), "n_starts": len(rr),
                        "best": {"q": b["q"], "metrics": b["metrics"], "seed": b["seed"], "violations": b["violations"],
                                 "termination": b["termination"], "extension": b["extension"]},
                        "starts": [{k: r[k] for k in ("seed", "passes", "evaluations", "termination", "runtime_s")} |
                                   {"failed_checks": [k for k, ok in r["metrics"]["checks"].items() if not ok],
                                    "curl_deg": math.degrees(r["metrics"]["curl_rad"]), "tilt_deg": math.degrees(r["metrics"]["sideways_tilt_rad"]),
                                    "mismatch_deg": math.degrees(r["metrics"]["normal_mismatch_rad"]),
                                    "separation_mm": r["metrics"]["surface_separation_m"] * 1000} for r in sorted(rr, key=lambda r: r["seed"])]}
    parity = []
    for v in VARIANTS:
        for f in ("index", "middle"):
            for cid in ("baseline", "ext_modest_b", "type_tip", "type_lateral"):
                r = res["constrained"].get(cid, {}).get(v, {}).get(f)
                if r:
                    c = next(x for x in conds if x["id"] == cid)
                    parity.append({"id": f"m3a:{cid}:{v}:{f}", "variant": v, "finger": f, "q": r["best"]["q"],
                                   "pinch_type": c.get("pinch_type", "pulp"), "relax": "R0",
                                   "bounds": ["visualization", c.get("thumb_lower_deg")], "pad_scale": c.get("pad_scale", 1.0)})
    out = {"schema": "gesture-os/opposition-study@3", "milestone": "M3a", "quick": QUICK, "opposition_revision": PARAMS["revision"],
           "model_version": load_spec().raw["model_version"], "variants": {v: load_spec(variant=v).raw["variant"] for v in VARIANTS},
           "max_evals": MAX_EVALS, "seeds": SEEDS, "conditions": conds, "results": res, "cases_for_parity": parity,
           "runtime_s": round(time.time() - t0, 1),
           "disclaimer": "Exploratory kinematic study with illustrative geometry/radii and provisional per-type checks. "
                         "'passes' is not a validated natural pinch; extension-dependent passes are flagged."}
    (ROOT / "web/samples/m3a_study.json").write_text(json.dumps(out, indent=1))
    write_report(out)
    print(f"done in {out['runtime_s']} s")


def write_report(o):
    L = ["# M3a study: axis-corrected Bc vs Ec, constrained solver (generated by `python/tools/m3a_study.py`)", "", "> " + o["disclaimer"], "",
         f"Seeds {o['seeds']} · budget {o['max_evals']} evaluations/start · runtime {o['runtime_s']} s" + (" · **QUICK RUN**" if o["quick"] else ""), "",
         "Cell: passing starts/6 · best start: normal mismatch · curl · tilt · thumb MCP/IP ° (E = extension, ⚠ = within 2° of its bound) · failed checks with violation.", ""]
    res = o["results"]["constrained"]
    for c in o["conditions"]:
        L += [f"### {c['id']} ({c['factor']})", "", "| Variant | " + " | ".join(FINGERS) + " |", "|---|" + "---|" * len(FINGERS)]
        for v in VARIANTS:
            cells = []
            for f in FINGERS:
                r = res.get(c["id"], {}).get(v, {}).get(f)
                if not r:
                    cells.append("—"); continue
                m, b = r["best"]["metrics"], r["best"]
                ex = b["extension"]
                th = "/".join(f"{ex[j]['deg']:.0f}{'E' if ex[j]['extension'] else ''}{'⚠' if ex[j]['near_lower_bound'] and ex[j]['extension'] else ''}"
                              for j in ("thumb_mcp_flex", "thumb_ip_flex"))
                viol = b["violations"] or {}
                fails = []
                for k, ok in m["checks"].items():
                    if not ok:
                        amt = viol.get(k)
                        unit = "mm" if k in ("surface_contact", "no_self_intersection", "thumb_palmar") else "°"
                        val = (amt * 1000 if unit == "mm" else math.degrees(amt)) if amt else None
                        fails.append(f"{k.replace('_within_limit', '').replace('_', ' ')}" + (f" +{val:.1f}{unit}" if val else ""))
                cells.append(f"**{r['passing_starts']}/{r['n_starts']}** · mis {math.degrees(m['normal_mismatch_rad']):.0f}° · curl {math.degrees(m['curl_rad']):.0f}° · "
                             f"tilt {math.degrees(m['sideways_tilt_rad']):+.0f}° · th {th} · {', '.join(fails) or 'all pass'}")
            L.append(f"| {v} | " + " | ".join(cells) + " |")
        L.append("")
    h = o["results"].get("heuristic", {}).get("baseline", {})
    L += ["### Heuristic solver at baseline (same seeds and budget)", "", "| Variant | " + " | ".join(FINGERS) + " |", "|---|" + "---|" * len(FINGERS)]
    for v in VARIANTS:
        L.append(f"| {v} | " + " | ".join(f"{h[v][f]['passing_starts']}/{h[v][f]['n_starts']}" if f in h.get(v, {}) else "—" for f in FINGERS) + " |")
    (ROOT / "docs/reports/m3a-study.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
