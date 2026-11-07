"""M4 contact-geometry migration: sphere-v0 (legacy) -> contact-v1 (active).

  python tools/m4_contact_migration.py [--quick]
    -> web/samples/m4_contact_migration.json, docs/reports/m4-contact-migration.md

1. HISTORICAL (before): the stored M3a results (web/samples/m3a_study.json, sphere-v0). Every stored best solution is
   re-evaluated under sphere-v0 and must reproduce its stored pass/fail and metrics exactly (reproducibility check).
2. RE-SCORED: the SAME stored poses evaluated under contact-v1 (no re-optimisation).
3. RE-SOLVED: a deliberately small set of new constrained solves under contact-v1 (not a new sweep): conditions baseline,
   ext_modest_b, ext_stress, type_tip, type_lateral; variants Bc/Ec; seeds 0-2; budget 3000 evaluations per start.
Everything is R0 (synthetic, illustrative geometry). 'passes' is not a validated natural pinch.
"""
from __future__ import annotations
import json, math, sys, time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python")); sys.path.insert(0, str(ROOT / "python" / "tools"))
import m3a_study as M3  # noqa: E402
from gesture_os.opposition import PARAMS, evaluate_pinch, solve_pinch_constrained, solver_bounds  # noqa: E402

QUICK = "--quick" in sys.argv
# M5: opposition revision 6 changed the contact-v1 angular check; this historical (M4, revision 5) tool pins the old one.
REV5 = {"alignment_check": {"metric": "contact-v1/patch-centre-offset@1"}}
SEEDS = [0] if QUICK else [0, 1, 2]
BUDGET = 1200 if QUICK else 3000
CONDS = ["baseline", "ext_modest_b", "ext_stress", "type_tip", "type_lateral"]
VARIANTS = ["Bc", "Ec"]
FINGERS = ["index", "middle", "ring", "pinky"]
D = math.degrees


def cond(cid):
    return next(c for c in _all_conditions() if c["id"] == cid)


def _all_conditions():
    q = M3.QUICK
    M3.QUICK = False
    try:
        return M3.conditions()
    finally:
        M3.QUICK = q


def summary_v1(e):
    return {"passes": e["passes_provisional_checks"], "contact_state": e["contact_state"],
            "failed_checks": [k for k, ok in e["checks"].items() if not ok],
            "permitted_bone_gap_mm": e["permitted_bone_gap_m"] * 1e3, "whole_capsule_gap_mm": e["whole_capsule_gap_m"] * 1e3,
            "patch_gap_mm": None if e["patch_gap_m"] is None else e["patch_gap_m"] * 1e3, "patch_gap_exact": e["patch_gap_exact"],
            "patch_gap_sampled_mm_APPROX": e["patch_gap_sampled_m"] * 1e3, "patch_alignment_deg": D(e["patch_alignment_rad"]),
            "selected_pair": e["selected_pair"]["target_patch"], "max_penetration_mm": e["max_penetration_m"] * 1e3}


def historical_and_rescored():
    st = json.loads((ROOT / "web/samples/m3a_study.json").read_text())
    out, mismatches = [], 0
    for cid in CONDS:
        c = cond(cid)
        for v in VARIANTS:
            for f, res in st["results"]["constrained"].get(cid, {}).get(v, {}).items():
                m = M3.model_for(v, c)
                pt = c.get("pinch_type", "pulp")
                bnd = solver_bounds(m, "visualization", c.get("thumb_lower_deg"))
                ck = M3.checks_for(c)
                b = res["best"]
                old = evaluate_pinch(m, b["q"], f, pinch_type=pt, bounds=bnd, checks=ck, pad_scale=c.get("pad_scale", 1.0), geometry="sphere-v0")
                same = (old["passes_provisional_checks"] == b["metrics"]["passes_provisional_checks"]
                        and old["checks"] == b["metrics"]["checks"]
                        and abs(old["surface_separation_m"] - b["metrics"]["surface_separation_m"]) < 1e-12)
                mismatches += not same
                new = evaluate_pinch(m, b["q"], f, pinch_type=pt, bounds=bnd, checks=REV5)
                out.append({"condition": cid, "variant": v, "finger": f, "pinch_type": pt,
                            "historical_sphere_v0": {"passes": b["metrics"]["passes_provisional_checks"],
                                                     "passing_starts": res["passing_starts"], "n_starts": res["n_starts"],
                                                     "failed_checks": [k for k, ok in b["metrics"]["checks"].items() if not ok],
                                                     "surface_separation_mm": b["metrics"]["surface_separation_m"] * 1e3,
                                                     "normal_mismatch_deg": D(b["metrics"]["normal_mismatch_rad"])},
                            "reproduced_exactly": same, "rescored_contact_v1": summary_v1(new)})
    return out, mismatches


def job(args):
    v, cid, f, seed = args
    c = cond(cid)
    m = M3.model_for(v, c)
    pt = c.get("pinch_type", "pulp")
    bnd = solver_bounds(m, "visualization", c.get("thumb_lower_deg"))
    t0 = time.time()
    r = solve_pinch_constrained(m, f, pinch_type=pt, bounds=bnd, seed=seed, max_evals=BUDGET, checks=REV5)
    e = evaluate_pinch(m, r["q"], f, pinch_type=pt, bounds=bnd, checks=REV5)
    assert r["feasible"] == e["passes_provisional_checks"]
    return {"variant": v, "condition": cid, "finger": f, "seed": seed, "q": r["q"], "feasible": r["feasible"],
            "violations": r["violations"], "evaluations": r["evaluations"], "termination": r["termination"],
            "runtime_s": round(time.time() - t0, 1), "metrics": summary_v1(e), "extension": M3.extension_report(r["q"], bnd)}


def main():
    t0 = time.time()
    hist, mism = historical_and_rescored()
    print(f"historical rows {len(hist)}, mismatches {mism}", flush=True)
    jobs = [(v, cid, f, s) for cid in CONDS for v in VARIANTS for f in FINGERS for s in SEEDS
            if not (cid == "type_lateral" and f != "index")]
    with Pool(4) as p:
        rows = list(p.imap_unordered(job, jobs, chunksize=1))
    solved = {}
    for cid in CONDS:
        for v in VARIANTS:
            for f in FINGERS:
                rr = sorted([r for r in rows if (r["condition"], r["variant"], r["finger"]) == (cid, v, f)],
                            key=lambda r: (not r["feasible"], sum(r["violations"].values())))
                if rr:
                    solved.setdefault(cid, {}).setdefault(v, {})[f] = {"feasible_starts": sum(r["feasible"] for r in rr),
                                                                       "n_starts": len(rr), "best": rr[0]}
    out = {"schema": "gesture-os/contact-migration@1", "milestone": "M4", "quick": QUICK, "opposition_revision": PARAMS["revision"],
           "geometry_before": "sphere-v0", "geometry_after": "contact-v1", "seeds": SEEDS, "budget": BUDGET,
           "historical_reproduction_mismatches": mism, "historical_and_rescored": hist, "resolved_contact_v1": solved,
           "runtime_s": round(time.time() - t0, 1), "evidence_level": "R0",
           "disclaimer": "Synthetic exploratory kinematics with illustrative capsules/patches; rigid geometry, no soft tissue. "
                         "'passes' is not a validated natural pinch. Historical sphere-v0 values are reproduced, not altered."}
    (ROOT / "web/samples/m4_contact_migration.json").write_text(json.dumps(out, indent=1))
    write_report(out)
    print("done", out["runtime_s"], "s")


def write_report(o):
    L = ["# M4 contact-geometry migration: sphere-v0 → contact-v1 (generated by `python/tools/m4_contact_migration.py`)", "",
         "> " + o["disclaimer"], "",
         f"Historical rows re-evaluated under sphere-v0: {len(o['historical_and_rescored'])}; mismatches vs stored values: "
         f"**{o['historical_reproduction_mismatches']}**. Re-solve: seeds {o['seeds']}, {o['budget']} evaluations/start, runtime {o['runtime_s']} s"
         + (" · QUICK RUN" if o["quick"] else ""), "",
         "## 1–2. Historical (sphere-v0, unchanged) vs the same poses re-scored under contact-v1", "",
         "| condition | variant | finger | sphere-v0 best: pass (starts) | contact-v1: state | pass | permitted gap mm | patch gap mm (exact?) | sampled mm (approx) | alignment ° | failed v1 checks |",
         "|---|---|---|---|---|---|---:|---:|---:|---:|---|"]
    for r in o["historical_and_rescored"]:
        h, n = r["historical_sphere_v0"], r["rescored_contact_v1"]
        pg = "—" if n["patch_gap_mm"] is None else f"{n['patch_gap_mm']:.2f} ✓"
        L.append(f"| {r['condition']} | {r['variant']} | {r['finger']} | {'PASS' if h['passes'] else 'fail'} ({h['passing_starts']}/{h['n_starts']}) | "
                 f"{n['contact_state']} | {'PASS' if n['passes'] else 'fail'} | {n['permitted_bone_gap_mm']:.2f} | {pg} | "
                 f"{n['patch_gap_sampled_mm_APPROX']:.2f} | {n['patch_alignment_deg']:.0f} | {', '.join(n['failed_checks']) or '—'} |")
    hp = sum(r["historical_sphere_v0"]["passes"] for r in o["historical_and_rescored"])
    both = sum(r["historical_sphere_v0"]["passes"] and r["rescored_contact_v1"]["passes"] for r in o["historical_and_rescored"])
    L += ["", f"Of {hp} historical sphere-v0 passes, **{both}** also pass under contact-v1 without re-optimisation.", "",
          "## 3. Re-solved under contact-v1 (constrained solver, active geometry)", "",
          "| condition | variant | finger | feasible starts | best: state | gap mm | alignment ° | thumb MCP/IP ° | failed checks (violation) |",
          "|---|---|---|---|---|---:|---:|---|---|"]
    for cid, vv in o["resolved_contact_v1"].items():
        for v, ff in vv.items():
            for f, s in ff.items():
                b = s["best"]; m = b["metrics"]; ex = b["extension"]
                th = "/".join(f"{ex[j]['deg']:.0f}{'E' if ex[j]['extension'] else ''}{'⚠' if ex[j]['near_lower_bound'] else ''}" for j in ("thumb_mcp_flex", "thumb_ip_flex"))
                viol = ", ".join(f"{k} {val:.3g}" for k, val in b["violations"].items() if val > 1e-9) or "—"
                L.append(f"| {cid} | {v} | {f} | {s['feasible_starts']}/{s['n_starts']} | {m['contact_state']} | {m['permitted_bone_gap_mm']:.2f} | "
                         f"{m['patch_alignment_deg']:.0f} | {th} | {viol} |")
    L += ["", "E = thumb extension (< −0.5°); ⚠ = within 2° of the lower bound. Violations in natural units (m or rad).",
          "Sampled patch distances are APPROXIMATE (grid-sampled, unsigned upper bounds); pass/fail uses exact capsule quantities only."]
    (ROOT / "docs/reports/m4-contact-migration.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
