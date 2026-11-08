"""M7 held-out-PARTICIPANT comparison of thumb hinge and CMC structures on BHaM (R1).

  python tools/m7_bham_lopo.py --dump <scratch>/m7/dump [--participants B002,B003,...]
Reads the rotation sets written by `m5_bham_thumb.py --dump` (same frames as the per-participant study) and the M7 per-participant
results; writes web/samples/m7_bham_lopo.json.

For every held-out participant p, the population quantities come ONLY from the other participants (leave-one-participant-out).
All models see the same observations of p: its training trials (calibration budget) and are scored on its held-out trials and
its held-out task (RoM_Th_Opp_Base). Parameters fitted on p are counted explicitly.

Hinge models (MCP + IP relative rotations; every model also fits the 6 static offset parameters R0 on p's training trials):
  C          legacy structure, 1 axis parameter (common tilt, MCP ∥ IP, incl 0)                       -> 1 + 6 fitted on p
  Beff-pop   effective axes FIXED at the leave-p-out population centre (no axis calibration on p)       -> 0 + 6
  Beff-map   effective axes fitted with a Gaussian population prior (centre and spread from others)    -> 4 + 6 (regularised)
  Beff       effective axes fitted freely on p                                                         -> 4 + 6
  Eeff       Beff + MCP abduction DOF (extra per-frame DOF and 2 axis parameters)                      -> 6 + 6
CMC models (metacarpal-in-palm rotations; psi + R0 always fitted on p):
  K0         canonical, no coupling                                                                    -> 4
  K-pop      coupled with k FIXED at the leave-p-out population median (signed; chirality adjudicated) -> 4
  K          coupled, k fitted on p                                                                    -> 5
Beff-map weighting: the data term counts each training TRIAL as one independent observation (frames are autocorrelated), i.e.
residuals are scaled by sqrt(n_trials / n_frames); the prior term is (theta - mu) / sd_population.
"""
from __future__ import annotations
import argparse, json, math, sys, time
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from gesture_os.datasets import bham_thumb as T  # noqa: E402

D = math.degrees


def axis_params(u: np.ndarray, F: np.ndarray) -> tuple[float, float]:
    """(tilt, incl) of a unit axis in frame F (HingeModels/_axis convention), canonical representative with cos(tilt) > 0."""
    v = F.T @ (u / np.linalg.norm(u))
    if v[2] < 0:
        v = -v
    return float(math.atan2(v[0], v[2])), float(-math.asin(np.clip(v[1], -1, 1)))


def participant_axes(pid: str, F: np.ndarray, P: np.ndarray) -> dict:
    d = json.loads((ROOT / f"web/samples/bham_thumb_{pid}.json").read_text())
    b = d["models"]["Beff"]
    um, ui = P @ np.array(b["mcp_axis_palm"]), P @ np.array(b["ip_axis_palm"])
    tm, im = axis_params(um, F); ti, ii = axis_params(ui, F)
    return {"theta": np.array([tm, im, ti, ii]), "k": d["cmc"]["models"]["K"]["k"]}


class FixedAxes(T.HingeModels):
    """Beff with the four axis parameters fixed (population prior); only R0 offsets fitted."""
    def __init__(self, F, theta):
        super().__init__("Beff", F); self.theta = np.asarray(theta, float)

    def full(self, p):
        return np.concatenate([self.theta, p])

    def residuals(self, p, Rm, Ri):
        return super().residuals(self.full(p), Rm, Ri)

    def fit(self, Rm, Ri, **_):
        r = least_squares(self.residuals, np.zeros(6), args=(Rm, Ri), method="trf", max_nfev=300)
        return {"params": r.x, "n_params": 6}

    def evaluate(self, p, Rm, Ri):
        return super().evaluate(self.full(p), Rm, Ri)


class MapAxes(T.HingeModels):
    def __init__(self, F, mu, sd, data_scale):
        super().__init__("Beff", F); self.mu, self.sd, self.s = np.asarray(mu), np.maximum(np.asarray(sd), 1e-3), data_scale

    def fit(self, Rm, Ri, starts=1, **_):
        f = lambda p: np.concatenate([self.s * super(MapAxes, self).residuals(p, Rm, Ri), (p[:4] - self.mu) / self.sd])
        r = least_squares(f, np.concatenate([self.mu, np.zeros(6)]), method="trf", max_nfev=300)
        return {"params": r.x, "n_params": 10}


class CmcFixedK(T.CmcModels):
    def __init__(self, P, a0, k):
        super().__init__("K", P, a0); self.kfix = float(k)

    def residuals(self, p, R):
        return super().residuals(np.concatenate([p, [self.kfix]]), R)

    def fit(self, R, seed=0, starts=2):
        rng = np.random.default_rng(seed); best = None
        for s in range(starts):
            r = least_squares(self.residuals, np.array([rng.uniform(-math.pi, math.pi) if s else 0.0, 0, 0, 0]), args=(R,), method="trf", max_nfev=60, diff_step=1e-3)
            best = r if best is None or r.cost < best.cost else best
        return {"params": best.x, "n_params": 4}

    def evaluate(self, p, R):
        e = self.residuals(p, R)
        return {"rms_deg": float(np.degrees(np.sqrt(np.mean(e ** 2))))}


_CTX = None


def one(p):
    Z, AX, pids, no_cmc = _CTX
    t0 = time.time()
    z = Z[p]; others = [q for q in pids if q != p]
    th = np.array([AX[q]["theta"] for q in others])
    mu, sd = np.median(th, axis=0), np.std(th, axis=0, ddof=1)
    k_pop = float(np.median([AX[q]["k"] for q in others]))
    n_trials = 0.6 * 2 * 6                                    # ~60 % of 6 trials of two tasks (study split)
    scale = math.sqrt(n_trials / len(z["Rm_tr"]))
    res = {"participant": p, "population_theta_deg": np.degrees(mu).tolist(), "population_sd_deg": np.degrees(sd).tolist(), "k_pop": k_pop, "hinge": {}, "cmc": {}}
    models = {"C": T.HingeModels("C", z["F"]), "Beff-pop": FixedAxes(z["F"], mu), "Beff-map": MapAxes(z["F"], mu, sd, scale),
              "Beff": T.HingeModels("Beff", z["F"]), "Eeff": T.HingeModels("Eeff", z["F"])}
    n_fit = {"C": 7, "Beff-pop": 6, "Beff-map": 10, "Beff": 10, "Eeff": 12}
    for name, M in models.items():
        f = M.fit(z["Rm_tr"], z["Ri_tr"], starts=4) if name in ("C", "Beff", "Eeff") else M.fit(z["Rm_tr"], z["Ri_tr"])
        ev = lambda Rm, Ri: (FixedAxes.evaluate(M, f["params"], Rm, Ri) if isinstance(M, FixedAxes) else T.HingeModels.evaluate(M, f["params"], Rm, Ri))
        res["hinge"][name] = {"n_params_fitted_on_participant": n_fit[name], "train": ev(z["Rm_tr"], z["Ri_tr"]),
                              "heldout_trials": ev(z["Rm_te"], z["Ri_te"]), "heldout_task": ev(z["Rm_ho"], z["Ri_ho"])}
    if not no_cmc:
        for name, M in (("K0", T.CmcModels("K0", z["P"], z["mc_axis"])), ("K-pop", CmcFixedK(z["P"], z["mc_axis"], k_pop)), ("K", T.CmcModels("K", z["P"], z["mc_axis"]))):
            f = M.fit(z["Rc_tr"], starts=2, **({"k_starts": (-1.5, -0.5, 0.5, 1.5), "k_bound": 3.0} if name == "K" else {}))
            res["cmc"][name] = {"n_params_fitted_on_participant": {"K0": 4, "K-pop": 4, "K": 5}[name],
                                "heldout_trials": M.evaluate(f["params"], z["Rc_te"])["rms_deg"], "heldout_task": M.evaluate(f["params"], z["Rc_ho"])["rms_deg"],
                                **({"k": float(f["params"][-1])} if name == "K" else {})}
    print(p, {k: round(v["heldout_task"]["rms_deg"], 2) for k, v in res["hinge"].items()}, {k: round(v["heldout_task"], 2) for k, v in res["cmc"].items()}, f"{time.time() - t0:.0f}s", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dump", required=True); ap.add_argument("--participants"); ap.add_argument("--no-cmc", action="store_true"); ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    hs = json.loads((ROOT / "web/samples/m7_bham_handside.json").read_text())["participants"]
    pids = a.participants.split(",") if a.participants else sorted(p.stem for p in Path(a.dump).glob("B0*.npz"))
    pids = [p for p in pids if hs.get(p, {}).get("confidence") in ("high", "medium")]
    Z = {p: dict(np.load(Path(a.dump) / f"{p}.npz")) for p in pids}
    AX = {p: participant_axes(p, Z[p]["F"], Z[p]["P"]) for p in pids}
    global _CTX
    _CTX = (Z, AX, pids, a.no_cmc)
    import multiprocessing as mp
    with mp.get_context("fork").Pool(a.jobs) as pool:
        rows = pool.map(one, pids)
    summ = summary(rows)
    out = {"schema": "gesture-os/bham-lopo@1", "milestone": "M7", "evidence_level": "R1", "participants": pids, "rows": rows, "summary": summ,
           "design": __doc__.split("For every held-out participant", 1)[1].strip()}
    (ROOT / "web/samples/m7_bham_lopo.json").write_text(json.dumps(out, indent=1, default=float))


def boot_ci(x, n=4000, seed=0):
    x = np.asarray(x); rng = np.random.default_rng(seed)
    m = [np.mean(x[rng.integers(0, len(x), len(x))]) for _ in range(n)]
    return [float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def summary(rows):
    s = {"hinge": {}, "cmc": {}, "paired": {}}
    for fam in ("hinge", "cmc"):
        names = list(rows[0][fam]) if rows[0][fam] else []
        for n in names:
            for split in ("heldout_trials", "heldout_task"):
                v = [r[fam][n][split]["rms_deg"] if fam == "hinge" else r[fam][n][split] for r in rows]
                s[fam].setdefault(n, {})[split] = {"median": float(np.median(v)), "mean": float(np.mean(v)), "mean_ci95": boot_ci(v)}
            s[fam][n]["n_params_fitted_on_participant"] = rows[0][fam][n]["n_params_fitted_on_participant"]
    pairs = [("hinge", "C", "Beff-pop"), ("hinge", "Beff-pop", "Beff"), ("hinge", "Beff-map", "Beff"), ("hinge", "Beff", "Eeff"), ("hinge", "C", "Beff"),
             ("cmc", "K0", "K-pop"), ("cmc", "K-pop", "K"), ("cmc", "K0", "K")]
    for fam, a_, b_ in pairs:
        if not rows[0][fam]:
            continue
        for split in ("heldout_trials", "heldout_task"):
            g = lambda r, n: r[fam][n][split]["rms_deg"] if fam == "hinge" else r[fam][n][split]
            d = [g(r, a_) - g(r, b_) for r in rows]
            s["paired"][f"{a_} - {b_} ({split})"] = {"mean_deg": float(np.mean(d)), "ci95": boot_ci(d), "n_participants": len(d), "wins_second": int(sum(x > 0 for x in d))}
    return s


if __name__ == "__main__":
    main()
