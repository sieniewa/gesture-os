# Requirements index

The approved requirement set is maintained by the project owner (with ChatGPT as requirements environment).
**This file indexes IDs and records how software work relates to them. It does not restate or alter the
acceptance criteria, whose detailed text has not been supplied to this repository.** When the text is provided,
add it under `docs/requirements/` verbatim with its version.

| ID group | Topic (as communicated) | Status in this repo |
|---|---|---|
| I01–I08 | Activation, gesture vocabulary, contextual routing, continuous interaction, connectivity, feedback, safety, personalisation | Approved; not yet implemented (software phase targets hand-pose foundation first) |
| NF01–NF18 | Comfort, construction, battery, thermal, durability, maintenance, reliability, software longevity | Approved; hardware NFs out of scope for software phase. Software longevity is supported by versioned schemas/spec and CI. |
| GOS-Hand-1 | Reference hand model | Approved. 0.4.0 implements the simplified 20+2 DOF baseline with LEGACY uncalibrated geometry; ROM and thumb axes UNDECIDED. |
| GOS-Bench-1 | Reference benchmarking framework | Approved. 0.4.0 implements proposed v1 metrics (approval pending) next to the preserved legacy metric. Existing targets (fingertip ≤ 25 mm, joint MAE ≤ 15°, finger ID ≥ 95 %) are not yet encoded as pass/fail. |
| SR01–SR12 | Sensing research & evaluation | Approved; renderer and schema are modality-agnostic to support them. |

## Product decisions honoured
Research-first modular wristband+ring architecture · five-finger tracking as Full objective · local-first control ·
hybrid activation & adaptive continuous interaction · safe cancellation, deliberate authorisation, Privacy Lock ·
user-approved recognition adaptation · no hardware selection yet.

Per-item decision status: `docs/DECISIONS.md`.

## Known potential conflicts / open questions
- 4-DOF thumb with legacy geometry has no natural tip-to-tip pinch (see `docs/reports/m1-thumb-opposition.md`).
- Proposed v1 metrics and PCK/AUC thresholds are new definitions, not approved acceptance criteria.
- Sensing-accuracy metrics are kept separate from the accidental-command requirement (≤ 1 unintended external action / 8 h).
