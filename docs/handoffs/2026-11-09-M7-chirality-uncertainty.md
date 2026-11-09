# Engineering handoff — M7: BHaM chirality, uncertainty model, population priors (2026-11-09)

Branch `m7-chirality-uncertainty`. GOS-Hand-1 unchanged (model 0.5.0, 20 finger DOFs). Ec not promoted. No hardware, no
sensing models. Evidence level of every BHaM result: **R1**. **Phase-A: PENDING** (no recordings supplied; nothing mocked).

## Completion criteria (directive §7)
| # | item | status |
|---|---|---|
| 1 | Hand-side evidence for all 28 participants | **done**: per-participant adjudication table, `docs/reports/m7-bham-handside.md`; 28 high + 1 medium confidence (B016: one torso marker missing), 0 unresolved |
| 2 | Impact of the chirality correction on signed k and fit | **done**, `docs/reports/m7-bham-chirality.md`: only the sign of k changes (12/12); all reflection-invariant quantities and hinge fits unchanged (≤ 1e-6°) |
| 3 | Empirical uncertainty model | **done**, `docs/reports/m7-bham-population.md` §1–2: U1–U9, which are estimable and which are not |
| 4 | Population priors with uncertainty | **done (experimental)**, `spec/priors/thumb_effective_axes_bham_m7.json` |
| 5 | Held-out-participant C / Beff / Eeff | **done**, 28 participants, §4 of the population report |
| 6 | Abduction-resolving splay feasibility | **done**, `docs/reports/m7-splay-feasibility.md`; S0 unchanged |
| 7 | Phase-A recordings | **PENDING**; workflow `tools/phase_a.py`, `docs/phase-a-workflow.md` |
| 8 | Legacy numerical compatibility | fixtures fresh; legacy v0.2 fixtures fresh; canonical spec untouched; M6 outputs archived, not overwritten |
| 9 | Python/browser parity and tests | Python **428 passed**; browser **276 passed**; typecheck and build OK |
| 10 | GitHub Actions + clean checkout | runs #56 (push) and #57 (pull_request) success; fresh clone of the branch: Python 428 passed, fixtures fresh, browser 276 passed |
| 11 | Roadmap and promotion recommendation | below; `ROADMAP.md` |

## 1. Chirality (P0)
- **Evidence hierarchy.** E1 explicit per-recording field: none exists (HDF5 attributes, dictionary, collection notes;
  `Handedness`/`Dominant_Hand` = dominance). E2 anatomical label arrangement in the ORIGINAL export: arm next to the torso
  marker labelled Right/Left (label-based, reflection-invariant) + static hand chirality (thumb and fingers palmar in the
  right-hand construction) + a body triple product confirming a right-handed lab frame. E3 motion cues (task-median palmar
  offset in the moving palm frame) can only lower confidence. Dominance is compared, never used to decide.
- **Result.** 25 right, 4 left (B009, B011, B018, B022); matches dominance for all 29 participants with data. Not forced: the
  count was derived from the markers.
- **Export convention found.** Filtered = proper rotation of Original for right arms; for B009/B011/B022 it is a reflection
  (det −1) with torso labels Left↔Right swapped (0.5 mm residual). Left arms are presented as right arms (the single right-arm
  OpenSim model is consistent with this). All Filtered data therefore have right-hand chirality; none is reflected again.
- **M6 defect.** The M6 cue compared task positions with the static trial's palm frame; the hand is re-placed between trials,
  so the sign followed placement. 12 participants were reflected wrongly (B002, B003, B008, B011, B014, B020, B022, B024, B025,
  B028, B029, B030). Regression test included.
- **Polar vs axial.** Tests with independently specified left/right hands (anatomical descriptions, motions defined by where
  anatomical points move): hinge axes are recovered as canonical axial vectors after reflecting POINTS; k is preserved by the
  explicit reflection and flips if the reflection is skipped or doubled (the M6 failure mode).
- **Signed k (resolved participants only).** Negative in **28/28**, median **−1.05** (participant-bootstrap CI −1.11 … −0.88);
  right −1.01 (n 25), left −1.16 (n 3). Random effects μ −0.97, τ 0.22. k < 0 = the metacarpal's palmar face turns ulnar as
  the CMC flexes (pronation with flexion). Structure-dependent: FreeK −0.73 (27/28 negative after canonicalising its axis
  sign gauge).
- **Solver issue found and fixed.** The M5/M6 k solver (single start at 0.5, unbounded) stopped in aliased |k| ≈ 3–11
  minima with HIGHER training cost for 7 participants (e.g. B014: k 5.57 / 2.14° vs −1.08 / 1.77°). M7 uses an opt-in robust
  fit (multi-start, |k| ≤ 3); the default is kept for historical reproduction.

## 2. Uncertainty model (P0)
| component | estimable? | result |
|---|---|---|
| U1 marker noise | yes (static, frame differences) | ~0.07–0.09 mm (B002); static total sd ~3 mm is postural sway |
| U2 skin sliding vs bone | **no** (no co-registered bone reference) | propagated as assumed 1 mm/1° and 3 mm/3° scenarios |
| U3 cluster non-rigidity | yes | 0.3–2.1 mm excess RMS during movement (B002) |
| U4/U5 centres, axes | yes (trial bootstrap with recomputation) | centres p95 ≤ 2.2 mm, axes ≤ 1.9° (B002) |
| U6 trial-to-trial | yes | within-participant sd: inclinations 0.3–0.8°, k 0.02 (geometry fixed) |
| U7 session-to-session | **no** (one session) | — |
| U8 participant-to-participant | yes | τ: MCP incl 6.4°, IP incl 5.5°, MCP–IP 5.8°, k 0.22 — dominates every within-participant term |
| U9 model structure | partly | k(K) vs k(FreeK) median 0.34; solver bias on synthetic known k ≈ 0.04 |

**B002 interval.** M6 method −1.53 … −1.52 → recomputed geometry −1.76 … −1.58 → + noise + 1 mm/1° sliding −1.94 … −1.46
(sd 0.13, ~26× the M6 sd). B024 is bimodal under trial resampling (k not always identifiable per participant). The assumed
3 mm/3° sliding scenario moves individual inclinations by ~10° but the MCP–IP separation by only ~1.5–3°.

## 3. Priors and held-out-participant comparison
- **Prior** (`spec/priors/thumb_effective_axes_bham_m7.json`, EXPERIMENTAL): centre = parameter median (mcp_tilt 17.0°,
  mcp_incl 18.3°, ip_tilt 22.6°, ip_incl 9.7°) in each participant's functional frame, a valid joint configuration implying
  MCP 18.3° / IP 9.7° / MCP–IP 10.1° (the marginal medians 17.3 / 12.7 / 11.1° are not jointly realisable); full covariance
  (sd 14 / 9 / 16 / 9°); |k| 1.05 (IQR 0.85–1.12); signed k −1.05 PROPOSED; lengths 52.2 / 34.9 mm; B002 only as a labelled
  example profile.
- **Held-out participants (28; population from the others only).** Held-out task RMS: C 8.60°, Beff-pop 8.19°, Beff-map 7.93°,
  Beff 5.67°, Eeff 4.52°; CMC K0 3.84°, K-pop 2.21°, K 2.44°.
  - Population axes alone do not reliably beat C (+0.41°, CI −0.78 … +1.48): the effective-axis gain comes from
    per-participant calibration (C − Beff +2.93°, 27/28).
  - Eeff < Beff for 28/28, but Eeff adds a per-frame DOF; this is not evidence of a generalisable structure. **Beff stays the
    primary comparator.**
  - A fixed population signed k beats no coupling on the held-out task for 28/28 (+1.63°, CI +1.17 … +2.11) and equals an
    individually fitted k there (−0.23°, CI −0.54 … +0.09): **the signed coupling generalises**.

## 4. Splay
BHaM observes index lateral motion (26° range) but it is coupled with out-of-plane motion in the marker lines (|r| 0.92).
Splay offset vs MCP abduction is a gauge; rest angles vary between participants by 8–13° (sd); an assumed 2 mm placement error
moves them 5–8°. No session repeat. **S0 unchanged.** The RGB-HJK envelope is not used.

## 5. Phase-A
Workflow ready and tested on synthetic detections: private storage outside the repo (refused inside), notes → annotations,
MediaPipe detection, quality/occlusion report, palm-frame conversion, canonical fit, unobservable-joint list (null in the Hand
Lab export), A/B comparison against within-session repeatability. **PHASE-A PENDING.**

## Limitations
- R1 throughout: skin markers, no bone reference, one session per participant; uncertainty propagated for 3 participants only.
- Skin-sliding magnitudes are assumptions. Population τ is from 28 participants, mostly right hands (3 left in the analysis).
- k depends on the CMC structure; its anatomical meaning is model-relative.

## Architecture decisions
- BHaM hand side only from `web/samples/m7_bham_handside.json`; analysis input never re-reflected.
- Robust k solver opt-in (historical results reproducible with the default).
- Priors live in `spec/priors/` (experimental), never in the canonical spec.

## Recommendation (model promotion)
No promotion. Keep GOS-Hand-1 canonical. For experimental thumb variants: Beff-type effective axes with the M7 prior as the
calibration starting point and per-participant calibration; coupled CMC with the population signed k as a prior (pending your
approval of the signed-k prior). Do not promote Eeff or Ec.

## Questions for ChatGPT
1. Approve the signed CMC coupling prior (k ≈ −1.05, τ 0.22) for experimental variants?
2. Accept "population prior + short per-participant calibration" as the thumb calibration strategy (LOPO result)?
3. Which observation should constrain thumb MCP abduction before any Eeff decision?
4. Should the product feature layer (product note §3) be specified as part of GOS-Bench-1?

## Next milestone
See `ROADMAP.md` M8 (Phase-A recordings, prior decisions, calibration protocol, feature layer).
