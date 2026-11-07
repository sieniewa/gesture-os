# Engineering handoff — M6: provenance, splay calibration, contact diagnostics r7, B002 uncertainty (2026-11-07)

Branch `m6-multi-participant`. GOS-Hand-1 unchanged (model 0.5.0, 20 finger DOFs). Ec not promoted. No hardware, no
sensing models. Opposition revision 7. **Partially complete:** the BHaM multi-participant study is blocked on credential
storage and the Phase-A recording is pending the developer. Neither is replaced by mocked results.

## Completion criteria (directive §7)
| # | item | status |
|---|---|---|
| 1 | Multi-participant BHaM study | **BLOCKED**: evidence in `docs/reports/m6-bham-access.md` (token not stored as an environment secret; tokens shared in chat are not used) |
| 2 | Trial-held-out effective-axis comparisons | B002 only (M5: C / Beff / Eeff on held-out trials and a held-out task) |
| 3 | Parameter variability and uncertainty | B002 trial-level bootstrap (`docs/reports/m6-bham-bootstrap.md`); participant-level not possible with 1 participant |
| 4 | Subject-specific MCP-splay calibration | done (`docs/reports/m6-splay-calibration.md`) |
| 5 | RGB-HJK metadata | provisional internal mapping recorded, paper-literal alternative kept, release relation verified; author clarification still open |
| 6 | Contact-normal diagnostic semantics | done (revision 7) |
| 7 | Phase-A recording and import | **PENDING** (developer capture; tooling ready since M5) |
| 8 | Python/browser parity | Python 402 passed; browser 276 passed (contact parity includes revision 7/6/5 cases) |
| 9 | Regression vs historical models | fixtures fresh; legacy v0.2 fixtures fresh; M4 migration reproduced (0 sphere mismatches, 0 revision-5 differences); RGB-HJK M5 result blocks identical after adapter@3 |
| 10 | Verified CI | GitHub Actions + clean clone (see the chat reply) |
| 11 | Recommendation on effective-axis models | below |

## RGB-HJK provenance (adapter@3)
- **Neutral IDs.** `observed_block_id` / `observed_repetition_id`; raw IDs verbatim; per-frame `paper_literal_alternative`
  (trial index, grasp category). Status PROVISIONAL_INTERNAL_MAPPING. No grasp names; no categorical grasp comparison.
- **Release.** Processed = exactly the active rows of Raw (28,111/28,111 identical in values, time and IDs).
  Version DOI 10.34740/kaggle/dsv/16123762.
- **Handedness.** 10 right-handed participants (publication): no independent left-hand validation.
- **Regression.** All M5 result blocks regenerated and identical.

## Neutral-splay calibration (S0–S3)
- **What δ is.** A constant in-plane splay offset, which is exactly a constant MCP abduction offset. With per-frame
  flexion free and abduction unobserved, δ is constrained only by the upper envelope of the included angles.
- **S1 (one δ per finger).** Reduces held-out exceedance to 0. Index: S0 LOSO 1.84° RMS / 7.4 % > 3σ → S1 0.00° / 0 %.
  But δ is pinned by near-collinear observations: index −10.75°, middle −3.25°, ring +4.5°, little +12.75°, which makes
  each finger collinear with its wrist→MCP line.
  - Every LOSO fold gives the same value.
  - Gaussian noise does not move it.
  - Trimming the top 1–5 % moves it toward 0 (index −4.75°; others 0–1°).
  - Values ≥ 179.5° occur in 2–9 of 10 subjects depending on the finger.
- **S2 (per subject).** 0/10 subjects move more than 2° from the prior: no subject-specific information is identifiable.
- **S3.** Not identifiable: one scalar envelope per finger. Not estimated.
- **BHaM B002 static** (dorsal skin markers, 13–22° out of plane): index and little splay have the same sign as the model,
  with different magnitudes; rough only.
- **Conclusion.** Keep S0. S1/S2 compensate for unobserved abduction and for estimator saturation. A defensible splay
  calibration needs abduction-resolving data (multi-view or markers).

## Contact diagnostics, revision 7 (`docs/opposition-spec.md` §11)
- **Pass/fail** is purely geometric.
- **`geometric_feasibility`:** patch membership, patch-to-patch gap, excessive penetration, invalid collision, contact
  location per segment, joint/boundary dependence.
- **`normal_compatibility`:** applicability-flagged. It is meaningful only for near-contact geometry, is flagged NOT
  INFORMATIVE at exact on-patch contact, and `independent_evidence_of_natural_contact` is always false.
- **Placeholders.** 30/45/40° remain versioned placeholders for the applicable cases.
- **Reproducibility.** Revisions 6 and 5 remain reproducible.

## B002 uncertainty (trial bootstrap, 1 participant, 19 / 24 trials)
| statistic | point | 95 % CI |
|---|---:|---|
| MCP axis inclination | 18.3° | 17.2–19.3° |
| IP axis inclination | 10.9° | 10.2–11.7° |
| MCP–IP axis angle | 12.8° | 10.7–15.3° |
| CMC k | 1.52 | 1.51–1.53 |

- Axis direction p95 deviation: MCP 1.9°, IP 1.0°.
- These are within-participant, within-session repeatability with the centres and frames fixed. They are not population
  values.
- k convention documented for cross-participant comparison: axial rotation about the functional CMC→MCP axis per radian
  of flexion about the palm normal, canonical right-hand frame, left hands reflected.

## Recommendation on effective-axis models
For **experimental** use, adopt effective axes, now the preferred representation. On B002 they cut held-out rotation error
from 8.2–8.8° (legacy structure) to 4.5–6.5°, with stable axes (≤ 1.9° trial p95). Coupled CMC axial rotation is strongly
supported for B002.

**Do not** adopt them broadly as anatomy or as a default parameter set until several participants confirm (a) inclined,
non-parallel hinges and (b) the sign and size of k. That needs the blocked multi-participant study. Keep canonical
GOS-Hand-1 and the historical Bc/Ec unchanged.

## Questions for architectural decisions
1. Credentials: will the owner store a Kaggle token as an environment secret, so the B003–B030 study can run?
2. Phase A: record sessions A and B (developer), or defer?
3. Splay: is an abduction-resolving reference source (multi-view capture or BHaM long-finger markers) acceptable as the
   next requirement before any splay change?
4. Should new experimental thumb variants carry B002-derived values as a labelled participant example only, or wait for
   population estimates?

## Next milestone (proposed)
M7: BHaM B003–B030 (after the secret is stored); Phase A; abduction-resolving splay evidence; population effective-axis
estimates.
