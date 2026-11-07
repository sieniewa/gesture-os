"""M2 thumb-opposition study: variants A-D (+ exploratory E) with identical legacy geometry and solver.

  python tools/thumb_study.py            # full run: sweeps, variant files, results JSON, report
  python tools/thumb_study.py --quick    # small budgets (smoke test)

Writes:
  spec/variants/{A,B,C,D,E}.json        experimental model overlays (NOT part of approved GOS-Hand-1)
  web/samples/opposition_study.json     solved postures + metrics for the browser comparison tool
  docs/reports/m2-thumb-opposition.md   generated report
All results are geometric/kinematic properties of illustrative models; none is anatomical validation.
"""
from __future__ import annotations
import itertools, json, math, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os import HandModel  # noqa: E402
from gesture_os.spec import load_spec  # noqa: E402
from gesture_os.opposition import solve_pinch, evaluate_pinch, PARAMS  # noqa: E402

FINGERS = ["index", "middle", "ring", "pinky"]
QUICK = "--quick" in sys.argv
D0 = np.array([0.030, 0.021, 0.0]) / np.linalg.norm([0.030, 0.021, 0.0])
Z = np.array([0.0, 0.0, 1.0])
deg = math.radians
BASE = json.load(open(ROOT / "spec/hand_model.json"))
THUMB = next(c for c in BASE["chains"] if c["name"] == "thumb")
VERSION = BASE["model_version"]


def ov(vid, label, desc, params, thumb=None, add=None):
    o = {"schema": "gesture-os/hand-model-variant@1", "variant_id": vid, "label": label,
         "status": "EXPERIMENTAL - not part of the approved 20-DOF GOS-Hand-1 baseline; not validated anatomy",
         "base_model_version": VERSION, "description": desc, "parameters": params}
    if thumb:
        o["chain_overrides"] = {"thumb": thumb}
    if add:
        o["add_joints"] = add
    return o


def r(x):
    return [round(float(v), 15) for v in x]


def thumb_links(cmc_extra=None, mcp_abd=False, tilt=0.0):
    """Thumb link rotations. tilt (rad): MCP/IP hinge axis = Ry(tilt) * local z (0 = M1 axis, pi/2 = palmar)."""
    L = json.loads(json.dumps(THUMB["links"]))
    cmc = [{"axis": "z", "joint": "thumb_cmc_flex", "sign": 1}, {"axis": "x", "joint": "thumb_cmc_abd", "sign": 1}]
    if cmc_extra:
        cmc.append(cmc_extra)
    L[0]["rotations"] = cmc
    for k, j in ((1, "thumb_mcp_flex"), (2, "thumb_ip_flex")):
        rots = [{"axis": "z", "joint": j, "sign": 1}]
        if tilt:
            rots = [{"axis": "y", "terms": [], "offset": tilt}] + rots + [{"axis": "y", "terms": [], "offset": -tilt}]
        if k == 1 and mcp_abd:
            rots = [{"axis": "x", "joint": "thumb_mcp_abd", "sign": 1}] + rots
        L[k]["rotations"] = rots
    return L


MCP_ABD = [{"name": "thumb_mcp_abd", "legacy_id": "x00", "group": "thumb", "optional": False, "experimental": True,
            "visualization_bounds": [deg(-20), deg(20)], "anatomical_bounds": None,
            "note": "EXPERIMENTAL 5th thumb DOF. Positive = palmar deviation of the proximal phalanx out of the thumb flexion "
                    "plane. Visualization bounds are illustrative, not anatomical ROM."}]


def variant_B(alpha, beta, tilt):
    y = math.cos(alpha) * D0 + math.sin(alpha) * Z                     # neutral metacarpal elevated palmar by alpha
    z = Z - np.dot(Z, y) * y; z /= np.linalg.norm(z)
    x = np.cross(y, z)
    z2 = math.cos(beta) * z + math.sin(beta) * x                         # fixed pronation offset about the metacarpal
    return ov("B", "4-DOF, revised axes and neutral orientation",
              "Same 4 DOFs and legacy lengths; neutral metacarpal elevation, fixed axial pronation offset and MCP/IP hinge tilt "
              "chosen by grid sweep (best total objective over the four fingers). Uncalibrated.",
              {"neutral_elevation_rad": alpha, "pronation_offset_rad": beta, "mcp_ip_hinge_tilt_rad": tilt},
              thumb={"rest_y": r(y), "rest_z_hint": r(z2), "links": thumb_links(tilt=tilt)})


def variant_C():
    return ov("C", "5-DOF, + thumb MCP abduction", "Variant A plus an independent thumb MCP abduction joint (x00).",
              {}, thumb={"links": thumb_links(mcp_abd=True)}, add=MCP_ABD)


def variant_D(k_flex, k_abd, label="D", thumb_base=None, tilt=0.0, desc=None):
    extra = {"axis": "y", "terms": [{"joint": "thumb_cmc_flex", "coef": k_flex}, {"joint": "thumb_cmc_abd", "coef": k_abd}], "offset": 0.0}
    thumb = {"links": thumb_links(cmc_extra=extra, mcp_abd=True, tilt=tilt)}
    if thumb_base:
        thumb.update(thumb_base)
    return ov(label, "5-DOF + coupled CMC axial rotation" if label == "D" else "Exploratory: B geometry + C + D",
              desc or ("Variant C plus CMC axial rotation about the metacarpal coupled to CMC flexion/abduction: "
                       "axial = k_flex*cmc_flex + k_abd*cmc_abd (positive turns the thumb pad toward the palm). "
                       "Coefficients chosen by grid sweep. No new independent DOF."),
              {"k_flex": k_flex, "k_abd": k_abd}, thumb=thumb, add=MCP_ABD)


def _solve(args):
    overlay, finger, budget, seed = args
    m = HandModel(load_spec(variant=overlay))
    q, J = solve_pinch(m, finger, n_samples=budget[0], n_starts=budget[1], seed=seed)
    return J, q


def score(overlay, budget, pool, seeds=(0,)):
    jobs = [(overlay, f, budget, s) for f in FINGERS for s in seeds]
    res = pool.map(_solve, jobs)
    best = {}
    for (o, f, b, s), (J, q) in zip(jobs, res):
        if f not in best or J < best[f][0]:
            best[f] = (J, q)
    return best


def main():
    t0 = time.time()
    sweep_budget = (60, 1) if QUICK else (250, 2)
    final_budget = (80, 1) if QUICK else (700, 4)
    seeds = (0,) if QUICK else (0, 1, 2)
    out = {"schema": "gesture-os/opposition-study@1", "model_version": VERSION, "quick": QUICK,
           "params": PARAMS, "solver": {"sweep_budget": sweep_budget, "final_budget": final_budget, "seeds": list(seeds)},
           "disclaimer": "Kinematic study of illustrative models with legacy uncalibrated geometry and provisional rubric. "
                         "Not anatomical validation; not acceptance criteria."}
    with Pool(4) as pool:
        # --- B sweep
        grid_B = list(itertools.product([0, deg(20), deg(40)], [deg(-30), 0, deg(30), deg(60)], [0, deg(30), deg(60)]))
        if QUICK:
            grid_B = grid_B[::9]
        sweepB = []
        for a, b, g in grid_B:
            s = score(variant_B(a, b, g), sweep_budget, pool)
            sweepB.append({"neutral_elevation_deg": round(math.degrees(a)), "pronation_offset_deg": round(math.degrees(b)),
                           "hinge_tilt_deg": round(math.degrees(g)), "objective_sum": sum(v[0] for v in s.values()),
                           "per_finger_objective": {f: v[0] for f, v in s.items()}})
            print(f"B a={math.degrees(a):.0f} b={math.degrees(b):.0f} g={math.degrees(g):.0f}: {sweepB[-1]['objective_sum']:.2f}", flush=True)
        bB = min(sweepB, key=lambda x: x["objective_sum"])
        B = variant_B(deg(bB["neutral_elevation_deg"]), deg(bB["pronation_offset_deg"]), deg(bB["hinge_tilt_deg"]))
        # --- D sweep
        grid_D = list(itertools.product([-0.5, 0.0, 0.25, 0.5, 0.75, 1.0], [-0.5, 0.0, 0.5]))
        if QUICK:
            grid_D = grid_D[::6]
        sweepD = []
        for kf, ka in grid_D:
            s = score(variant_D(kf, ka), sweep_budget, pool)
            sweepD.append({"k_flex": kf, "k_abd": ka, "objective_sum": sum(v[0] for v in s.values()),
                           "per_finger_objective": {f: v[0] for f, v in s.items()}})
            print(f"D kf={kf} ka={ka}: {sweepD[-1]['objective_sum']:.2f}", flush=True)
        bD = min(sweepD, key=lambda x: x["objective_sum"])
        D = variant_D(bD["k_flex"], bD["k_abd"])
        E = variant_D(bD["k_flex"], bD["k_abd"], label="E", thumb_base={k: B["chain_overrides"]["thumb"][k] for k in ("rest_y", "rest_z_hint")},
                      tilt=deg(bB["hinge_tilt_deg"]),
                      desc="EXPLORATORY combination (not requested): variant B axes/neutral orientation + C's MCP abduction + D's coupling.")
        E["parameters"] = {**B["parameters"], **D["parameters"]}
        A = ov("A", "4-DOF M1 baseline", "Canonical model 0.4.x thumb (M1 axes), no overrides.", {})
        variants = {"A": A, "B": B, "C": variant_C(), "D": D, "E": E}
        (ROOT / "spec/variants").mkdir(exist_ok=True)
        for k, v in variants.items():
            (ROOT / f"spec/variants/{k}.json").write_text(json.dumps(v, indent=1))
        # --- final solves
        results = {}
        for k, v in variants.items():
            best = score(v, final_budget, pool, seeds)
            m = HandModel(load_spec(variant=v))
            results[k] = {}
            for f in FINGERS:
                J, q = best[f]
                ev = evaluate_pinch(m, q, f)
                results[k][f] = {"objective": J, "q": {j: q[j] for j in m.joint_names}, "metrics": ev}
                print(f"{k} {f}: J={J:.3f} natural={ev['natural_provisional']} gap={ev['pad_gap_m']*1000:.1f}mm "
                      f"opp={math.degrees(ev['pad_opposition_angle_rad']):.0f}deg", flush=True)
        # M1 Pinch preset, evaluated as-is (reference point)
        mA = HandModel()
        results["A"]["index"]["m1_pinch_preset_metrics"] = evaluate_pinch(mA, mA.preset("pinch"), "index")
    out.update(sweep_B=sweepB, best_B=bB, sweep_D=sweepD, best_D=bD,
               variants={k: {"label": v["label"], "description": v["description"], "parameters": v["parameters"]} for k, v in variants.items()},
               results=results, runtime_s=round(time.time() - t0, 1))
    (ROOT / "web/samples/opposition_study.json").write_text(json.dumps(out, indent=1))
    write_report(out)
    print(f"done in {out['runtime_s']} s")


def write_report(o):
    D = math.degrees
    rub = o["params"]["rubric"]
    L = ["# M2 report: thumb opposition, variants A-D (generated by `python/tools/thumb_study.py`)", "",
         "> " + o["disclaimer"], "",
         f"Model {o['model_version']} · legacy segment lengths for every variant · non-target fingers neutral · wrist off · "
         f"solver budget {o['solver']['final_budget']} × seeds {o['solver']['seeds']}" + (" · **QUICK RUN**" if o["quick"] else ""), "",
         "## Provisional rubric (Claude's proposal for review, not acceptance criteria)",
         f"- pad contact: |pad gap| ≤ {rub['pad_gap_abs_max_m']*1000:.0f} mm (pad centres at {o['params']['pad']['fraction_along_distal_segment']:.0%} of the distal segment, illustrative pad radii)",
         f"- pads opposed: angle(n_thumb, −n_finger) ≤ {D(rub['pad_opposition_angle_max_rad']):.0f}°; pads facing each other's centre ≤ {D(rub['pad_facing_angle_max_rad']):.0f}°",
         f"- no hook: DIP − PIP ≤ {D(rub['dip_minus_pip_max_rad']):.0f}° and MCP+PIP+DIP ≤ {D(rub['finger_total_flexion_max_rad']):.0f}°",
         f"- no self-intersection: capsule penetration ≤ {rub['penetration_max_m']*1000:.0f} mm; within limits: every used joint ≥ {rub['limit_margin_min_fraction']:.0%} of its range from a visualization bound",
         f"- moderate finger abduction: |target MCP abduction| ≤ {D(rub['finger_abduction_abs_max_rad']):.0f}°; thumb palmar: thumb IP and tip not dorsal of the palm plane",
         f"- rubric revision: {o['params'].get('rubric_revision', '1')}", "",
         "## Variants", "| | Model | Parameters |", "|---|---|---|"]
    for k, v in o["variants"].items():
        ps = ", ".join(f"{a} = {(round(D(b)) if a.endswith('_rad') else b)}{'°' if a.endswith('_rad') else ''}" for a, b in v["parameters"].items()) or "—"
        L.append(f"| {k} | {v['label']} | {ps.replace('_rad', '')} |")
    L += ["", "## Results (best solution per variant and finger)", "",
          "| Variant | Finger | Natural (prov.) | Pad gap mm | Tip sep. mm | Pad opposition ° | Facing ° | MCP/PIP/DIP ° | Penetration mm | Min limit margin | Sensitivity mm/° | Failing checks |",
          "|---|---|---|---:|---:|---:|---:|---|---:|---|---:|---|"]
    for k, per in o["results"].items():
        for f, rr in per.items():
            m, q = rr["metrics"], rr["q"]
            fails = ", ".join(c for c, ok in m["rubric"].items() if not ok) or "—"
            L.append(f"| {k} | {f} | {'yes' if m['natural_provisional'] else 'no'} | {m['pad_gap_m']*1000:.1f} | {m['tip_separation_m']*1000:.1f} | "
                     f"{D(m['pad_opposition_angle_rad']):.0f} | {D(m['pad_facing_angle_rad']):.0f} | "
                     f"{D(q[f + '_mcp_flex']):.0f}/{D(q[f + '_pip_flex']):.0f}/{D(q[f + '_dip_flex']):.0f} | {m['max_penetration_m']*1000:.1f} | "
                     f"{m['min_limit_margin_fraction']:.0%} ({m['limiting_joint']}) | {m['contact_sensitivity_mm_per_deg']:.2f} | {fails} |")
    pm = o["results"]["A"]["index"]["m1_pinch_preset_metrics"]
    L += ["", f"Reference: the M1 **Pinch preset** (variant A, index) scores pad gap {pm['pad_gap_m']*1000:.1f} mm, pad opposition "
          f"{D(pm['pad_opposition_angle_rad']):.0f}°, facing {D(pm['pad_facing_angle_rad']):.0f}°, failing: "
          + ", ".join(c for c, ok in pm["rubric"].items() if not ok) + ".", "",
          "## Natural-pinch count per variant", "| Variant | Fingers passing all provisional checks |", "|---|---|"]
    for k, per in o["results"].items():
        ok = [f for f, rr in per.items() if rr["metrics"]["natural_provisional"]]
        L.append(f"| {k} | {len(ok)}/4 {('(' + ', '.join(ok) + ')') if ok else ''} |")
    L += ["", "## Sweeps", f"Best B: elevation {o['best_B']['neutral_elevation_deg']}°, pronation offset {o['best_B']['pronation_offset_deg']}°, "
          f"hinge tilt {o['best_B']['hinge_tilt_deg']}° (objective sum {o['best_B']['objective_sum']:.2f}).",
          f"Best D: k_flex {o['best_D']['k_flex']}, k_abd {o['best_D']['k_abd']} (objective sum {o['best_D']['objective_sum']:.2f}).",
          "", "| B elevation ° | pronation ° | hinge tilt ° | objective sum |", "|---:|---:|---:|---:|"]
    for s in sorted(o["sweep_B"], key=lambda x: x["objective_sum"]):
        L.append(f"| {s['neutral_elevation_deg']} | {s['pronation_offset_deg']} | {s['hinge_tilt_deg']} | {s['objective_sum']:.2f} |")
    L += ["", "| D k_flex | k_abd | objective sum |", "|---:|---:|---:|"]
    for s in sorted(o["sweep_D"], key=lambda x: x["objective_sum"]):
        L.append(f"| {s['k_flex']} | {s['k_abd']} | {s['objective_sum']:.2f} |")
    L += ["", "## Interpretation", "See the M2 handoff (`docs/handoffs/`) for the written interpretation of these generated numbers.", ""]
    (ROOT / "docs/reports/m2-thumb-opposition.md").write_text("\n".join(L))


if __name__ == "__main__":
    main()
