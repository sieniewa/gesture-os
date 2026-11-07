"""IK / parameter-identification fitting of the hand model to EXTERNAL reference observations (M3b).

The objective prioritises independent observations (3D landmarks; optional contact annotations). It never uses the
opposition score or its thresholds. Loss terms are kept separate and reported separately:
  landmark  : (model - observed) / sigma_landmark            for every valid observed landmark
  contact   : capsule gap of the permitted patch pair / sigma_contact, for frames with a contact annotation
  prior     : joints toward 0 (sigma_joint_prior); geometry toward defaults (scale, offsets, alpha/beta/gamma, coupling)
  limits    : soft hinge outside the visualization bounds (not anatomical ROM)
  temporal  : (q_t - q_{t-1}) / sigma_temporal               when frames form a sequence
Unknowns: per-frame joints (moving DOFs of the variant), optional per-frame root pose (rotation vector + translation),
participant geometry (per-chain length scale, per-chain base offset) and, for Bc/Ec, the CMC parameters
alpha, beta, gamma and k_flex. Uncertainty: Gauss-Newton covariance from the Jacobian at the solution (pseudo-inverse);
a parameter is flagged NON-IDENTIFIABLE when its standard deviation exceeds its stated tolerance or it lies along a
near-null direction of J. Multi-start: the spread of converged solutions is reported as well.
"""
from __future__ import annotations
import copy
import math
from dataclasses import dataclass, field
import numpy as np

from .kinematics import HandModel
from .spec import load_spec, HandSpec
from .thumb_variants import build_overlay

CHAINS = ["thumb", "index", "middle", "ring", "pinky"]
DEFAULT_CMC = {"alpha": math.radians(40), "beta": math.radians(60), "gamma": math.radians(60), "k_flex": 1.0}
# Effective-axis variants (M4, gesture_os/effective_axes.py): "Bc_eff" (4 thumb DOFs), "Ec_eff" (+ experimental x00).
# Defaults = the exact image of DEFAULT_CMC (Ec coupling k = 1.0 only for Ec_eff, as in the legacy Ec).
EFF_PARAMS = ("cmc_abd_zero", "axial_k", "mcp_tilt", "mcp_incl", "ip_tilt", "ip_incl", "mcp_abd_tilt")
LEGACY_CMC_PARAMS = ("alpha", "beta", "gamma", "k_flex")


def default_geometry(variant: str) -> dict:
    if variant.endswith("_eff"):
        from .effective_axes import EffectiveThumbAxes
        from dataclasses import asdict
        d = DEFAULT_CMC
        e = asdict(EffectiveThumbAxes.from_legacy(d["alpha"], d["beta"], d["gamma"], d["k_flex"] if variant == "Ec_eff" else 0.0))
        return {k: e[k] for k in EFF_PARAMS}
    return dict(DEFAULT_CMC)


@dataclass
class FitConfig:
    variant: str = "A"                       # A (canonical), Bc, Ec (legacy alpha/beta/gamma), Bc_eff, Ec_eff (effective axes)
    fit_lengths: bool = False                # per-chain length scale
    fit_bases: bool = False                  # per-chain base-position offset (m)
    fit_cmc: tuple = ()                      # Bc/Ec: subset of ("alpha","beta","gamma","k_flex"); *_eff: subset of EFF_PARAMS
    estimate_root: bool = False              # per-frame rotation vector + translation
    sigma_landmark_m: float = 0.002
    sigma_contact_m: float = 0.002
    sigma_joint_prior_rad: float = math.radians(90)
    sigma_scale: float = 0.15
    sigma_offset_m: float = 0.010
    sigma_cmc_rad: float = math.radians(45)
    sigma_k: float = 1.0
    sigma_temporal_rad: float | None = None
    limit_weight: float = 10.0
    tolerances: dict = field(default_factory=lambda: {"joint_rad": math.radians(5), "scale": 0.02, "offset_m": 0.002,
                                                        "cmc_rad": math.radians(5), "k": 0.1, "root_rad": math.radians(2), "root_m": 0.002})


class Fitter:
    def __init__(self, cfg: FitConfig, n_frames: int, handedness: str = "right", cmc_defaults: dict | None = None):
        self.cfg, self.F, self.hand = cfg, n_frames, handedness
        if cfg.fit_cmc and cfg.variant not in ("Bc", "Ec", "Bc_eff", "Ec_eff"):
            raise ValueError("thumb geometry parameters exist only for Bc / Ec / Bc_eff / Ec_eff")
        allowed = EFF_PARAMS if cfg.variant.endswith("_eff") else LEGACY_CMC_PARAMS
        bad = [p for p in cfg.fit_cmc if p not in allowed]
        if bad:
            raise ValueError(f"{bad} are not parameters of variant {cfg.variant} (allowed {allowed})")
        if cfg.variant == "Bc_eff" and "mcp_abd_tilt" in cfg.fit_cmc:
            raise ValueError("mcp_abd_tilt needs the experimental x00 joint (Ec_eff)")
        self.cmc0 = {**default_geometry(cfg.variant), **(cmc_defaults or {})}
        self.base_model = self._model(self.cmc0, np.ones(5), np.zeros((5, 3)))
        self.joints = [j for j in self.base_model.joint_names if not j.startswith("wrist")]
        self.J = len(self.joints)
        self.vb = self.base_model.spec.visualization_bounds
        names = [f"f{f}:{j}" for f in range(self.F) for j in self.joints]
        if cfg.estimate_root:
            names += [f"f{f}:root_{k}" for f in range(self.F) for k in ("rx", "ry", "rz", "tx", "ty", "tz")]
        self.n_frame_params = len(names)
        if cfg.fit_lengths:
            names += [f"scale:{c}" for c in CHAINS]
        if cfg.fit_bases:
            names += [f"offset:{c}:{a}" for c in CHAINS for a in "xyz"]
        names += [f"cmc:{p}" for p in cfg.fit_cmc]
        self.names = names
        self._cache = {}

    # ---------------------------------------------------------------- model construction (geometry + CMC params)
    def _model(self, cmc: dict, scales, offsets) -> HandModel:
        v = self.cfg.variant
        if v == "A":
            raw = copy.deepcopy(load_spec().raw)
        elif v.endswith("_eff"):
            from .effective_axes import EffectiveThumbAxes, build_effective_overlay
            ov = build_effective_overlay(v, EffectiveThumbAxes(**{k: float(cmc[k]) for k in EFF_PARAMS}), mcp_abd=(v == "Ec_eff"))
            raw = copy.deepcopy(load_spec(variant=ov).raw)
        else:
            ov = build_overlay(v, cmc["alpha"], cmc["beta"], cmc["gamma"], mcp_abd=(v == "Ec"), k_flex=cmc["k_flex"] if v == "Ec" else 0.0)
            raw = copy.deepcopy(load_spec(variant=ov).raw)
        for ch, s, o in zip(raw["chains"], scales, offsets):
            for lk in ch["links"]:
                lk["length"] = lk["length"] * float(s)
            ch["base_position"] = [a + float(b) for a, b in zip(ch["base_position"], o)]
        return HandModel(HandSpec(raw))

    def unpack(self, x):
        k = self.F * self.J
        q = x[:k].reshape(self.F, self.J)
        root = None
        i = k
        if self.cfg.estimate_root:
            root = x[i:i + 6 * self.F].reshape(self.F, 6); i += 6 * self.F
        scales = np.ones(5); offsets = np.zeros((5, 3)); cmc = dict(self.cmc0)
        if self.cfg.fit_lengths:
            scales = x[i:i + 5]; i += 5
        if self.cfg.fit_bases:
            offsets = x[i:i + 15].reshape(5, 3); i += 15
        for p in self.cfg.fit_cmc:
            cmc[p] = x[i]; i += 1
        return q, root, scales, offsets, cmc

    def model_for(self, x) -> HandModel:
        _, _, scales, offsets, cmc = self.unpack(x)
        key = (tuple(np.round(scales, 15)), tuple(np.round(offsets.ravel(), 15)), tuple(round(cmc[p], 15) for p in sorted(cmc)))
        if key not in self._cache:
            if len(self._cache) > 64:
                self._cache.clear()
            self._cache[key] = self._model(cmc, scales, offsets)
        return self._cache[key]

    def predict(self, x) -> np.ndarray:
        from scipy.spatial.transform import Rotation
        q, root, *_ = self.unpack(x)
        m = self.model_for(x)
        base = m.preset("neutral")
        out = np.empty((self.F, 21, 3))
        for f in range(self.F):
            L = m.forward({**base, **dict(zip(self.joints, q[f]))}, self.hand).landmarks
            if root is not None:
                L = Rotation.from_rotvec(root[f, :3]).apply(L) + root[f, 3:]
            out[f] = L
        return out

    # ---------------------------------------------------------------- residual blocks
    def residuals(self, x, obs, contacts=None, return_blocks=False):
        c = self.cfg
        q, root, scales, offsets, cmc = self.unpack(x)
        P = self.predict(x)
        mask = np.isfinite(obs).all(axis=2)
        r_lm = ((P - np.nan_to_num(obs)) / c.sigma_landmark_m)[mask].ravel()
        r_ct = []
        if contacts:
            from .contact import evaluate_contact
            m = self.model_for(x)
            base = m.preset("neutral")
            for f, (ptype, finger) in contacts.items():
                res = evaluate_contact(m, {**base, **dict(zip(self.joints, q[f]))}, finger, ptype, self.hand)
                gap = min(p["capsule_gap_m"] for p in res["permitted_pairs"])
                r_ct.append(gap / c.sigma_contact_m)
        r_pr = [(q / c.sigma_joint_prior_rad).ravel()]
        if c.fit_lengths:
            r_pr.append((scales - 1.0) / c.sigma_scale)
        if c.fit_bases:
            r_pr.append(offsets.ravel() / c.sigma_offset_m)
        for p in c.fit_cmc:
            sg = c.sigma_k if p in ("k_flex", "axial_k") else c.sigma_cmc_rad
            r_pr.append(np.array([(cmc[p] - self.cmc0[p]) / sg]))
        lo = np.array([self.vb[j][0] for j in self.joints]); hi = np.array([self.vb[j][1] for j in self.joints])
        r_lim = (c.limit_weight * (np.maximum(lo - q, 0) + np.maximum(q - hi, 0))).ravel()
        r_tm = ((q[1:] - q[:-1]) / c.sigma_temporal_rad).ravel() if (c.sigma_temporal_rad and self.F > 1) else np.zeros(0)
        blocks = {"landmark": r_lm, "contact": np.array(r_ct), "prior": np.concatenate(r_pr), "limits": r_lim, "temporal": r_tm}
        if return_blocks:
            return blocks
        return np.concatenate(list(blocks.values()))

    def sparsity(self, obs, contacts=None):
        """Jacobian sparsity: frame-f joints/root only touch frame f's landmark, contact, prior, limit and temporal rows."""
        from scipy.sparse import lil_matrix
        mask = np.isfinite(obs).all(axis=2)
        n_lm = [3 * int(mask[f].sum()) for f in range(self.F)]
        rows_lm = sum(n_lm)
        n_ct = len(contacts or {})
        n_pr = self.F * self.J + (5 if self.cfg.fit_lengths else 0) + (15 if self.cfg.fit_bases else 0) + len(self.cfg.fit_cmc)
        n_lim = self.F * self.J
        n_tm = (self.F - 1) * self.J if (self.cfg.sigma_temporal_rad and self.F > 1) else 0
        S = lil_matrix((rows_lm + n_ct + n_pr + n_lim + n_tm, len(self.names)), dtype=int)
        gcols = list(range(self.n_frame_params, len(self.names)))
        r0 = 0
        for f in range(self.F):
            cols = list(range(f * self.J, (f + 1) * self.J))
            if self.cfg.estimate_root:
                cols += list(range(self.F * self.J + 6 * f, self.F * self.J + 6 * f + 6))
            for r in range(r0, r0 + n_lm[f]):
                S[r, cols + gcols] = 1
            r0 += n_lm[f]
        for i, f in enumerate(sorted(contacts or {})):
            S[r0 + i, list(range(f * self.J, (f + 1) * self.J)) + gcols] = 1
        r0 += n_ct
        for i in range(n_pr):
            S[r0 + i, i if i < self.F * self.J else self.n_frame_params + (i - self.F * self.J)] = 1
        r0 += n_pr
        for i in range(n_lim):
            S[r0 + i, i] = 1
        r0 += n_lim
        for i in range(n_tm):
            S[r0 + i, i] = 1; S[r0 + i, i + self.J] = 1
        return S

    def x0(self, rng=None, q_init=None):
        x = []
        if q_init is not None:
            x.append(np.asarray(q_init, float).ravel())
        else:
            lo = np.array([self.vb[j][0] for j in self.joints]); hi = np.array([self.vb[j][1] for j in self.joints])
            x.append((rng.uniform(lo, hi, (self.F, self.J)) if rng is not None else np.zeros((self.F, self.J))).ravel())
        if self.cfg.estimate_root:
            x.append(np.zeros(6 * self.F))
        if self.cfg.fit_lengths:
            x.append(np.ones(5))
        if self.cfg.fit_bases:
            x.append(np.zeros(15))
        x.append(np.array([self.cmc0[p] for p in self.cfg.fit_cmc], float))
        return np.concatenate(x)


def fit(obs: np.ndarray, cfg: FitConfig, handedness: str = "right", n_starts: int = 4, seed: int = 0, contacts=None,
        cmc_defaults=None, fixed_geometry: dict | None = None, max_nfev: int = 200) -> dict:
    """Fit the model to observed landmarks obs (F x 21 x 3, NaN = missing). Returns the best start plus uncertainty,
    identifiability flags, per-term losses and the multi-start spread."""
    from scipy.optimize import least_squares
    obs = np.asarray(obs, float)
    ft = Fitter(cfg, obs.shape[0], handedness, cmc_defaults)
    if fixed_geometry:                                   # held-out evaluation: geometry fixed from training
        ft.cmc0.update(fixed_geometry.get("cmc", {}))
        ft._model_fixed = fixed_geometry
        sc, of = np.asarray(fixed_geometry.get("scales", np.ones(5))), np.asarray(fixed_geometry.get("offsets", np.zeros((5, 3))))
        orig = ft._model
        ft._model = lambda cmc, scales, offsets: orig({**cmc, **fixed_geometry.get("cmc", {})}, sc, of)
        ft._cache = {}
    rng = np.random.default_rng(seed)
    S = ft.sparsity(obs, contacts)
    runs = []
    for k in range(n_starts):
        x0 = ft.x0(None if k == 0 else rng)
        r = least_squares(ft.residuals, x0, args=(obs, contacts), jac_sparsity=S, method="trf", x_scale="jac", max_nfev=max_nfev)
        runs.append(r)
    best = min(runs, key=lambda r: r.cost)
    blocks = ft.residuals(best.x, obs, contacts, return_blocks=True)
    Jd = best.jac.toarray() if hasattr(best.jac, "toarray") else np.asarray(best.jac)
    # posterior (data + priors + limits): local Gauss-Newton covariance (residuals are normalised by their sigmas)
    U, sv, Vt = np.linalg.svd(Jd, full_matrices=False)
    tol = sv.max() * max(Jd.shape) * np.finfo(float).eps * 1e3
    cov = (Vt.T * np.where(sv > tol, 1.0 / np.maximum(sv, 1e-300) ** 2, 0.0)) @ Vt
    std = np.sqrt(np.maximum(np.diag(cov), 0.0))
    # identifiability FROM THE OBSERVATIONS ONLY (landmark + contact rows): priors must not create false precision
    n_data = len(blocks["landmark"]) + len(blocks["contact"])
    Jdata = Jd[:n_data]
    Ud, svd_, Vtd = np.linalg.svd(Jdata, full_matrices=True)
    svd_full = np.zeros(Vtd.shape[0]); svd_full[:len(svd_)] = svd_
    dtol = max(svd_.max() * 1e-6, 1e-12) if len(svd_) else 1e-12
    null_dirs = Vtd[svd_full <= dtol]
    inv_d = np.where(svd_full > dtol, 1.0 / np.maximum(svd_full, 1e-300) ** 2, 0.0)
    std_data = np.sqrt(np.maximum(np.diag((Vtd.T * inv_d) @ Vtd), 0.0))
    null_weight = np.sqrt((null_dirs ** 2).sum(axis=0)) if len(null_dirs) else np.zeros(len(ft.names))
    std_data = np.where(null_weight > 0.1, np.inf, std_data)
    tolmap = cfg.tolerances
    def tol_for(name):
        if name.startswith("scale:"): return tolmap["scale"]
        if name.startswith("offset:"): return tolmap["offset_m"]
        if name in ("cmc:k_flex", "cmc:axial_k"): return tolmap["k"]
        if name.startswith("cmc:"): return tolmap["cmc_rad"]
        if ":root_t" in name: return tolmap["root_m"]
        if ":root_r" in name: return tolmap["root_rad"]
        return tolmap["joint_rad"]
    ident = {n: bool(std_data[i] <= tol_for(n)) for i, n in enumerate(ft.names)}
    gidx = list(range(ft.n_frame_params, len(ft.names)))
    corr = None
    if gidx:
        sub = cov[np.ix_(gidx, gidx)]
        d = np.sqrt(np.maximum(np.diag(sub), 1e-300))
        corr = (sub / np.outer(d, d)).tolist()
    cost_tol = best.cost * 1.001 + 1e-9
    good = [r for r in runs if r.cost <= cost_tol]
    spread = np.ptp(np.array([r.x for r in good]), axis=0) if len(good) > 1 else np.zeros(len(ft.names))
    q, root, scales, offsets, cmc = ft.unpack(best.x)
    P = ft.predict(best.x)
    mask = np.isfinite(obs).all(axis=2)
    err = np.linalg.norm(P - np.nan_to_num(obs), axis=2)[mask]
    return {"x": best.x, "names": ft.names, "joints": ft.joints, "q": q, "root": root, "scales": scales, "offsets": offsets,
            "cmc": cmc, "landmark_rmse_m": float(np.sqrt(np.mean(err ** 2))), "landmark_max_m": float(err.max()),
            "loss_terms": {k: float(0.5 * np.sum(v ** 2)) for k, v in blocks.items()},
            "std": dict(zip(ft.names, std.tolist())), "std_from_data": dict(zip(ft.names, [float(v) for v in std_data])),
            "identifiable": ident, "identifiability_basis": "observation rows only (landmark + contact); priors excluded", "null_space_weight": dict(zip(ft.names, null_weight.tolist())),
            "geometry_names": [ft.names[i] for i in gidx], "geometry_correlation": corr,
            "singular_values": sv.tolist(), "multistart": {"n_starts": n_starts, "costs": [float(r.cost) for r in runs],
                                                          "n_converged_to_best": len(good), "max_spread": dict(zip(ft.names, spread.tolist()))},
            "status": [int(r.status) for r in runs], "nfev": [int(r.nfev) for r in runs],
            "provenance": "model fit to external observations; uncertainty = local Gauss-Newton approximation"}


def split_frames(n: int, test_fraction: float = 0.3, seed: int = 0) -> tuple[list[int], list[int]]:
    """Reproducible train/test split of frame indices."""
    idx = np.random.default_rng(seed).permutation(n)
    k = max(1, int(round(n * test_fraction)))
    return sorted(idx[k:].tolist()), sorted(idx[:k].tolist())


def fit_train_test(obs, cfg: FitConfig, handedness="right", test_fraction=0.3, seed=0, n_starts=3) -> dict:
    """Fit geometry (+CMC) on training frames; evaluate held-out frames with geometry fixed (joints only)."""
    tr, te = split_frames(obs.shape[0], test_fraction, seed)
    train = fit(obs[tr], cfg, handedness, n_starts=n_starts, seed=seed)
    geom = {"scales": train["scales"], "offsets": train["offsets"], "cmc": {p: train["cmc"][p] for p in cfg.fit_cmc}}
    test_cfg = copy.deepcopy(cfg); test_cfg.fit_lengths = False; test_cfg.fit_bases = False; test_cfg.fit_cmc = ()
    test = fit(obs[te], test_cfg, handedness, n_starts=n_starts, seed=seed + 1, fixed_geometry=geom)
    return {"train_frames": tr, "test_frames": te, "train": train, "test": test,
            "train_rmse_m": train["landmark_rmse_m"], "heldout_rmse_m": test["landmark_rmse_m"]}
