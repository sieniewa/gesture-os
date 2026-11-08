"""Functional thumb-axis analysis from marker clusters (M5; used with BHaM, testable on synthetic rigid bodies).

Evidence chain (each output carries its source):
  marker positions            OBSERVED  (optical mocap; NaN = missing, never filled here)
  segment poses               DERIVED   (least-squares rigid fit of a marker cluster to its static template; >= 3 markers)
  relative rotations          DERIVED   (child pose in the parent frame, relative to the static calibration pose)
  functional hinge axes       FITTED    (single-axis model of the relative rotations)
  functional joint centres    FITTED    (SCoRE: point fixed in both segments; along a pure hinge axis the centre is a gauge)
  OpenSim IK joint angles     DERIVED BY ANOTHER MODEL (never used as ground truth here; only screened for artefacts)

Model comparison is done in ROTATION space on equivalent observations (the same relative rotations for every model):
  "C"     canonical / legacy structure: MCP and IP hinges parallel and perpendicular to the proximal bone axis (1 axis param)
  "Beff"  effective axes: MCP and IP hinge directions free (tilt + inclination each; 4 axis params), 1 DOF per hinge
  "Eeff"  Beff + an extra MCP abduction DOF about a free axis (6 axis params, 2 DOF at MCP)
Each model also has one fixed offset rotation per joint (3 params each). Directions are expressed in the static palm frame.
"""
from __future__ import annotations
import math
import numpy as np
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import least_squares

GROUPS = {"palm": ["2ProxMC", "3ProxMC", "4ProxMC", "2DistMC", "3DistMC", "4DistMC", "5DistMC"],
          "MC": [f"1MC{i}" for i in range(1, 7)], "Prox": [f"1Prox{i}" for i in range(1, 4)], "Dist": [f"1Dist{i}" for i in range(1, 4)]}


# ----------------------------------------------------------------------------------------------- rigid bodies
def kabsch(template: np.ndarray, obs: np.ndarray):
    """R, t with obs ≈ R @ template + t over rows without NaN; None if fewer than 3 valid markers. Also RMS residual."""
    ok = np.isfinite(obs).all(axis=1) & np.isfinite(template).all(axis=1)
    if ok.sum() < 3:
        return None
    A, B = template[ok], obs[ok]
    ca, cb = A.mean(axis=0), B.mean(axis=0)
    H = (A - ca).T @ (B - cb)
    U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, 1, d]) @ U.T
    t = cb - R @ ca
    rms = float(np.sqrt(np.mean(np.sum((A @ R.T + t - B) ** 2, axis=1))))
    return R, t, rms, int(ok.sum())


def segment_poses(X: np.ndarray, idx: list[int], template: np.ndarray) -> dict:
    """Per-frame rigid pose of a cluster. X: (N, M, 3) metres. Invalid frames (< 3 markers) are masked, never filled."""
    N = len(X)
    R = np.full((N, 3, 3), np.nan); t = np.full((N, 3), np.nan); rms = np.full(N, np.nan); nm = np.zeros(N, int)
    for i in range(N):
        r = kabsch(template, X[i, idx])
        if r is not None:
            R[i], t[i], rms[i], nm[i] = r
    return {"R": R, "t": t, "rms": rms, "n_markers": nm, "valid": np.isfinite(rms)}


def relative(Pp: dict, Pc: dict) -> tuple[np.ndarray, np.ndarray]:
    """Child rotation in the parent frame (relative to static, where both are identity) and validity."""
    v = Pp["valid"] & Pc["valid"]
    Rr = np.full_like(Pp["R"], np.nan)
    Rr[v] = np.einsum("nji,njk->nik", Pp["R"][v], Pc["R"][v])
    return Rr, v


def palm_frame(static: dict) -> np.ndarray:
    """Anatomical palm frame from static marker positions (columns x radial, y distal, z = x × y)."""
    o = 0.5 * (static["Radius"] + static["Ulna"])
    y = static["3DistMC"] - o; y /= np.linalg.norm(y)
    x = static["2DistMC"] - static["5DistMC"]; x -= np.dot(x, y) * y; x /= np.linalg.norm(x)
    return np.column_stack([x, y, np.cross(x, y)])


# ------------------------------------------------------------------------------------------- functional axes
def hinge_axis(Rr: np.ndarray) -> dict:
    """Single-axis summary of relative rotations: rotation vectors about the chordal mean, SVD.
    explained = fraction of rotation variance along the first axis (1.0 for an ideal hinge)."""
    Rv = Rr[np.isfinite(Rr).all(axis=(1, 2))]
    U, _, Vt = np.linalg.svd(Rv.mean(axis=0))
    Rm = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt
    w = Rot.from_matrix(np.einsum("nij,kj->nik", Rv, Rm)).as_rotvec()
    _, s, V = np.linalg.svd(w - w.mean(axis=0), full_matrices=False)
    u = V[0] * np.sign(V[0][np.argmax(np.abs(V[0]))])
    theta = w @ u
    off = w - np.outer(theta, u)
    return {"axis": u, "explained": float(s[0] ** 2 / np.sum(s ** 2)), "singular_values": s.tolist(),
            "range_deg": float(np.degrees(np.ptp(theta))), "off_axis_rms_deg": float(np.degrees(np.sqrt(np.mean(np.sum(off ** 2, axis=1))))),
            "n": int(len(Rv))}


def score_centre(Pp: dict, Pc: dict, rcond: float = 1e-6) -> dict:
    """SCoRE joint centre: c_p (parent local) and c_c (child local) minimising |R_p c_p + t_p - R_c c_c - t_c|.
    Returns both, the residual (m) and the singular values: a near-zero one = pure hinge, centre undetermined along the
    axis (minimum-norm solution reported as a GAUGE)."""
    v = Pp["valid"] & Pc["valid"]
    A = np.concatenate([np.concatenate([Pp["R"][i], -Pc["R"][i]], axis=1) for i in np.nonzero(v)[0]])
    b = np.concatenate([Pc["t"][i] - Pp["t"][i] for i in np.nonzero(v)[0]])
    x, *_ = np.linalg.lstsq(A, b, rcond=rcond)
    s = np.linalg.svd(A, compute_uv=False)
    res = A @ x - b
    return {"c_parent": x[:3], "c_child": x[3:], "rms_m": float(np.sqrt(np.mean(res.reshape(-1, 3) ** 2) * 3)),
            "singular_values": s.tolist(), "condition": float(s[0] / s[-1]), "n": int(v.sum())}


def swing_twist(Rr: np.ndarray, axis: np.ndarray, Rref: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Twist angle about `axis` and swing rotation vector of R·Rref^T (axis and output in the parent frame)."""
    q = Rot.from_matrix(np.einsum("nij,kj->nik", Rr, Rref)).as_quat()           # x, y, z, w
    p = (q[:, :3] @ axis)[:, None] * axis
    tw = np.concatenate([p, q[:, 3:]], axis=1)
    tw /= np.linalg.norm(tw, axis=1, keepdims=True)
    twist = 2 * np.arctan2(tw[:, :3] @ axis, tw[:, 3])
    twist = (twist + math.pi) % (2 * math.pi) - math.pi
    sw = Rot.from_quat(q) * Rot.from_quat(tw).inv()
    return twist, sw.as_rotvec()


def cmc_decomposition(Rr: np.ndarray, axial: np.ndarray, flex_axis: np.ndarray) -> dict:
    """CMC: PCA of rotation vectors (dimensionality) and coupling of axial rotation (twist about the metacarpal axis)
    with the flexion component (swing about flex_axis). Slope = coupled axial rotation per rad flexion."""
    Rv = Rr[np.isfinite(Rr).all(axis=(1, 2))]
    U, _, Vt = np.linalg.svd(Rv.mean(axis=0))
    Rm = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt
    w = Rot.from_matrix(np.einsum("nij,kj->nik", Rv, Rm)).as_rotvec()
    s = np.linalg.svd(w - w.mean(axis=0), compute_uv=False)
    tw, sw = swing_twist(Rv, axial, Rm)
    fl = sw @ flex_axis
    A = np.column_stack([fl, np.ones_like(fl)])
    coef, *_ = np.linalg.lstsq(A, tw, rcond=None)
    pred = A @ coef
    r2 = 1 - np.sum((tw - pred) ** 2) / max(np.sum((tw - tw.mean()) ** 2), 1e-30)
    return {"variance_fraction_by_component": (s ** 2 / np.sum(s ** 2)).tolist(), "twist_range_deg": float(np.degrees(np.ptp(tw))),
            "flex_range_deg": float(np.degrees(np.ptp(fl))), "coupling_slope": float(coef[0]), "coupling_r2": float(r2), "n": int(len(Rv))}


# --------------------------------------------------------------------------------- rotation-space hinge models
def _axis(tilt, incl, frame):
    """Unit vector from (tilt about frame y, inclination toward frame y) — same convention as effective_axes."""
    v = np.array([math.sin(tilt) * math.cos(incl), -math.sin(incl), math.cos(tilt) * math.cos(incl)])
    return frame @ v


def _best_angle(M: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Per frame, the angle about u maximising trace(Rot(u,θ)^T M) (closed form)."""
    s = (M[:, 2, 1] - M[:, 1, 2]) * u[0] + (M[:, 0, 2] - M[:, 2, 0]) * u[1] + (M[:, 1, 0] - M[:, 0, 1]) * u[2]
    c = np.trace(M, axis1=1, axis2=2) - np.einsum("i,nij,j->n", u, M, u)
    return np.arctan2(s, c)


def _rot(u, th):
    return Rot.from_rotvec(np.outer(th, u)).as_matrix()


class HingeModels:
    """Fit C / Beff / Eeff to MCP (prox-in-MC) and IP (dist-in-prox) relative rotations. Axis parameters are expressed in
    a reference frame F (columns x, y = proximal bone axis, z), e.g. built from the palm frame and SCoRE centres."""
    N_AXIS = {"C": 1, "Beff": 4, "Eeff": 6}
    DOF = {"C": (1, 1), "Beff": (1, 1), "Eeff": (2, 1)}

    def __init__(self, name: str, F: np.ndarray):
        self.name, self.F = name, F

    def axes(self, p):
        if self.name == "C":
            u = _axis(p[0], 0.0, self.F)
            return u, u, None
        um, ui = _axis(p[0], p[1], self.F), _axis(p[2], p[3], self.F)
        return um, ui, (_axis(p[4], p[5], self.F) if self.name == "Eeff" else None)

    def n_params(self):
        return self.N_AXIS[self.name] + 6

    def predict(self, p, Rm_obs, Ri_obs):
        um, ui, ua = self.axes(p)
        R0m, R0i = Rot.from_rotvec(p[-6:-3]).as_matrix(), Rot.from_rotvec(p[-3:]).as_matrix()
        Mm = np.einsum("nij,kj->nik", Rm_obs, R0m)
        if ua is None:
            th = _best_angle(Mm, um); Pm = _rot(um, th) @ R0m; extra = None
        else:                                                    # 2 DOF: alternate closed-form updates
            a = np.zeros(len(Mm)); th = _best_angle(Mm, um)
            for _ in range(6):
                a = _best_angle(np.einsum("nij,njk->nik", Mm, np.transpose(_rot(um, th), (0, 2, 1))), ua)
                th = _best_angle(np.einsum("nji,njk->nik", _rot(ua, a), Mm), um)
            Pm = np.einsum("nij,njk->nik", _rot(ua, a), _rot(um, th)) @ R0m; extra = a
        Mi = np.einsum("nij,kj->nik", Ri_obs, R0i)
        ti = _best_angle(Mi, ui)
        Pi = _rot(ui, ti) @ R0i
        return Pm, Pi, th, ti, extra

    @staticmethod
    def angle_err(P, R):
        E = np.einsum("nji,njk->nik", P, R)
        return np.arccos(np.clip((np.trace(E, axis1=1, axis2=2) - 1) / 2, -1, 1))

    def residuals(self, p, Rm, Ri):
        Pm, Pi, *_ = self.predict(p, Rm, Ri)
        return np.concatenate([self.angle_err(Pm, Rm), self.angle_err(Pi, Ri)])

    def fit(self, Rm, Ri, starts: int = 6, seed: int = 0) -> dict:
        rng = np.random.default_rng(seed)
        best = None
        for k in range(starts):
            ax = rng.uniform(-math.pi, math.pi, self.N_AXIS[self.name]) if k else np.zeros(self.N_AXIS[self.name])
            if self.name != "C":
                ax[1::2] = rng.uniform(-0.4, 0.4, len(ax[1::2])) if k else 0.0
            p0 = np.concatenate([ax, np.zeros(6)])
            r = least_squares(self.residuals, p0, args=(Rm, Ri), method="trf", max_nfev=300)
            if best is None or r.cost < best.cost:
                best = r
        J = best.jac
        s = np.linalg.svd(J, compute_uv=False)
        return {"params": best.x, "rms_deg": float(np.degrees(np.sqrt(np.mean(best.fun ** 2)))), "jac_singular_values": s.tolist(),
                "jac_rank": int((s > s[0] * 1e-6).sum()), "jac_condition": float(s[0] / s[-1]) if s[-1] > 0 else math.inf,
                "n_params": self.n_params(), "n_obs": int(len(best.fun))}

    def evaluate(self, p, Rm, Ri) -> dict:
        e = self.residuals(p, Rm, Ri)
        n = len(Rm)
        return {"rms_deg": float(np.degrees(np.sqrt(np.mean(e ** 2)))), "mcp_rms_deg": float(np.degrees(np.sqrt(np.mean(e[:n] ** 2)))),
                "ip_rms_deg": float(np.degrees(np.sqrt(np.mean(e[n:] ** 2)))), "p95_deg": float(np.degrees(np.percentile(e, 95)))}


def ik_artefacts(ik: np.ndarray, columns: list[str], thumb_cols=("cmc_flexion", "cmc_abduction", "mp_flexion", "ip_flexion"),
                 abs_limit_deg: float = 90.0, jump_deg_per_frame: float = 10.0) -> dict:
    """Screen OpenSim IK angles (deg) for physically implausible values: |angle| beyond abs_limit or frame-to-frame jumps.
    Screening thresholds are QA heuristics, not anatomical ROM."""
    out = {}
    for c in thumb_cols:
        if c not in columns:
            continue
        v = ik[:, columns.index(c)]
        jumps = np.abs(np.diff(v))
        out[c] = {"min": float(np.nanmin(v)), "max": float(np.nanmax(v)), "frac_abs_beyond": float(np.nanmean(np.abs(v) > abs_limit_deg)),
                  "n_jumps": int(np.nansum(jumps > jump_deg_per_frame)), "flagged": bool(np.nanmax(np.abs(v)) > abs_limit_deg or np.nansum(jumps > jump_deg_per_frame) > 0)}
    return out


# ------------------------------------------------------------------------------------------- CMC rotation models
class CmcModels:
    """CMC structure fitted in rotation space to metacarpal-in-palm relative rotations (static = identity):
        R(t) = Rot(n, f_t) · Rot(e0, b_t) · R0 · Rot(a0, k · f_t)
    n  = flexion axis (canonical: the palm normal, fixed; "free": a fitted direction)
    e0 = abduction axis ⟂ n at azimuth psi (moves with flexion: intrinsic Rz·Rx as in GOS-Hand-1)
    a0 = metacarpal long axis (functional CMC->MCP direction, given)   k = coupled axial rotation (Ec's k_flex analogue)
    R0 = fixed offset (static configuration).
    variants: "K0" canonical axes, k = 0 | "K" canonical axes, k free | "Free" free flexion axis, k = 0 | "FreeK" free axis, k free.
    Per frame (f, b) by alternating 1-D searches (grid + local refinement for f, closed form for b)."""
    VARIANTS = {"K0": (False, False), "K": (False, True), "Free": (True, False), "FreeK": (True, True)}

    def __init__(self, variant: str, palm: np.ndarray, a0: np.ndarray):
        self.v, self.P, self.a0 = variant, palm, a0 / np.linalg.norm(a0)
        self.free, self.cpl = self.VARIANTS[variant]

    def n_params(self):
        return 1 + 3 + (2 if self.free else 0) + (1 if self.cpl else 0)

    def unpack(self, p):
        i = 0
        psi = p[i]; i += 1
        R0 = Rot.from_rotvec(p[i:i + 3]).as_matrix(); i += 3
        if self.free:
            th, ph = p[i], p[i + 1]; i += 2
            n = self.P @ np.array([math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)])
        else:
            n = self.P[:, 2]
        k = p[i] if self.cpl else 0.0
        ref = self.P[:, 0] - np.dot(self.P[:, 0], n) * n
        ref /= np.linalg.norm(ref)
        e0 = math.cos(psi) * ref + math.sin(psi) * np.cross(n, ref)
        return n, e0, R0, k

    def solve_angles(self, p, R):
        n, e0, R0, k = self.unpack(p)
        N = len(R)
        grid = np.radians(np.arange(-90, 90.1, 2.0))
        b = np.zeros(N)
        for it in range(4):
            # f given b: grid search on the residual angle, then parabolic refinement
            Rb = _rot(e0, b)
            best = np.full(N, np.inf); fbest = np.zeros(N)
            for g in grid:
                Pm = Rot.from_rotvec(np.outer(np.full(N, g), n)).as_matrix() @ Rb @ R0 @ Rot.from_rotvec(k * g * self.a0).as_matrix()
                e = HingeModels.angle_err(Pm, R)
                upd = e < best
                best[upd], fbest[upd] = e[upd], g
            f = fbest
            for h in (np.radians(1.0), np.radians(0.25), np.radians(0.06)):
                vals = []
                for d in (-h, 0.0, h):
                    Pm = _rot(n, f + d) @ Rb @ R0 @ np.stack([Rot.from_rotvec(k * (fi + d) * self.a0).as_matrix() for fi in f]) if k else _rot(n, f + d) @ Rb @ R0
                    vals.append(HingeModels.angle_err(Pm, R))
                em, e0_, ep = vals
                den = em - 2 * e0_ + ep
                step = np.where(np.abs(den) > 1e-15, 0.5 * h * (em - ep) / den, 0.0)
                f = f + np.clip(step, -h, h)
            # b given f: closed form about e0 for M = Rot(n,f)^T R (R0 Rot(a0,k f))^T
            Rk = np.stack([R0 @ Rot.from_rotvec(k * fi * self.a0).as_matrix() for fi in f]) if k else np.broadcast_to(R0, (N, 3, 3))
            M = np.einsum("nji,njk,nlk->nil", _rot(n, f), R, Rk)
            b = _best_angle(M, e0)
        Rk = np.stack([R0 @ Rot.from_rotvec(k * fi * self.a0).as_matrix() for fi in f]) if k else np.broadcast_to(R0, (N, 3, 3))
        Pm = np.einsum("nij,njk,nkl->nil", _rot(n, f), _rot(e0, b), Rk)
        return Pm, f, b

    def residuals(self, p, R):
        Pm, _, _ = self.solve_angles(p, R)
        return HingeModels.angle_err(Pm, R)

    def fit(self, R, seed: int = 0, starts: int = 3, k_starts=None, k_bound: float | None = None) -> dict:
        """k_starts / k_bound (M7, opt-in): one run per (start, k0) with k bounded to |k| <= k_bound. The M5/M6 default (k0 = 0.5,
        unbounded) can converge to an aliased large-|k| minimum (k ~ 3-7) that generalises worse; historical outputs used the default."""
        rng = np.random.default_rng(seed)
        best = None
        kk = list(k_starts) if (self.cpl and k_starts is not None) else [0.5]
        for s in range(starts):
            psi0 = rng.uniform(-math.pi, math.pi) if s else 0.0
            for k0 in kk:
                p0 = [psi0, 0, 0, 0]
                if self.free:
                    p0 += [0.05, 0.0]
                if self.cpl:
                    p0 += [k0]
                kw = {}
                if self.cpl and k_bound is not None:
                    lo = np.full(len(p0), -np.inf); hi = np.full(len(p0), np.inf); lo[-1], hi[-1] = -k_bound, k_bound
                    kw["bounds"] = (lo, hi)
                r = least_squares(self.residuals, np.array(p0, float), args=(R,), method="trf", max_nfev=60, diff_step=1e-3, **kw)
                if best is None or r.cost < best.cost:
                    best = r
        J = best.jac
        sv = np.linalg.svd(J, compute_uv=False)
        cov = np.linalg.pinv(J.T @ J) * (np.mean(best.fun ** 2))
        k_std = float(math.sqrt(max(cov[-1, -1], 0))) if self.cpl else None
        return {"params": best.x, "rms_deg": float(np.degrees(np.sqrt(np.mean(best.fun ** 2)))), "k": float(best.x[-1]) if self.cpl else 0.0,
                "k_std_naive": k_std, "jac_rank": int((sv > sv[0] * 1e-6).sum()), "jac_condition": float(sv[0] / max(sv[-1], 1e-300)),
                "n_params": self.n_params()}

    def evaluate(self, p, R) -> dict:
        e = self.residuals(p, R)
        return {"rms_deg": float(np.degrees(np.sqrt(np.mean(e ** 2)))), "p95_deg": float(np.degrees(np.percentile(e, 95)))}
