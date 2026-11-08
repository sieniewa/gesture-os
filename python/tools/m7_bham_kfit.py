"""M7 robust CMC coupling refit (multi-start in k, |k| <= 3) for every BHaM participant, from the rotation sets dumped by
`m5_bham_thumb.py --dump` (identical frames to the study).

  python tools/m7_bham_kfit.py --dump <scratch>/m7/dump [--jobs 4]
Updates cmc.models.K / FreeK in web/samples/bham_thumb_<pid>.json (the default-solver results are kept under
cmc.models_default_solver) and writes web/samples/m7_bham_kfit.json.

WHY: the M5/M6 solver starts every run at k = 0.5 without bounds and can stop in an aliased large-|k| minimum (k ~ 3-7) whose
training cost is HIGHER than the k ~ -1 solution (e.g. B014: k 5.57, train 2.14° vs k -1.08, train 1.77°). The robust fit takes
the lowest training cost over starts (psi: 2) x (k0: -1.5, -0.5, 0.5, 1.5).
"""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.datasets import bham_thumb as T  # noqa: E402

K_STARTS, K_BOUND = (-1.5, -0.5, 0.5, 1.5), 3.0
DUMP = None


def one(pid):
    t0 = time.time()
    z = np.load(Path(DUMP) / f"{pid}.npz")
    out = {}
    for v in ("K", "FreeK"):
        M = T.CmcModels(v, z["P"], z["mc_axis"])
        f = M.fit(z["Rc_tr"], starts=2, k_starts=K_STARTS, k_bound=K_BOUND)
        out[v] = {"n_params": f["n_params"], "k": f["k"], "k_std_naive": f["k_std_naive"], "train_rms_deg": f["rms_deg"],
                  "test_trials": M.evaluate(f["params"], z["Rc_te"]), "test_task_Opp_Base": M.evaluate(f["params"], z["Rc_ho"]),
                  "jac_rank": f["jac_rank"], "jac_condition": f["jac_condition"], "flexion_axis_palm": (z["P"].T @ M.unpack(f["params"])[0]).tolist(),
                  "solver": f"M7 robust: starts 2 x k0 {K_STARTS}, |k| <= {K_BOUND}", "k_at_bound": bool(abs(abs(f["k"]) - K_BOUND) < 1e-3)}
    print(pid, {v: round(o["k"], 2) for v, o in out.items()}, f"{time.time() - t0:.0f}s", flush=True)
    return pid, out


def main():
    global DUMP
    ap = argparse.ArgumentParser(); ap.add_argument("--dump", required=True); ap.add_argument("--jobs", type=int, default=4); a = ap.parse_args()
    DUMP = a.dump
    pids = sorted(p.stem for p in Path(a.dump).glob("B0*.npz"))
    import multiprocessing as mp
    with mp.get_context("fork").Pool(a.jobs) as pool:
        res = dict(pool.map(one, pids))
    summ = {}
    for pid, out in res.items():
        f = ROOT / f"web/samples/bham_thumb_{pid}.json"
        d = json.loads(f.read_text())
        old = d["cmc"].get("models_default_solver") or {v: d["cmc"]["models"][v] for v in ("K", "FreeK")}
        d["cmc"]["models_default_solver"] = old
        d["cmc"]["models"].update(out)
        f.write_text(json.dumps(d, indent=1, default=float))
        summ[pid] = {v: {"k_default": old[v]["k"], "k_robust": out[v]["k"], "train_default": old[v]["train_rms_deg"], "train_robust": out[v]["train_rms_deg"],
                         "heldout_task_default": old[v]["test_task_Opp_Base"]["rms_deg"], "heldout_task_robust": out[v]["test_task_Opp_Base"]["rms_deg"]} for v in out}
    (ROOT / "web/samples/m7_bham_kfit.json").write_text(json.dumps({"schema": "gesture-os/bham-kfit@1", "milestone": "M7", "why": __doc__.split("WHY: ", 1)[1].strip(),
                                                                   "participants": summ}, indent=1, default=float))


if __name__ == "__main__":
    main()
