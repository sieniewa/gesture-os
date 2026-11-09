# Effective-axis thumb specification (M4, construction `m4-effective-axis-v1`)

**Status:** EXPERIMENTAL fitting representation. The canonical GOS-Hand-1 (20 finger DOFs, q00–q19 + w00–w01) is
unchanged. The DOF count is unchanged. Ec is not promoted. Reference implementation: `python/gesture_os/effective_axes.py`.
Tests: `python/tests/test_effective_axes.py`. Report: `docs/reports/m4-axis-identifiability.md`.

## 1. Why: the legacy parameters contain exact gauges

The M3a corrected construction is:

```
CMC : T0 · Rz(q_cmc_flex) · Rx(q_cmc_abd) · Rx(α) · Ry(β + k·q_cmc_flex)
MCP : [Rx(q_mcp_abd)] · Ry(γ) Rz(q_mcp) Ry(−γ)          [·] = Ec only (experimental x00)
IP  :                   Ry(γ) Rz(q_ip)  Ry(−γ)
```

Every link points along its local +y, and Ry rotates about that bone axis. This gives:

| identity | consequence | test |
|---|---|---|
| Rx(q_abd)·Rx(α) = Rx(q_abd + α) | **α is an exact gauge of the CMC-abduction zero.** With per-frame joints unknown, α and the abduction angles share a null direction; α is identifiable only with an anchored reference pose. | `test_alpha_is_a_gauge_of_cmc_abduction_zero`, `test_alpha_null_when_joint_offsets_are_unknown` |
| Ry(β)·Ry(γ) = Ry(β+γ), and a trailing Ry never moves a landmark | **Bc: landmarks depend on β and γ only through β+γ** (exact; rank 1 for [β, γ], null direction (1, −1)/√2). | `test_beta_gamma_exact_gauge_without_x00`, `test_rank_and_condition_of_legacy_vs_effective` |
| In Ec, Rx(q_ma) sits between Ry(β) and Ry(γ) | β is separable **only when q_mcp_abd ≠ 0 is observed**; with x00 held at 0 the gauge returns | `test_beta_gamma_separable_only_through_x00` |

This explains the M3b numerical confound (corr −0.96 with Ec; exact for Bc).

## 2. The representation

All parameters are in radians, on the canonical right hand.

| element | parameter | definition |
|---|---|---|
| parent-bone local frame | — | the link frame before the joint rotation: y = parent bone axis, z = palmar hinge reference (thumb_variants.py frames) |
| hinge axis direction (MCP, IP individually) | `mcp_tilt`, `mcp_incl`, `ip_tilt`, `ip_incl` | u = Ry(tilt)·Rx(incl)·ẑ. Tilt turns the axis about the parent bone axis; incl inclines it toward the bone axis (incl = 0 is the legacy perpendicular hinge; incl ≠ 0 gives conical motion) |
| hinge pivot | — (gauge) | the joint landmark. With skeletal landmarks the pivot **is** the observed point; a separate pivot offset is not representable in GOS-Hand-1 and is not fitted |
| zero-angle definition | `mcp_zero`, `ip_zero` (gauge) | q = 0 at the parent's rest direction rotated by zero about u. Confounded with per-frame joint angles: fixed at 0 unless a reference pose anchors it |
| coupled CMC axial rotation (optional) | `axial_k` | Ry(axial_k·q_cmc_flex) applied to every distal axis |
| CMC abduction zero | `cmc_abd_zero` (gauge) | legacy α |
| Ec x00 axis | `mcp_abd_tilt` | u_x00 = Ry(mcp_abd_tilt)·x̂ |
| handedness | — | parameters and joint angles are handedness-independent. Left hand = reflection diag(−1,1,1) of the right-hand landmarks; never a rotation, never a quaternion (`test_left_hand_is_explicit_reflection`) |

Implementation uses only existing rotation primitives (fixed and coupled axis rotations). The Python and TypeScript
interpreters therefore evaluate it unchanged, with no structural change to the model format.

## 3. Exact legacy mapping (versioned)

`EffectiveThumbAxes.from_legacy(α, β, γ, k)`:

```
cmc_abd_zero = α
mcp_tilt = ip_tilt = β + γ
mcp_incl = ip_incl = 0
axial_k = k
mcp_abd_tilt = β            (Ec)
```

The mapped model reproduces the legacy Bc/Ec landmarks to 1e-12 m on random poses, both hands
(`test_legacy_maps_exactly_to_effective_axes`). The inverse `to_legacy(gamma_ref)` is **not unique**: β − γ is
unobservable, so it fixes the gauge γ := γ_ref (Bc) or reads β from the x00 axis (Ec). The legacy α/β/γ/k_flex files
(`spec/variants/Bc.json`, `Ec.json`) are unchanged.

## 4. Discrete gauges

A rotation by q about u equals a rotation by −q about −u, and both (tilt+π, −incl) and (tilt, incl+π) give −u. Hence:

```
(tilt, incl, q) ~ (tilt + π, −incl, −q) ~ (tilt, incl + π, −q) ~ (tilt + π, π − incl, q)
```

`canonical(ref_tilt)` returns the representative with incl ∈ [−π/2, π/2] and tilt within ±π/2 of ref_tilt, plus the sign
to apply to that joint's angles. Fitted axes are reported only after canonicalisation (tests
`test_discrete_hinge_sign_gauge_and_canonical_form`, `test_second_discrete_gauge_incl_plus_pi`).

## 5. Fitting rules

- Fit the observable combination: `mcp_tilt`, `ip_tilt` (and, when the data support it, `mcp_incl`, `ip_incl`, `axial_k`).
  In `gesture_os.fitting` use `FitConfig(variant="Bc_eff" | "Ec_eff", fit_cmc=(...))`.
- Never fit the gauge parameters (`cmc_abd_zero`, `mcp_zero`, `ip_zero`) without an anchoring reference pose. Never
  report independent β and γ values.
- Report rank, condition number and parameter uncertainty (`effective_axes.rank_report`; `fit()` returns
  `std_from_data`, observation rows only).

## 6. Identifiability (R0 synthetic; `docs/reports/m4-axis-identifiability.md`)

| configuration | rank / params | note |
|---|---|---|
| legacy Bc (α, β, γ), joints known | 2 / 3 | null direction (β, γ) = (0.71, −0.71) |
| legacy Ec (α, β, γ, k), x00 varied | 4 / 4 | condition number 19 |
| legacy Ec, x00 held at 0 | 3 / 4 | β/γ gauge returns |
| effective Bc_eff (6 params), joints known | 6 / 6 | condition number 31; at σ = 1 mm: tilts 1.1–3.4°, inclinations 1.4–3.4° |
| effective, joints unknown, 20 frames | — | tilts recovered within 0.2–1° noise-free; inclinations lose identifiability at 1–2 mm landmark noise |

## 7. M6 status: preferred for new experimental variants
Owner decision (M6): new experimental thumb variants use this effective-axis representation. It allows inclined,
non-parallel and parent-local hinge axes, participant-specific calibration and CMC coupled rotation, while preserving:
- the canonical 20-DOF GOS-Hand-1;
- the historical Bc/Ec α/β/γ/k files and their exact conversions;
- joint indices and handedness semantics;
- Python/browser parity.

B002's fitted values (MCP inclination 18°, IP 11°, MCP–IP 12.7°, k = 1.52; trial-bootstrap intervals in
`docs/reports/m6-bham-bootstrap.md`) are participant-specific and are not a population default. Population estimates
require multi-participant evidence. M6 provides it for 28 BHaM participants (`docs/reports/m6-bham-multi.md`):
- inclined, non-parallel hinges generalise (they beat the legacy structure on held-out data in 27/28);
- typical values: MCP inclination 17.3° (IQR 13.5–23.9°), IP 12.7°, MCP–IP 11.1°, CMC |k| 1.05;
- individual variation is large, so use these as priors with participant calibration;
- the sign of k is open (chirality). **Resolved in M7, see §8.**

## 8. M7: chirality resolved, population-informed experimental prior

- The M6 sign confound was a defect in the M6 hand-side cue (12 participants wrongly reflected; the dataset's Filtered
  export already mirrors left arms). With the M7 adjudication (`docs/reports/m7-bham-handside.md`) and a robust k solver
  (multi-start, |k| ≤ 3: the M5/M6 default stopped in aliased large-|k| minima for 7 participants), **signed k is negative
  for all 28 participants**, median −1.05 (participant-bootstrap 95 % CI −1.11 … −0.88), right hands −1.01 (n = 25), left
  hands −1.16 (n = 3). k < 0 = anatomical pronation with flexion (CmcModels convention, verified on independently
  specified synthetic left/right hands). k depends on the CMC structure (FreeK median −0.73).
- Experimental prior: `spec/priors/thumb_effective_axes_bham_m7.json` (status EXPERIMENTAL, not canonical). Centre = the
  component-wise median of (mcp_tilt, mcp_incl, ip_tilt, ip_incl) in each participant's functional frame — a valid axis pair
  by construction; it implies MCP 18.3°, IP 9.7°, MCP–IP 10.1°, i.e. NOT the marginal medians (17.3°, 12.7°, 11.1°),
  which are not jointly realisable. Full participant covariance, |k| distribution, a PROPOSED signed k (pending review),
  functional lengths (52.2 / 34.9 mm) and B002 as a labelled example profile only.
- Held-out-participant comparison of C / Beff / Eeff and coupled vs uncoupled CMC: `docs/reports/m7-bham-population.md` §4.
- Canonical GOS-Hand-1 and the historical Bc/Ec files are unchanged.
