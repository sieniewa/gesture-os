"""M12 §5/§6: re-read the STORED M11b replay results against the revision-4 screening and provisional gates.

No new study, no new data and no re-optimization (directive M12 §7). Inputs are the committed M11b outputs:
  web/samples/m11b_release_latency.json   release latency, premature stops, calibration margins (GRABMyo spliced replay)
  web/samples/m11b_unknown_study.json     intended episode success, armed unknown intrusions, background potential actions

What it reports (evidence level R1 replay at best: spliced, wet electrodes, seated; NOT E1 evidence):
  release  every arm: deadline exceedances vs 100 ms (indicative: replay latency runs physical release -> detection, i.e.
           events 1 -> 3; A6 runs 3 -> 6 and is not measurable in shadow mode), premature stops per engaged minute with the
           Garwood upper bound against the PROVISIONAL levels 3 / 1 / 0.1, and the sessions the session-separability gate
           would run without continuous control (calibration margin <= 0 dB).
  unknown  every system: U1-style one-sided 95 % upper bound on accidental commands per ARMED unseen-category episode,
           intended episode success next to it (the trade-off), the hourly conversion of background potential actions
           against the governing 1 per 8 h (0.125/h).

    python tools/m12_stored_evaluation.py         # writes web/samples/m12_stored_evaluation.json + docs/reports/m12-stored-results-vs-r4.md
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from scipy.stats import beta  # noqa: E402

from gesture_os.sensing.gates import poisson_rate_ci  # noqa: E402

RELEASE = ROOT / "web/samples/m11b_release_latency.json"
UNKNOWN = ROOT / "web/samples/m11b_unknown_study.json"
PLAN = ROOT / "research/m12/e1_statistical_plan.json"
OUT_JSON = ROOT / "web/samples/m12_stored_evaluation.json"
OUT_MD = ROOT / "docs/reports/m12-stored-results-vs-r4.md"


def upper_one_sided(k: int, n: int, conf: float = 0.95) -> float:
    if n <= 0:
        return math.nan
    return 1.0 if k >= n else float(beta.ppf(conf, k + 1, n - k))


def release_rows(R: dict, levels: dict, deadline: float) -> list[dict]:
    rows = []
    for grp, gv in R["groups"].items():
        margins = gv.get("calibration_margin_db", {})
        for day, dv in gv.items():
            if day == "calibration_margin_db":
                continue
            m = margins.get(day, [])
            nonsep = sum(1 for x in m if x <= 0)
            for arm, a in dv.items():
                n = int(a["engaged_at_release"])
                over = int(round(a["share_over_100ms"] * n))
                ev, mins = int(a["premature_stops"]), float(a["engaged_minutes"])
                lo, hi = poisson_rate_ci(ev, mins)
                rows.append({"group": grp, "day": day, "arm": arm, "posthoc": arm.startswith("posthoc:"),
                             "releases": n, "missing_within_1s": int(a["missing_within_1s"]), "over_100ms": over,
                             "latency_p95_s": a["latency_p95_s"], "latency_max_s": a["latency_max_s"],
                             "strict_census_pass": over == 0 and int(a["missing_within_1s"]) == 0,
                             "premature_stops": ev, "engaged_minutes": mins, "rate_per_min": ev / mins, "rate_ci": [lo, hi],
                             "levels_met": {k: bool(hi <= v) for k, v in levels.items()},
                             "uses_detector": arm != "classifier_only" and "classifier_rw" not in arm,
                             "sessions": len(m), "sessions_not_separable": nonsep})
    return rows


def unknown_rows(U: dict, governing_per_h: float, target: float, a1_floor: float) -> list[dict]:
    rows = []
    for grp, gv in U["groups"].items():
        for key, e in gv["episodes"].items():
            day, system = key.split("|", 1)
            it = (e.get("intrusion_accidental_commands_per_100_armed") or {}).get("unseen:full")
            u1 = None
            if it:
                n = int(it["armed_episodes"])
                k_raw = it["accidental_commands_per_100_armed"] * n / 100.0
                k = min(int(round(k_raw)), n)
                u1 = {"armed_episodes": n, "accidental_commands": round(k_raw, 1), "k_capped_for_bound": k,
                      "per_episode": k_raw / n if n else None, "upper_one_sided_95": upper_one_sided(k, n),
                      "screening_pass": bool(n) and upper_one_sided(k, n) <= target}
            ph = e["background_potential_actions_per_h"]
            rows.append({"group": grp, "day": day, "system": system, "intended_episode_success": e["episode_success"],
                         "success_min_participant": e["success_min_participant"], "u1_unseen_full": u1,
                         "intended_success_floor_met": e["episode_success"] >= a1_floor,
                         "background_potential_actions_per_h": ph, "times_over_governing": ph / governing_per_h,
                         "wrong_command_episodes": e["wrong_command_episodes"],
                         "u1_creditable": bool(u1 and u1["screening_pass"] and e["episode_success"] >= a1_floor)})
    return rows


def analyse() -> dict:
    plan = json.loads(PLAN.read_text())
    G = plan["gates"]
    R, U = json.loads(RELEASE.read_text()), json.loads(UNKNOWN.read_text())
    levels, deadline = G["PS1-premature-stops"]["levels"], G["A6-safe-stop"]["target"]
    rel = release_rows(R, levels, deadline)
    unk = unknown_rows(U, G["U1-unknown-screening"]["governing_requirement_per_hour"], G["U1-unknown-screening"]["target"], 0.95)
    best_rate = min(rel, key=lambda r: r["rate_ci"][1])
    u1_rows = [r for r in unk if r["u1_unseen_full"]]
    best_u1 = min(u1_rows, key=lambda r: r["u1_unseen_full"]["upper_one_sided_95"])
    best_bg = min(unk, key=lambda r: r["background_potential_actions_per_h"])
    sep = {(r["group"], r["day"]): (r["sessions_not_separable"], r["sessions"]) for r in rel}
    summary = {
        "release_any_strict_census_pass": any(r["strict_census_pass"] for r in rel),
        "release_any_premature_level_met": any(any(r["levels_met"].values()) for r in rel),
        "release_lowest_premature_upper_per_min": {k: best_rate[k] for k in ("group", "day", "arm", "rate_per_min", "rate_ci")},
        "sessions_without_continuous_control_under_separability_gate": {f"{g}|{d}": f"{a}/{b}" for (g, d), (a, b) in sep.items()},
        "unknown_any_u1_screening_pass": any(r["u1_unseen_full"]["screening_pass"] for r in u1_rows),
        "unknown_any_intended_success_ge_95": any(r["intended_success_floor_met"] for r in unk),
        "unknown_lowest_u1_upper": {"group": best_u1["group"], "day": best_u1["day"], "system": best_u1["system"],
                                    "upper": best_u1["u1_unseen_full"]["upper_one_sided_95"],
                                    "intended_episode_success": best_u1["intended_episode_success"]},
        "unknown_lowest_background_per_h": {"group": best_bg["group"], "day": best_bg["day"], "system": best_bg["system"],
                                            "per_h": best_bg["background_potential_actions_per_h"],
                                            "times_over_governing": best_bg["times_over_governing"],
                                            "intended_episode_success": best_bg["intended_episode_success"]},
    }
    rw = [r["latency_p95_s"] for r in rel if "classifier_rw" in r["arm"]]
    summary["posthoc_rw_p95_range_s"] = [min(rw), max(rw)]
    summary["premature_rate_range_per_min"] = [min(r["rate_per_min"] for r in rel), max(r["rate_per_min"] for r in rel)]
    keep = ("A+post0.9 (M11 leading)", "A+BC:knn+release (combined D1)", "A+BC:knn+gesture (combined D2)")
    summary["tradeoff_heldout_same_day"] = [
        {"system": r["system"], "intended_episode_success": r["intended_episode_success"],
         "background_potential_actions_per_h": r["background_potential_actions_per_h"],
         "accidental_per_armed_episode": r["u1_unseen_full"]["per_episode"]}
        for k in keep for r in unk if r["group"] == "heldout_P11-20" and r["day"] == "same_day" and r["system"] == k]
    return {"schema": "gesture-os/m12-stored-evaluation@1",
            "evidence": "re-reading of stored M11b GRABMyo replay outputs (spliced, wet electrodes, seated); NOT E1 evidence; no new study",
            "inputs": {"release": str(RELEASE.relative_to(ROOT)), "unknown": str(UNKNOWN.relative_to(ROOT)),
                       "release_schema": R["schema"], "unknown_schema": U["schema"], "plan_revision": plan["revision"]},
            "caveats": [
                "replay release latency runs physical release -> software detection (events 1 -> 3); A6 runs detection -> receiver-confirmed stop (3 -> 6), which is not measurable in shadow mode, so the 100 ms comparison is indicative only",
                "accidental commands are stored as a rate per 100 armed episodes and may exceed one per episode; the count is capped at the episode count for the bound",
                "episodes pool three unseen-category folds and ten participants; independence is assumed, not shown",
                "intended-action completion during holds was not recorded in M11b; PS1 is reported without it",
                "posthoc arms were defined after seeing development results (M11b) and carry no selection weight"],
            "release": rel, "unknown": unk, "summary": summary}


def report(out: dict) -> str:
    S = out["summary"]
    L = ["# M12: stored M11b replay results against the revision-4 screening and provisional gates", "",
         "**Evidence:** re-reading of committed M11b outputs (GRABMyo v1.1.0 spliced replay, wet electrodes, seated). "
         "This is not E1 evidence, no new study was run, and nothing was re-optimized (directive M12 §7). "
         "Tool: `python/tools/m12_stored_evaluation.py`; JSON: `web/samples/m12_stored_evaluation.json`.", "",
         "## Caveats", ""] + [f"- {c}" for c in out["caveats"]] + ["",
         "## 1. Release: strict 100 ms census and premature stops (PS1 levels 3 / 1 / 0.1 per engaged minute)", "",
         "| group | day | arm | releases | > 100 ms | strict census | premature / min | 95 % CI | levels met | not separable |",
         "|---|---|---|---:|---:|---|---:|---|---|---|"]
    for r in out["release"]:
        met = ", ".join(k for k, v in r["levels_met"].items() if v) or "none"
        L.append(f"| {r['group']} | {r['day']} | {r['arm']} | {r['releases']} | {r['over_100ms']} | "
                 f"{'pass' if r['strict_census_pass'] else 'FAIL'} | {r['rate_per_min']:.1f} | {r['rate_ci'][0]:.1f}–{r['rate_ci'][1]:.1f} | "
                 f"{met} | {r['sessions_not_separable']}/{r['sessions']} |")
    b = S["release_lowest_premature_upper_per_min"]
    yn = lambda ok, a, b: a if ok else b  # noqa: E731
    L += ["", "- Strict census: " + yn(S["release_any_strict_census_pass"], "at least one arm passes.",
                                       "**no arm passes**; every arm has releases over 100 ms."),
          "- Premature stops: " + yn(S["release_any_premature_level_met"], "at least one arm meets a level.",
                                     "**no arm meets any level**, not even the early diagnostic 3/min.")
          + f" The lowest upper bound is {b['rate_ci'][1]:.1f}/min ({b['group']}, {b['day']}, {b['arm']}).",
          "- Under the session-separability gate, sessions with a calibration margin ≤ 0 dB run without continuous control: "
          + "; ".join(f"{k} {v}" for k, v in S["sessions_without_continuous_control_under_separability_gate"].items()) + ".",
          "- Fewer false stops came only from longer classifier release windows (posthoc rw2/rw3), which made release slower "
          f"(p95 {S['posthoc_rw_p95_range_s'][0]:.2f}–{S['posthoc_rw_p95_range_s'][1]:.2f} s). The directive forbids that trade, "
          "so those arms are not candidates.", "",
          "## 2. Unknown gestures: screening bound vs intended success (U1 ≤ 1 %, one-sided 95 %)", "",
          "| group | day | system | intended success | min participant | armed unseen episodes | accidental / episode | U1 upper | background potential / h | × 1-per-8-h |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in out["unknown"]:
        u = r["u1_unseen_full"]
        us = (f"{u['armed_episodes']} | {u['per_episode']:.2f} | {u['upper_one_sided_95']:.3f}" if u else "– | – | –")
        L.append(f"| {r['group']} | {r['day']} | {r['system']} | {r['intended_episode_success']:.2f} | {r['success_min_participant']:.2f} | "
                 f"{us} | {r['background_potential_actions_per_h']:.1f} | {r['times_over_governing']:.0f} |")
    bu, bb = S["unknown_lowest_u1_upper"], S["unknown_lowest_background_per_h"]
    L += ["", "- U1 screening: " + yn(S["unknown_any_u1_screening_pass"], "at least one system passes the bound.",
                                      "**no system passes**.")
          + f" The lowest upper bound is {bu['upper']:.2f} ({bu['system']}, {bu['group']}, {bu['day']}), and that system's "
          f"intended success is {bu['intended_episode_success']:.2f}: the lowest false-command rate comes with collapsed intended success.",
          "- Intended success: " + yn(S["unknown_any_intended_success_ge_95"], "at least one system reaches 95 %.",
                                      "**no system reaches 95 %**, so U1 cannot be credited for any system even if its bound were met."),
          f"- The fewest background potential actions per hour (point estimate) are {bb['per_h']:.2f}/h ({bb['system']}, "
          f"{bb['group']}, {bb['day']}), with intended success {bb['intended_episode_success']:.2f}. The background exposure hours "
          "were not stored in M11b, so no upper bound can be given. Bounding a zero below 0.125/h would need >= 29.5 h of "
          "background (two-sided 95 % Garwood).",
          "- Trade-off, held-out participants, same day (intended success / background potential actions per h / accidental "
          "commands per armed unseen episode):"]
    for r in S["tradeoff_heldout_same_day"]:
        L.append(f"  - {r['system']}: {r['intended_episode_success']:.2f} / {r['background_potential_actions_per_h']:.1f} / "
                 f"{r['accidental_per_armed_episode']:.2f}")
    L += ["- Each confirmation step lowers false commands and costs intended success. None comes near the governing rate, "
          "and none keeps intended success near 95 %. Optimizing further for low false commands alone would collapse intended "
          "success, which the directive forbids. Unknown-gesture handling stays **NO-GO** and default-deny is retained.", ""]
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args(argv)
    out = analyse()
    OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    OUT_MD.write_text(report(out))
    S = out["summary"]
    print(json.dumps({k: S[k] for k in ("release_any_strict_census_pass", "release_any_premature_level_met",
                                         "unknown_any_u1_screening_pass", "unknown_any_intended_success_ge_95")}))


if __name__ == "__main__":
    main()
