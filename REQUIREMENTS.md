# Requirements index

The approved requirement set is maintained by the project owner (with ChatGPT as requirements environment).
**This file indexes IDs and records how software work relates to them. It does not restate or alter the
acceptance criteria, whose detailed text has not been supplied to this repository.** When the text is provided,
add it under `docs/requirements/` verbatim with its version.

| ID group | Topic (as communicated) | Status in this repo |
|---|---|---|
| I01–I08 | Activation, gesture vocabulary, contextual routing, continuous interaction, connectivity, feedback, safety, personalisation | Approved; not yet implemented (software phase targets hand-pose foundation first) |
| NF01–NF18 | Comfort, construction, battery, thermal, durability, maintenance, reliability, software longevity | Approved; hardware NFs out of scope for software phase. Software longevity is supported by versioned schemas/spec and CI. |
| GOS-Hand-1 | Reference hand model | Approved. **v0.3.0 model is a placeholder NOT yet verified against GOS-Hand-1.** |
| GOS-Bench-1 | Reference benchmarking framework | Approved. v0.3.0 provides basic metrics (MAE, MPJPE, fingertip); full protocol pending. |
| SR01–SR12 | Sensing research & evaluation | Approved; renderer and schema are modality-agnostic to support them. |

## Product decisions honoured
Research-first modular wristband+ring architecture · five-finger tracking as Full objective · local-first control ·
hybrid activation & adaptive continuous interaction · safe cancellation, deliberate authorisation, Privacy Lock ·
user-approved recognition adaptation · no hardware selection yet.

## Known potential conflicts / open questions
- Joint DOF set (20 + 2) and thumb parameterisation (CMC flex/abd, MCP flex, IP flex) were reconstructed; confirm
  they match GOS-Hand-1.
- Metric definitions (wrist-relative MPJPE, pooled aggregation) must be confirmed against GOS-Bench-1.
