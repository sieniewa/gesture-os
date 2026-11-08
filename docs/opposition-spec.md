# Opposition specification — revision 3 (M2b)

Auditable definitions of every opposition/pinch quantity. Normative parameters: `spec/opposition.json`
(schema `gesture-os/opposition-params@2`, revision 3). Reference implementation: `python/gesture_os/opposition.py`;
browser port (evaluation only): `web/src/core/opposition.ts`, parity-tested.

> Exploratory engineering tool. Radii are illustrative, not measured anthropometry. Thresholds are provisional or
> explicitly undecided. `passes_provisional_checks = true` is **not** a validated natural pinch; no anatomical claim
> can be made until results are compared with independently measured reference poses (`docs/validation-plan.md`).

## 1. Frames and evaluation convention
All quantities are computed on the canonical right-hand FK in the palm frame (+X radial, +Y distal, +Z palmar,
origin at WRIST), wrist DOFs off. Every reported quantity is invariant under the left-hand reflection, so left-hand
results equal right-hand results (tested).

## 2. Contact geometry per pinch type
| Type | Thumb contact | Target contact | Contact normals | Excluded collision pair |
|---|---|---|---|---|
| `pulp` (pulp-to-pulp) | pad centre c = IP + 0.6·(tip − IP), radius 8.5 mm | pad centre on the distal phalanx (0.6 from DIP), finger pad radius | pad normals n | thumb distal – target distal |
| `tip` (tip-to-tip) | thumb tip landmark, radius 0.8 × pad radius | target tip landmark, radius 0.8 × pad radius | axial directions t (tips point at each other) | thumb distal – target distal |
| `lateral` (key pinch, index only) | thumb pad (as pulp) | midpoint of index PIP–DIP, radius = middle-phalanx capsule radius | thumb n vs lateral axis b of the index middle phalanx (radial side) | thumb distal – index middle |

**Local pad frame** (each distal or contact segment): n = unit ∂tip/∂q_distal_flex (central difference, h = 1e-6 rad;
the side the pad faces); t = unit(tip − distal joint); b = t × n (radial for a long finger at neutral).

## 3. Reported quantities (always exported)
| Key | Definition | Unit |
|---|---|---|
| `surface_separation_m` (= legacy `pad_gap_m`) | ‖c_t − c_f‖ − (r_t + r_f); < 0 means overlap | m |
| `tip_separation_m` | ‖thumb tip − target tip‖ (landmarks 4 and 4k+4) | m |
| `normal_mismatch_rad` (= `pad_opposition_angle_rad`) | angle(n_t, −n_f): deviation from opposing contact normals | rad |
| `pad_facing_angle_rad` | max(angle(n_t, c_f − c_t), angle(n_f, c_t − c_f)) | rad |
| `target_flexion_rad` | individual MCP, PIP, DIP flexion of the target finger | rad |
| `curl_rad` | max(0, MCP) + max(0, PIP) + max(0, DIP) | rad |
| `dip_minus_pip_rad` | DIP − PIP flexion | rad |
| `sideways_tilt_rad` | signed (radial +) asin(u · x_rest): u = unit(PIP − MCP); x_rest = the finger's rest-frame x axis (rest_y × Z), i.e. the angle out of the neutral sagittal plane | rad |
| `finger_abduction_abs_rad` | \|q_mcp_abd\| (stored signed legacy angle) | rad |
| `thumb_min_palmar_z_m` | min Z of thumb IP and tip | m |
| `max_penetration_m`, `penetrating_pairs[]` | capsule penetration depth = r₁ + r₂ − segment distance, for every checked pair (§4) | m |
| `joint_limits[]` | per moving joint: value, lower, upper, margin (rad and fraction of range), nearer bound, using the solver's bounds | rad |
| `limit_contacts[]` | joints with margin < 5 % of range | — |
| `thumb_hyperextension` | thumb MCP/IP values below −5° | rad |
| `contact_sensitivity_mm_per_deg` | RMS over thumb + target joints of ‖∂(c_f − c_t)/∂q_j‖ (first-order stability proxy) | mm/° |
| `pad_frames` | n, t, b for thumb and target | unit vectors |

## 4. Collision model (geometry v1, illustrative)
Capsules on all 15 phalanges plus 7 palm capsules (0–5, 0–9, 0–13, 0–17, 5–9, 9–13, 13–17; radius 12 mm). Checked:
every pair with at least one segment in a **moving** chain (thumb and target; plus all non-target fingers under R1/R2).
Excluded: pairs sharing a landmark; thumb metacarpal vs palm (thenar attachment); finger proximal phalanges vs palm
(knuckle-row overlap at neutral); the intended contact pair (§2).

## 5. Checks (pass/fail flags; thresholds configurable)
| Check | Status | Threshold | Sensitivity reported |
|---|---|---|---|
| `surface_contact` | UNDECIDED threshold | \|separation\| ≤ 2 mm | continuous separation always reported |
| `normals_opposed` | metric RETAINED; threshold provisional | mismatch ≤ 30° | — |
| `contacts_facing` | provisional | ≤ 30° | — |
| `no_hook` | provisional | DIP − PIP ≤ 10° | — |
| `curl_within_limit` | EXPLORATORY, not approved | curl ≤ 170° | 120°, 150°, 170°, 190° |
| `sideways_tilt_within_limit` | UNDECIDED | \|tilt\| ≤ 15° | 15°, 25°, 35° |
| `no_self_intersection` | REQUIRED (geometry v1) | penetration ≤ 1 mm | — |
| `within_limit_margin` | REQUIRED diagnostic | margin ≥ 5 % of range | per-joint list |
| `thumb_palmar` | provisional | thumb IP/tip Z ≥ 0 | — |

## 6. Solver (exploratory IK)
One **independent start** = best of N random poses (seeded, uniform within the solver bounds), then coordinate descent with
step halving from 0.1 rad to 1e-4 rad, capped at `max_evals`. Termination: `step_tolerance` or `max_evaluations`.
Cost = Σ squared normalised violations of the checks (one-sided, except separation, which is two-sided) + 5 % boundary-proximity
hinge + 0.01 × centred regulariser (+ R2 smoothness toward the R1 posture, weight 0.05). Variables: thumb joints + target
MCP flex/abd, PIP, DIP (+ non-target MCP/PIP/DIP flexion under R2).

**Solver bounds:** `visualization` = legacy M1 slider ranges; `exploration` = thumb MCP −15…90°, IP −20…95° (M2b
engineering limits, not anatomical ROM). Lower-bound sensitivity: 0°, −10°, −20°, −35°.
**Relaxation:** R0 non-target straight; R1 non-target fixed at MCP 20°, PIP 25°, DIP 10° (collision-free, tested);
R2 non-target flexion optimised.

## 7. Thumb joint axes and positive signs (generated from the spec and variant files)
Axes are given in the palm frame at the zero pose, with the sign folded in; "positive direction" is the unit motion of
the thumb tip for a small positive joint value at the zero pose. CMC axes act in order (column-vector post-multiplication).

| Variant | Link | Rotation (in order) | Joint / angle | World axis at zero pose (palm frame) | Positive direction (tip motion at zero pose) |
|---|---|---|---|---|---|
| A | CMC | Rz | thumb_cmc_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| A | CMC | Rx | thumb_cmc_abd (sign +1) | (+0.573, -0.819, +0.000) | (-0.00, -0.00, +1.00) |
| A | MCP | Rz | thumb_mcp_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| A | IP | Rz | thumb_ip_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| B | CMC | Rz | thumb_cmc_flex (sign +1) | (+0.233, -0.894, +0.383) | (-0.74, +0.09, +0.66) |
| B | CMC | Rx | thumb_cmc_abd (sign +1) | (+0.743, -0.090, -0.663) | (+0.23, -0.89, +0.38) |
| B | MCP | Ry | fixed +60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| B | MCP | Rz | thumb_mcp_flex (sign +1) | (+0.760, -0.525, -0.383) | (-0.17, -0.73, +0.66) |
| B | MCP | Ry | fixed -60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| B | IP | Ry | fixed +60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| B | IP | Rz | thumb_ip_flex (sign +1) | (+0.760, -0.525, -0.383) | (-0.17, -0.73, +0.66) |
| B | IP | Ry | fixed -60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| C | CMC | Rz | thumb_cmc_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| C | CMC | Rx | thumb_cmc_abd (sign +1) | (+0.573, -0.819, +0.000) | (-0.00, -0.00, +1.00) |
| C | MCP | Rx | thumb_mcp_abd (sign +1) | (+0.573, -0.819, +0.000) | (-0.00, -0.00, +1.00) |
| C | MCP | Rz | thumb_mcp_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| C | IP | Rz | thumb_ip_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| D | CMC | Rz | thumb_cmc_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| D | CMC | Rx | thumb_cmc_abd (sign +1) | (+0.573, -0.819, +0.000) | (-0.00, -0.00, +1.00) |
| D | CMC | Ry | coupled: 1·thumb_cmc_flex + 0·thumb_cmc_abd | (+0.819, +0.573, +0.000) | axial rotation about the metacarpal (moves IP/tip, not the MCP landmark) |
| D | MCP | Rx | thumb_mcp_abd (sign +1) | (+0.573, -0.819, +0.000) | (-0.00, -0.00, +1.00) |
| D | MCP | Rz | thumb_mcp_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| D | IP | Rz | thumb_ip_flex (sign +1) | (+0.000, +0.000, +1.000) | (-0.57, +0.82, +0.00) |
| E | CMC | Rz | thumb_cmc_flex (sign +1) | (+0.233, -0.894, +0.383) | (-0.74, +0.09, +0.66) |
| E | CMC | Rx | thumb_cmc_abd (sign +1) | (+0.743, -0.090, -0.663) | (+0.23, -0.89, +0.38) |
| E | CMC | Ry | coupled: 1·thumb_cmc_flex + 0·thumb_cmc_abd | (+0.628, +0.439, +0.643) | axial rotation about the metacarpal (moves IP/tip, not the MCP landmark) |
| E | MCP | Rx | thumb_mcp_abd (sign +1) | (+0.743, -0.090, -0.663) | (+0.23, -0.89, +0.38) |
| E | MCP | Ry | fixed +60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| E | MCP | Rz | thumb_mcp_flex (sign +1) | (+0.760, -0.525, -0.383) | (-0.17, -0.73, +0.66) |
| E | MCP | Ry | fixed -60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| E | IP | Ry | fixed +60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |
| E | IP | Rz | thumb_ip_flex (sign +1) | (+0.760, -0.525, -0.383) | (-0.17, -0.73, +0.66) |
| E | IP | Ry | fixed -60° | (+0.628, +0.439, +0.643) | constant (hinge-tilt conjugation) |

**Observation (conflict to review):** in variants **B and E** (sweep-selected base: 40° palmar elevation, 60° pronation
offset), positive CMC abduction moves the thumb tip mostly **proximally** ((+0.23, −0.89, +0.38)), and CMC flexion moves it
ulnar and palmar. The approved *conceptual* definitions ("CMC flexion → little-finger side; CMC abduction → out of the palm
plane") hold cleanly only for A, C and D. Any adoption of B/E axes must re-label or re-derive the CMC DOF meanings.

## 8. Angular research placeholders: exact vectors (M3b)
Approved strictly as research diagnostics (not anatomical acceptance criteria). Each threshold belongs to ONE definition and
must not be reused for another:

| Pinch | Threshold | "Normal mismatch" angle is between | "Facing" angle is the larger of | Contact points |
|---|---:|---|---|---|
| pulp | 30° | n_thumb and −n_finger, where n = unit ∂(tip)/∂(q_distal_flex) (pad side of the distal phalanx) | ∠(n_thumb, c_f − c_t) and ∠(n_finger, c_t − c_f) | pad centres at 60 % of each distal phalanx |
| tip | 45° | t_thumb and −t_finger, where t = unit(tip − distal joint) (distal axes pointing at each other) | ∠(t_thumb, c_f − c_t) and ∠(t_finger, c_t − c_f) | tip landmarks |
| lateral | 40° | n_thumb and −b_index,mid, where b = t × n of the index MIDDLE phalanx (its radial side) | ∠(n_thumb, c_i − c_t) and ∠(b_index,mid, c_t − c_i) | thumb pad centre; midpoint of index PIP–DIP |

**Known inconsistency (M3b):** these opposition checks use pad/tip spheres (pad radius, tip = 0.8 × pad radius), while the
M3b contact-surface model (`spec/contact_surfaces.json`) uses the bone capsules (larger radii) and targets the index
**proximal** phalanx for lateral pinch. In `docs/reports/m3b-tip-ip-sensitivity.md`, 27 of 30 tip solutions that pass the
opposition checks show excessive interpenetration under the capsule model. Harmonising both onto one surface model is
proposed for the next revision; thresholds are unchanged. **Resolved in revision 5 (§9).**

## 9. Revision 5 (M4): unified contact geometry `contact-v1` (ACTIVE)

**Geometry versions.** `contact-v1` is the active pass/fail geometry. `sphere-v0` (§1–8: pad/tip spheres) is retained
verbatim as LEGACY, only to reproduce historical results. It is selected explicitly with `geometry="sphere-v0"`.

**One geometry.** Bones are the capsules of `capsules.radius_m` (the same as the collision model). Contact locations are
the patches of `spec/contact_surfaces.json` v1. The constrained solver, the heuristic solver, the evaluation, the browser
port and the Hand Lab patch rendering all use it. Rigid capsules: no soft-tissue or pad deformation is modelled, and no
biomechanical claim is made.

| quantity | definition | exact? |
|---|---|---|
| `whole_capsule_gap_m` | min over all thumb × target bone pairs of (segment–segment axis distance − r₁ − r₂) | exact |
| `permitted_bone_gap_m` (= `surface_separation_m`) | the same for the selected permitted bone pair (the permitted pair with the smallest gap) | exact |
| `patch_gap_m` | = permitted_bone_gap_m when both exact contact points lie on their patches (`patch_gap_exact = true`); otherwise null | exact |
| `patch_gap_sampled_m` | min distance between grid-sampled patch points (`sampling` in contact_surfaces.json); unsigned upper bound | **APPROXIMATE** (diagnostic only) |
| `patch_alignment_rad` | max(∠(d, c_thumb), ∠(−d, c_target)); d = unit thumb→target direction at the exact closest points; c = patch centre normal (side: cos φc·n + sin φc·b; cap: t) | exact |

**Checks.**
- `contact_on_permitted_patches`: contact_state = allowed_contact.
- `surface_contact`: |permitted_bone_gap| ≤ 2 mm.
- `patch_alignment`: ≤ 30° pulp / 45° tip / 40° lateral. These are research placeholders, applied here to the
  capsule-consistent definition above. Normal mismatch and facing are undefined for touching capsules, whose surface
  normals are exactly opposed.
- Unchanged: no_hook, curl, sideways_tilt, no_self_intersection (all capsule pairs except the permitted bone pairs),
  within_limit_margin and thumb_palmar.

**Tests** (`python/tests/test_opposition_contact.py`): exact gap, location and alignment; parallel bones (continuity across
the parallel branch); tip caps; grazing contacts at the patch-edge and gap tolerances; reflection invariance; degenerate
and invalid geometry; stability under 1e-10 rad perturbations; convergence of the sampled distance; constraint/membership
agreement; solver/evaluation agreement. Browser parity: 38 cases.

**Migration** (`docs/reports/m4-contact-migration.md`). All 34 historical M3a best solutions are reproduced exactly under
sphere-v0. Of the 10 historical sphere-v0 passes, 6 also pass under contact-v1 without re-optimisation. Re-solved under
contact-v1:
- pulp is infeasible without thumb extension;
- with extension, Bc/Ec index/middle and Ec ring reach allowed contact;
- tip is feasible for all Ec fingers and for Bc middle;
- lateral is wrong surface for both variants.

## 10. Revision 6 (M5): contact-v1 angular compatibility = `contact-v1/normal-opposition@1`

**Approved definition (owner, M5).** For allowed contact patches with outward unit normals `n_thumb`, `n_target` in the
same Euclidean frame:

```
alignment_error = acos(clamp(-dot(n_thumb, n_target), -1, 1))        0° = exactly opposed
```

**Where the normals are evaluated** (`opposition_contact.normal_opposition`, TS `oppositionContact.ts`):

| basis | condition | points | normals |
|---|---|---|---|
| `capsule_contact` | both exact capsule contact points lie on their allowed patches | the exact capsule contact points | outward surface normals there: +d (thumb), −d (target) |
| `nearest_allowed_patch_points` | otherwise | nearest points of the two allowed patches: alternating **exact** projections onto each patch, starting from the best pair of the deterministic sample grids (a local minimum) | side patch: radial direction; cap patch: (p − B)/r (curved-surface normal) |

In the second case the angle is reported as **potential contact compatibility, not proof of contact**
(`normal_opposition_note`).

**Consequence (stated explicitly).** For touching or interpenetrating capsules whose exact contact points lie on both
patches, the outward normals are +d and −d, so the error is 0 by construction. The metric therefore discriminates only
configurations whose closest points leave the allowed patches. It is kept separate from the other quantities:

- gap/penetration: `permitted_bone_gap_m`, `whole_capsule_gap_m`;
- patch membership: `contact_on_permitted_patches`;
- sideways tilt;
- collisions;
- contact location and provenance;
- the revision-5 patch-centre offset, `contact-v1/patch-centre-offset@1`, now a diagnostic.

**Thresholds.** 30° pulp, 45° tip and 40° lateral are provisional diagnostic placeholders **for this metric only**. They
are not equivalent to the sphere-v0 normal-mismatch/facing metrics.

**Versioning.** `spec/opposition.json` → `checks_contact_v1.alignment_check_metric = "contact-v1/normal-opposition@1"`
(revision 6). The revision-5 check set is reproduced with
`checks={"alignment_check": {"metric": "contact-v1/patch-centre-offset@1"}}`. `tools/m4_contact_migration.py` pins it,
and the stored M4 values reproduce exactly (34/34 rows).

**Tests** (`python/tests/test_opposition_contact.py`, 5 new):
- zero error at in-patch contact;
- off-patch case against a dense exact search (agreement within 0.1 mm, points verified to lie on their patches, unit
  normals);
- cap normals equal (p − B)/r and respect the cone;
- projection exactness against dense samples;
- metric IDs and revision-5 reproduction.

Browser parity: 41 cases, 29 of them off-patch (`spec/fixtures/opposition_contact_cases.json`).

## 11. Revision 7 (M6): geometric feasibility separated from normal compatibility

**Owner decision (M6).** For exactly contacting idealised capsules, the nearest-surface construction guarantees opposing
outward normals. The normal-opposition angle is therefore tautological at exact on-patch contact and must not count as
independent proof of natural contact.

- **Pass/fail is purely geometric** (`checks_contact_v1.alignment_check_metric = "none"`):
  - contact on permitted patches (`contact_on_permitted_patches`), which includes excessive penetration through
    `contact_state`;
  - surface gap;
  - no invalid collision;
  - no hook;
  - curl and tilt;
  - joint-limit margin (UI bounds);
  - thumb palmar.
- **`geometric_feasibility`** (reported separately):
  - patch membership per segment and the contact state;
  - patch-to-patch gap (exact when on-patch) and permitted-bone gap;
  - nearest allowed-patch distance;
  - excessive penetration;
  - invalid collision (maximum depth);
  - contact location (patch plus local s/φ/region) on each participating segment;
  - joint/boundary dependence: limiting joint, margin, and the joints within the margin of the UI bounds (not ROM).
- **`normal_compatibility`** (diagnostic):
  - metric `contact-v1/normal-opposition@1`, with its error, basis and applicability;
  - `applicable = true` only for near-contact geometry (basis `nearest_allowed_patch_points`), where it is reported as
    potential compatibility;
  - at exact on-patch contact it is flagged "NOT INFORMATIVE";
  - `independent_evidence_of_natural_contact` is always `false`;
  - `within_placeholder` compares with 30/45/40°, the versioned research placeholders, only when applicable.
- **Reproducibility.** Revision 6 (normal opposition as a check) and revision 5 (patch-centre offset as a check) are
  selected with `checks={"alignment_check": {"metric": ...}}`. Parity fixtures contain cases for revisions 7, 6 and 5.
- **Tests:** `python/tests/test_opposition_contact.py` (19) and `web/tests/oppositionContact.test.ts`.
