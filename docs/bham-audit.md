# BHaM suitability and licensing audit (M4)

**Status:** audit of files actually inspected on 2026-11-07. Evidence for statements is listed inline. Nothing here is a
validation result. A small adapter exists (`python/gesture_os/datasets/bham.py`, `bham-adapter@1`), tested on a committed
60-frame subset.

## 1. Source, version, licence

| item | finding | how verified |
|---|---|---|
| Host | Kaggle `maximilliantdiaz/bham-biomechanics-hand-modeling-dataset`, doi:10.34740/kaggle/ds/7895310 | Kaggle API metadata |
| Licence | **CC BY 4.0** (attribution; no non-commercial clause) | Kaggle API `licenses` field |
| Description | preprint doi:10.1101/2025.08.21.671503; Scientific Data 2026 doi:10.1038/s41597-026-06939-4 per directive | Kaggle `userSpecifiedSources`; article not retrieved (nature.com answered HTTP 429) |
| Version | files created 2026-02-08, update frequency "never" | Kaggle file listing |
| Volume | `BiomechanicsDataset.hdf5` **97.6 GB** (single file) + small CSVs, 30 OpenSim models | Kaggle file listing |
| Commercial use | permitted by CC BY 4.0 with attribution. Article/preprint licences not checked. Participant attributes include quasi-identifiers. | — |

## 2. What is recorded (inspected)

- 30 participants (B001–B030), each with up to 45 task groups. The collection notes advise against analysing **B001**
  (no true maximal efforts), and they list per-participant marker and EMG issues.
- **Hand tasks** (TaskNamingConvention + HDF5 groups):
  - Thumb range of motion: `RoM_Th_FE`, `RoM_Th_ABAD_Palmar`, `RoM_Th_ABAD_Radial`, `RoM_Th_Opp_Tip` (tip to little-finger tip),
    `RoM_Th_Opp_Base` (tip to little-finger base).
  - Index range of motion: `RoM_Ind_FE`, `RoM_Ind_ABAD`.
  - Isometric tip pinch, lateral pinch, jar grasp, jar twist and index flexion, at 100 % and 50 % MVC.
  - `Static_Calibration`.
- **Per task:** `JointAngles/OriginalTrajectories` (Vicon c3d markers), `JointAngles/FilteredTrajectories` (gap-filled,
  filtered, rotated), and `JointAngles/InverseKinematics` (OpenSim 4.4, 49 coordinates, degrees). Also EMG (3 kHz) and
  forces where applicable. Motion capture runs at **100 Hz**. `TrialBounds` mark the repetitions (for example 7 trials in
  `RoM_Th_Opp_Tip`).
- **Markers** (mm): 48 in total, 31 on the hand.
  - Metacarpal markers: 2ProxMC–4ProxMC, 2DistMC–5DistMC.
  - Thumb clusters: 1MC1–6 (metacarpal), 1Prox1–3, 1Dist1–3.
  - Long fingers: **one marker per phalanx** (nProx, nMed, nDist).
- **IK coordinates** relevant to GOS-Hand-1: `cmc_flexion`, `cmc_abduction`, `mp_flexion`, `ip_flexion`, and
  `{2..5}mcp_flexion`, `mcp_abduction`, `pm_flexion`, `md_flexion`.
- **Participant attributes:** age, sex, race, height, weight, arm and hand dimensions, handedness, pinch and grasp
  strengths, MRI date. The adapter keeps only handedness and hand length/width.

## 3. Joint-angle definitions vs GOS-Hand-1

The IK angles are coordinates of the **ARMS hand model** (combined with MoBL-ARMS), scaled per subject
(`OpenSimModels/BHaM_Bxxx_Scaled.osim`). Its thumb CMC uses its own (oblique) axes; GOS-Hand-1's CMC axes are idealised
and uncalibrated. Consequences:

- Coordinates are **label-comparable, not axis-identical**. They are stored as `derived_angles` with status
  `LABEL-COMPARABLE, AXES DIFFER`, never as GOS joint angles.
- A quantitative axis comparison has to go through **markers** (or the scaled .osim joint frames), not through angle
  values. The models are on Kaggle (1.3 MB each), but the generic model and joint definitions were not inspected in this
  session.

## 4. Data quality observed (participant B002, 10 hand tasks)

| task | IK frames | notable |
|---|---:|---|
| RoM_Th_FE | 1513 | ip_flexion −20…121°, mp_flexion −21…45° |
| RoM_Th_ABAD_Palmar | 1292 | cmc_abduction −28…12° |
| RoM_Th_Opp_Tip / _Base | 1614 / 1536 | cmc_flexion −18…21°, mp_flexion up to 53°, ip_flexion up to 79° (base) |
| RoM_Ind_ABAD | 1555 | **thumb cmc_flexion −131°, cmc_abduction −132° during an index task: IK artefact** |
| Isometric_LP_50MVC / TP_50MVC | 8023 / 6994 | 26–29 % of hand-marker samples missing in the "filtered" trajectories — **corrected in M5:** these are whole long-finger markers (middle/ring/little phalanges, e.g. 3Prox, 3Med, 4Med) missing for the entire task; all thumb-cluster, palm and wrist markers are present in every frame |

Markers are skin-mounted (soft-tissue artefact) and are not joint centres. The IK output is a model fit. Neither
measurement uncertainty nor IK marker residuals were found in the files inspected. **Therefore BHaM is classified R1
until an uncertainty statement is available (R2 candidate).** It must not be treated as perfect ground truth.

## 4b. M5 corrections and additions (participant B002)

- **Recorded hand.** The hand recorded for B002 is the LEFT hand: during opposition the distal thumb moves dorsally in a
  right-hand construction. The M5 study converts it to the canonical right hand by the explicit reflection
  diag(−1,1,1), never by a rotation.
- **Filtered vs original trajectories.** The filtered trajectories are the original marker data in a frame rotated by
  180° (the dictionary says "rotated"). After one rigid alignment per task they agree with the originals to about
  0.5 mm RMS.
- **Original export marker lists.** Each original export carries its own marker list: absent markers, and unlabelled
  points `*48…` in the isometric tasks. The adapter maps markers by name, never by column position.
- **Functional thumb-axis study:** `docs/reports/m5-bham-thumb.md`.

## 5. Suitability

| use | suitability | why |
|---|---|---|
| Thumb ROM envelopes (descriptive) | **good** | dedicated thumb ROM tasks, 30 participants, 100 Hz |
| Validating CMC axis **directions** | **promising, needs work** | thumb metacarpal cluster (6 markers) and phalanx clusters (3 each) allow functional axis estimation from markers (for example SCoRE/SARA-type methods); requires the scaled-model joint frames and an uncertainty model |
| Validating MCP/IP hinge axes of the thumb | promising | 3-marker clusters on the proximal and distal phalanges |
| Long-finger MCP/PIP axes | weak | one marker per phalanx: segment orientation is underdetermined from markers alone |
| Contact / pinch geometry | limited | isometric pinch tasks exist but there are no contact observations, and large marker gaps |
| GOS landmark comparison | not direct | markers are not the MediaPipe 21 landmarks |

## 6. Recommendation

1. Use BHaM as the second external source, for the thumb only, starting with `RoM_Th_*` of the participants without
   collection-note issues. Estimate functional CMC and MCP axes from the clusters, and compare them with the
   effective-axis parameters (`docs/effective-axis-spec.md`).
2. Before any R2 claim, obtain or estimate marker and IK uncertainty (IK marker residuals, static-trial repeatability).
3. Keep the 97.6 GB file remote: read per participant and task via HTTP range requests, as done for B002.

## 7. Hand side and export conventions (M7 audit)

- **No per-recording hand-side field** exists in the HDF5 attributes, `DataHeaderDictionary.xlsx` or the collection notes;
  `Handedness` / `Dominant_Hand` describe dominance only.
- **Recorded side from the data** (Original export, `gesture_os/datasets/bham_handside.py`): arm next to the torso marker
  labelled Right/Left, static hand chirality in a right-handed lab frame (body triple product check), motion cues in the
  moving palm frame. Result: 25 right, 4 left (B009, B011, B018, B022) = dominance for all 29 participants with data.
- **FilteredTrajectories of left arms are mirrored**: for B009/B011/B022 the Filtered export is a reflection (det −1) of the
  Original with the torso labels Left↔Right swapped (0.5 mm residual); right arms are a proper rotation. All Filtered data
  thus have right-hand chirality (consistent with the single right-arm OpenSim model, `OpenSimModels/BHaM_<id>_Scaled.osim`,
  scaled from `Static_Calibration_transformed_6hz.trc`). The dictionary describes Filtered only as "gap filled, filtered, and
  rotated"; the mirroring is undocumented and was established from the data.
- **M6 consequence**: the M6 hand-side cue (task positions against the static trial's palm frame) was placement-dependent and
  reflected 12 participants wrongly; M6 aggregate outputs are archived as `*_M6_PRE_CHIRALITY_AUDIT`. See
  `docs/reports/m7-bham-handside.md` and `m7-bham-chirality.md`.
