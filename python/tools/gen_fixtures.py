"""Generate parity fixtures + synthetic sample data from the Python reference.

  python tools/gen_fixtures.py          # write files
  python tools/gen_fixtures.py --check  # fail if files are stale (used by tests/CI)

Outputs:
  spec/fixtures/parity_cases.json      FK landmarks + frames for representative configs
  spec/fixtures/metrics_cases.json     metric values for a synthetic comparison
  web/samples/synthetic_preset_tour.json   pose-comparison sample (SYNTHETIC)
"""
from __future__ import annotations
import json, math, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "python" / "tools"))
from gesture_os import HandModel, synthetic, metrics  # noqa: E402
from gesture_os.spec import load_spec  # noqa: E402
from gesture_os.opposition import evaluate_pinch  # noqa: E402
from gesture_os.schema import comparison_to_json  # noqa: E402


def r(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 12)


def cases(model: HandModel):
    names = model.joint_names
    lim = model.spec.visualization_bounds
    rng = np.random.default_rng(1234)
    out = []
    for p in model.spec.presets:
        for hand in ("right", "left"):
            out.append({"id": f"preset:{p}:{hand}", "q": model.preset(p), "handedness": hand, "wrist_enabled": False})
    for j in names:  # each joint at both limits, one at a time
        for side, k in (("lower", 0), ("upper", 1)):
            q = {n: 0.0 for n in names}
            q[j] = lim[j][k]
            out.append({"id": f"limit:{j}:{side}", "q": q, "handedness": "right", "wrist_enabled": j.startswith("wrist")})
    for i in range(12):
        q = {n: float(rng.uniform(*lim[n])) for n in names}
        hand = "left" if i % 2 else "right"
        cal = {"scale": float(rng.uniform(0.85, 1.15))}
        root = {"position": rng.uniform(-0.2, 0.2, 3).tolist(),
                "quaternion_wxyz": rng.normal(size=4).tolist()} if i % 3 == 0 else None
        ring = {"chain": ["thumb", "index", "middle", "ring", "pinky"][i % 5], "link": i % 3,
                "offset_fraction": float(rng.uniform(0.2, 0.8))} if i % 4 != 3 else None
        out.append({"id": f"random:{i}", "q": q, "handedness": hand, "wrist_enabled": i % 2 == 0,
                    "calibration": cal, "root": root, "ring_mount": ring})
    q = model.preset("fist"); q["index_pip_flex"] = None; q["thumb_cmc_abd"] = None
    out.append({"id": "missing:index_pip+thumb_cmc_abd", "q": q, "handedness": "right", "wrist_enabled": False})
    q = model.preset("open"); q["wrist_flex"] = None
    out.append({"id": "missing:wrist_flex", "q": q, "handedness": "right", "wrist_enabled": True})
    cal = {"scale": 1.0, "segment_lengths": {"middle": [0.05, 0.03, 0.025]}}
    out.append({"id": "ring:hypothetical:ring_finger", "q": model.preset("fist"), "handedness": "left", "wrist_enabled": False,
                "ring_mount": {"chain": "ring", "link": 0, "offset_fraction": 0.4}})
    out.append({"id": "calibration:segment_override", "q": model.preset("point"), "handedness": "right",
                "wrist_enabled": False, "calibration": cal})
    for c in out:
        res = model.forward(c["q"], c["handedness"], c["wrist_enabled"], c.get("calibration"), c.get("root"), c.get("ring_mount"))
        c["q"] = {k: r(v) for k, v in c["q"].items()}
        c["expected"] = {
            "landmarks": [[r(v) for v in row] if ok else None for row, ok in zip(res.landmarks, res.valid)],
            "frames": {k: {"R": [[r(v) for v in row] for row in R], "p": [r(v) for v in p]} for k, (R, p) in sorted(res.frames.items())},
        }
    return out


def variant_cases():
    """FK parity cases for every experimental variant overlay in spec/variants/."""
    out = []
    for vp in sorted((ROOT / "spec/variants").glob("*.json")):
        vid = vp.stem
        m = HandModel(load_spec(variant=vid))
        lim = m.spec.visualization_bounds
        rng = np.random.default_rng(99)
        qs = [("neutral", m.preset("neutral"))]
        for i in range(6):
            qs.append((f"random:{i}", {n: float(rng.uniform(*lim[n])) for n in m.joint_names}))
        for name, q in qs:
            hand = "left" if name.endswith(("1", "3", "5")) else "right"
            res = m.forward(q, hand, False)
            out.append({"id": f"variant:{vid}:{name}", "variant": vid, "q": {k: r(v) for k, v in q.items()}, "handedness": hand,
                        "wrist_enabled": False,
                        "expected": {"landmarks": [[r(v) for v in row] if ok else None for row, ok in zip(res.landmarks, res.valid)]}})
    return out


def opposition_cases():
    """Pinch-metric parity cases (revision 3): pinch types x relaxation x bounds on presets and solved study poses."""
    from gesture_os.opposition import solver_bounds, base_pose
    out = []
    mA = HandModel()
    pinch = mA.preset("pinch")
    for p in ("pinch", "neutral", "open"):
        for f in ("index", "pinky"):
            out.append({"variant": None, "finger": f, "q": mA.preset(p), "id": f"preset:{p}:{f}:pulp", "pinch_type": "pulp"})
    out.append({"variant": None, "finger": "index", "q": pinch, "id": "preset:pinch:index:tip", "pinch_type": "tip"})
    out.append({"variant": None, "finger": "index", "q": pinch, "id": "preset:pinch:index:lateral", "pinch_type": "lateral"})
    out.append({"variant": None, "finger": "middle", "q": {**base_pose(mA, "middle", "R1"), **{k: pinch[k] for k in pinch if k.startswith("thumb")}},
                "id": "R1:middle", "pinch_type": "pulp", "relax": "R1"})
    out.append({"variant": None, "finger": "ring", "q": {**base_pose(mA, "ring", "R2"), "index_pip_flex": 0.9, "pinky_dip_flex": 0.6},
                "id": "R2:ring", "pinch_type": "pulp", "relax": "R2"})
    out.append({"variant": None, "finger": "index", "q": dict(pinch, thumb_ip_flex=-0.3, thumb_mcp_flex=-0.1), "id": "exploration-bounds",
                "pinch_type": "pulp", "bounds": ["exploration", None]})
    out.append({"variant": None, "finger": "index", "q": dict(pinch, thumb_ip_flex=-0.5), "id": "lower-35",
                "pinch_type": "pulp", "bounds": ["visualization", -35]})
    out.append({"variant": "Ec", "finger": "middle", "q": {**HandModel(load_spec(variant="Ec")).preset("pinch")}, "id": "Ec:pad0.8:lower[-15,-20]",
                "pinch_type": "pulp", "bounds": ["visualization", [-15, -20]], "pad_scale": 0.8})
    out.append({"variant": "Bc", "finger": "index", "q": dict(pinch), "id": "Bc:tip-thresholds", "pinch_type": "tip"})
    for fname in ("opposition_study.json", "m3a_study.json"):
        study = ROOT / "web/samples" / fname
        if study.exists():
            st = json.loads(study.read_text())
            for row in st.get("cases_for_parity", []):
                out.append({"variant": row["variant"], "finger": row["finger"], "q": row["q"], "id": f"study:{row['id']}",
                            "pinch_type": row["pinch_type"], "relax": row["relax"], "bounds": row["bounds"],
                            "pad_scale": row.get("pad_scale", 1.0)})
    for c in out:
        m = HandModel(load_spec(variant=c["variant"])) if c["variant"] else mA
        c["q"] = {k: r(v) for k, v in c["q"].items()}          # round FIRST so both sides evaluate identical inputs
        c.setdefault("relax", "R0"); c.setdefault("bounds", ["visualization", None])
        b = solver_bounds(m, c["bounds"][0], c["bounds"][1])
        c.setdefault("pad_scale", 1.0)
        c["expected"] = evaluate_pinch(m, c["q"], c["finger"], pinch_type=c["pinch_type"], bounds=b, relax=c["relax"], pad_scale=c["pad_scale"], geometry="sphere-v0")
    return out


def contact_cases():
    """Contact-surface parity cases: M3a study solutions (pulp/tip/lateral, Bc/Ec) and canonical presets, both hands."""
    from gesture_os.contact import evaluate_contact
    out = []
    mA = HandModel()
    for p in ("pinch", "neutral", "fist"):
        for hand in ("right", "left"):
            out.append({"variant": None, "q": mA.preset(p), "finger": "index", "pinch_type": "pulp", "handedness": hand, "id": f"preset:{p}:{hand}"})
    out.append({"variant": None, "q": mA.preset("pinch"), "finger": "index", "pinch_type": "lateral", "handedness": "right", "id": "preset:pinch:lateral"})
    study = ROOT / "web/samples/m3a_study.json"
    if study.exists():
        st = json.loads(study.read_text())["results"]["constrained"]
        for cid, pt in (("baseline", "pulp"), ("ext_stress", "pulp"), ("type_tip", "tip"), ("type_lateral", "lateral")):
            for v in ("Bc", "Ec"):
                for f, res in st.get(cid, {}).get(v, {}).items():
                    hand = "left" if f in ("middle", "pinky") else "right"
                    out.append({"variant": v, "q": res["best"]["q"], "finger": f, "pinch_type": pt, "handedness": hand, "id": f"m3a:{cid}:{v}:{f}"})
    for c in out:
        m = HandModel(load_spec(variant=c["variant"])) if c["variant"] else mA
        c["q"] = {k: r(v) for k, v in c["q"].items()}
        c["expected"] = evaluate_contact(m, c["q"], c["finger"], c["pinch_type"], c["handedness"])
    return out


def opposition_contact_cases():
    """contact-v1 (ACTIVE opposition geometry) parity cases: presets and M3a solutions re-evaluated, all pinch types."""
    from gesture_os.opposition_contact import evaluate_pinch_v1
    from gesture_os.opposition import solver_bounds
    out = []
    mA = HandModel()
    for p in ("pinch", "neutral", "fist", "open"):
        for f in ("index", "ring"):
            out.append({"variant": None, "q": mA.preset(p), "finger": f, "pinch_type": "pulp", "id": f"preset:{p}:{f}"})
    out.append({"variant": None, "q": mA.preset("pinch"), "finger": "index", "pinch_type": "tip", "id": "preset:pinch:tip"})
    out.append({"variant": None, "q": mA.preset("pinch"), "finger": "index", "pinch_type": "lateral", "id": "preset:pinch:lateral"})
    out.append({"variant": None, "q": {**mA.preset("pinch"), "index_pip_flex": 0.9, "pinky_dip_flex": 0.6}, "finger": "ring",
                "pinch_type": "pulp", "relax": "R2", "id": "R2:ring"})
    study = ROOT / "web/samples/m3a_study.json"
    if study.exists():
        st = json.loads(study.read_text())["results"]["constrained"]
        for cid, pt in (("baseline", "pulp"), ("ext_stress", "pulp"), ("type_tip", "tip"), ("type_lateral", "lateral")):
            for v in ("Bc", "Ec"):
                for f, res in st.get(cid, {}).get(v, {}).items():
                    out.append({"variant": v, "q": res["best"]["q"], "finger": f, "pinch_type": pt, "id": f"m3a:{cid}:{v}:{f}",
                                "bounds": ["visualization", [-30, -30] if cid == "ext_stress" else None]})
    # revision-5 reproduction cases (historical angular check contact-v1/patch-centre-offset@1)
    base_ids = ("preset:pinch:index", "preset:pinch:tip", "preset:pinch:lateral")
    out += [dict(c, id=c["id"] + ":rev5", checks={"alignment_check": {"metric": "contact-v1/patch-centre-offset@1"}})
            for c in out if c["id"] in base_ids]
    out += [dict(c, id=c["id"] + ":rev6", checks={"alignment_check": {"metric": "contact-v1/normal-opposition@1"}})
            for c in out if c["id"] in base_ids]
    for c in out:
        m = HandModel(load_spec(variant=c["variant"])) if c["variant"] else mA
        c["q"] = {k: r(v) for k, v in c["q"].items()}
        c.setdefault("relax", "R0"); c.setdefault("bounds", ["visualization", None]); c.setdefault("checks", None)
        c["expected"] = evaluate_pinch_v1(m, c["q"], c["finger"], c["pinch_type"], solver_bounds(m, *c["bounds"]), c["relax"], c["checks"])
    return out


def _jsonable(o):
    import numpy as _np
    if isinstance(o, _np.ndarray):
        return o.tolist()
    if isinstance(o, (_np.floating, _np.integer, _np.bool_)):
        return o.item()
    raise TypeError(type(o))


def build(model: HandModel) -> dict[Path, str]:
    files = {}
    pc = {"schema": "gesture-os/parity-fixtures@1", "model_version": model.spec.raw["model_version"],
          "tolerance_m": 1e-9, "cases": cases(model)}
    files[ROOT / "spec/fixtures/parity_cases.json"] = json.dumps(pc, indent=0)

    files[ROOT / "spec/fixtures/variant_parity_cases.json"] = json.dumps(
        {"schema": "gesture-os/variant-parity-fixtures@1", "tolerance_m": 1e-9, "cases": variant_cases()}, indent=0)
    files[ROOT / "spec/fixtures/opposition_contact_cases.json"] = json.dumps(
        {"schema": "gesture-os/opposition-contact-fixtures@1", "geometry": "contact-v1", "cases": opposition_contact_cases()},
        indent=0, default=_jsonable)
    files[ROOT / "spec/fixtures/contact_cases.json"] = json.dumps(
        {"schema": "gesture-os/contact-fixtures@1", "cases": contact_cases()}, indent=0)
    files[ROOT / "spec/fixtures/opposition_cases.json"] = json.dumps(
        {"schema": "gesture-os/opposition-fixtures@1", "cases": opposition_cases()}, indent=0)

    ref = synthetic.preset_tour(model)
    ref.provenance.created = "fixture"
    pred = synthetic.noisy_prediction(model, ref)
    pred.provenance.created = "fixture"
    cmp = comparison_to_json(ref, pred, label="Synthetic preset tour — reference vs. artificial noisy estimate")
    files[ROOT / "web/samples/synthetic_preset_tour.json"] = json.dumps(cmp, indent=0)
    ev = metrics.evaluate_sequences(model, ref, pred)
    files[ROOT / "spec/fixtures/metrics_cases.json"] = json.dumps(
        {"schema": "gesture-os/metrics-fixtures@1", "input": "web/samples/synthetic_preset_tour.json",
         "tolerance": 1e-9, "metric_versions": ev["metric_versions"], "aggregate": ev["aggregate"], "v1": ev["v1"],
         "per_frame": ev["per_frame"]}, indent=0)
    return files


def main():
    files = build(HandModel())
    check = "--check" in sys.argv
    stale = []
    for p, txt in files.items():
        if check:
            from fixture_compare import same_json_text
            problems = ["missing"] if not p.exists() else same_json_text(p.read_text(), txt)
            if problems:
                stale.append(f"{p.relative_to(ROOT)}: {problems}")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt)
            print("wrote", p.relative_to(ROOT), f"{len(txt)//1024} KiB")
    if stale:
        print("STALE fixtures (run python tools/gen_fixtures.py):", *stale, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()
