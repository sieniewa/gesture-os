# Engineering handoff — M6: provenance, splay calibration, contact diagnostics r7, B002 uncertainty (2026-11-07)

Branch `m6-multi-participant`. GOS-Hand-1 unchanged (model 0.5.0, 20 finger DOFs). Ec not promoted. No hardware, no
sensing models. Opposition revision 7. **Status:** the BHaM multi-participant study is DONE (28 usable participants), after the
Kaggle token was stored as an environment secret through the secure form; the Phase-A recording is still pending the
developer (no mocked results).

## Completion criteria (directive §7)
| # | item | status |
|---|---|---|
| 1 | Multi-participant BHaM study | **done**: 28 usable participants (B002–B030; B001 not recommended by the dataset notes, B018 has no usable static calibration), `docs/reports/m6-bham-multi.md`, per-participant reports in `docs/reports/bham/` |
| 2 | Trial-held-out effective-axis comparisons | every participant: C / Beff / Eeff on held-out trials and a held-out task; CMC K0/K/Free/FreeK |
| 3 | Parameter variability and uncertainty | per participant: trial-level bootstrap; across participants: participant-level bootstrap of the mean; n participants and trials reported |
| 4 | Subject-specific MCP-splay calibration | done (`docs/reports/m6-splay-calibration.md`) |
| 5 | RGB-HJK metadata | provisional internal mapping recorded, paper-literal alternative kept, release relation verified; author clarification still open |
| 6 | Contact-normal diagnostic semantics | done (revision 7) |
| 7 | Phase-A recording and import | **PENDING** (developer capture; tooling ready since M5) |
| 8 | Python/browser parity | Python 402 passed; browser 276 passed (contact parity includes revision 7/6/5 cases) |
| 9b | Hand side | recorded hand varies by participant (12 left, 16 right); two independent cues; disagreements flagged |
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

## BHaM across participants (`docs/reports/m6-bham-multi.md`; R1; n = 28)
| statistic | median (IQR) | mean (95 % participant-bootstrap CI) |
|---|---|---|
| MCP axis inclination to proximal bone | 17.3° (13.5–23.9) | 18.1° (15.1–21.3) |
| IP axis inclination | 12.7° (8.9–17.4) | 12.9° (10.6–15.3) |
| MCP–IP axis angle | 11.1° (8.7–15.0) | 12.3° (9.9–14.9) |
| CMC coupled axial \|k\| | 1.05 (0.85–1.14) | 1.35 (0.91–1.97) |
| functional metacarpal / proximal phalanx length | 52.2 / 34.9 mm | legacy model 36 / 27 mm |

**Held-out model comparison** (identical observations per participant; held-out task RoM_Th_Opp_Base):
- Beff beats the legacy structure C in **27/28**, by 2.93°
  (95 % CI 2.21–3.72).
- Eeff beats Beff in 28/28, by 1.16°. Eeff has 2 extra axis
  parameters plus an extra DOF per frame, and it never improves the IP (0/28), so part of its gain is flexibility.
- CMC coupling (K) beats K0 in **25/28**, by 1.37°.

**Generalisation of B002.** B002's MCP 18° / IP 11° / MCP–IP 12.7° lie inside the population range: inclined, non-parallel
hinges generalise. Individual values vary widely (MCP inclination 4–36°), so they must stay participant-specific.

**Open chirality issue.** The SIGN of k is fully confounded with the detected recorded side: left-detected and reflected
hands 12/12 positive, right-detected hands 14/16 negative, with similar |k|. A synthetic end-to-end mirror test passes, so
the pipeline is chirality-consistent and the conflict lies in determining the recorded side from the data: static
thumb-cluster position and motion cues disagree for the left-detected group. Signed k is therefore not compared across
participants. All reflection-invariant results above are unaffected.

**Data issues.**
- Recorded hand varies (12 left, 16 right). Cue disagreements: B006, B015, B016, B019, B029 (decided by the stronger cue).
- B004, B011 and others have no TrialBounds: split into 6 contiguous pseudo-trials.
- B022: task-specific marker lists, mapped by name. B023: original/filtered frame-count mismatch, comparison skipped.
- B018: no usable static calibration, excluded.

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
**Adopt broadly for experimental thumb models** (multi-participant evidence, R1):
- inclined, non-parallel MCP/IP hinges beat the legacy structure on held-out data in 27/28 participants;
- CMC coupled axial rotation helps in 25/28.

Use **participant-specific calibration**: individual values vary widely. Population medians (MCP ≈ 17°, IP ≈ 13°,
MCP–IP ≈ 11°, |k| ≈ 1.05) may serve as priors, not as fixed anatomy.

**Do not** promote to canonical:
- the sign of k is unresolved (chirality issue);
- the data are skin-marker R1 without an uncertainty model;
- Ec's extra DOF gains partly through flexibility.

Canonical GOS-Hand-1 and the historical Bc/Ec stay unchanged.

## Questions for architectural decisions
1. BHaM chirality: accept "signed k not comparable until the recorded-side question is resolved" (|k| only), or require an
   independent hand-side source (e.g. a dataset-author statement or video) before any k prior is set?
2. Phase A: record sessions A and B (developer), or defer?
3. Splay: is an abduction-resolving reference source (multi-view capture or BHaM long-finger markers) acceptable as the
   next requirement before any splay change?
4. Should new experimental thumb variants carry B002-derived values as a labelled participant example only, or wait for
   population estimates?

## Next milestone (proposed)
M7: resolve the BHaM recorded-side/chirality question; marker-uncertainty model (static repeatability, cluster RMS); effective-
axis priors from the 28-participant medians in experimental variants; Phase A; abduction-resolving splay evidence.
