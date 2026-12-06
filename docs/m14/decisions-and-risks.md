# Prioritized decisions and biggest risks (M14)

## Decisions, in priority order

| # | decision | type | owner of decision | blocks | engineering recommendation |
|---|---|---|---|---|---|
| 1 | Send R1–R4 now (or authorize sending) | execution | owner | everything physical (G1) | send R2 first; R1 and R4 in parallel (`outreach.md`) |
| 2 | Share your city/region so labs and reviewers can be shortlisted | execution | owner | R1, R4 recipients | yes; only the region is needed |
| 3 | Acquisition authorization after verified quotes (PiEEG-16 bench path vs borrowed research system) | commercial / technical | owner | H1 | prefer a loan (F4-quality data, no spend). Buy PiEEG-16 only if R2 confirms test-point access and a workable clock topology |
| 4 | Engage an independent safety reviewer | safety | owner | H2 | start the conversation now; lead times are long |
| 5 | Approve ADR-001 deferrals (Q1, S1, S2, P1, M1 introduced only when their generation needs them) | architecture | architect | none now | approve; avoids premature frameworks |
| 6 | Adopt generations G0–G5 alongside milestones (`generations.md`) | roadmap | owner + architect | planning | adopt; no dates |
| 7 | First target segment and offering (research kit first vs prosumer) | commercial | owner | G2/G3 focus | research/developer kit first ([H]); prosumer only after RD1/RD2 and workflow evidence |
| 8 | Run the sensor-free Workflow A pilot (developer self-pilot first) | product | owner | V1 choice | yes, cheap; results labelled "simulated recognition" |
| 9 | Semantic vocabulary (activate/select/navigate/adjust/confirm/cancel) as the candidate S1 contract | architecture / product | architect | G3 | keep as candidate until Workflow A/C results |
| 10 | Freedom-to-operate review and IP strategy | commercial / legal | owner | product engineering | before any product engineering spend |
| 11 | Regulatory positioning (research kit, not a medical device; claims policy) | compliance | owner | any external offering | decide before offering a kit |
| 12 | Pending M13 questions (U1 ICC floor, C1 caps/rates, U1 minimum participants, 600 s sustained length, 120 s arm-raised ceiling) | statistics / safety | architect | E1 registration | see M13 handoff |

## Biggest risks

**Technical:**

| risk | likelihood / impact | mitigation |
|---|---|---|
| PiEEG-16 inter-chip timing unusable (separate clocks, or phase varying per restart beyond correction) | plausible (CLK_EN = 0 on both chips in vendor code) / high | R2 questions; sync verdicts; per-restart criteria; fallbacks F3/F4 |
| board noise or dropouts inadequate for sEMG at 2 kHz × 16 ch | unknown / high | T1–T14 before any wear; a borrowed research system as reference |
| no patient isolation on PiEEG-16 | certain / high for wear | battery-only; independent review S12.1; no body contact before H2 |
| test points inaccessible → timing cannot be measured | unknown / medium | ask in R2; no analyser purchase before confirmation |

**Scientific:**

| risk | likelihood / impact | mitigation |
|---|---|---|
| false activations in daily life far above 1 per 8 h | likely, given replay results (≈ 30× in replay) / decisive | C1, default-deny, revision-5 U1 with background exposure; may limit use to explicit-mode sessions |
| re-donning needs more than 60 s calibration or fails for many users | plausible / high | RD2 study; profile persistence |
| finger-level bandwidth not recoverable from our layout | plausible / medium (not needed for V1) | RD3 only after G1; V1 does not depend on it |
| small-sample evidence (one developer, few participants) over-interpreted | likely / medium | registered plans, participant-aware intervals, explicit evidence levels |

**Business:**

| risk | likelihood / impact | mitigation |
|---|---|---|
| no workflow where users prefer gesture input | plausible / decisive | sensor-free pilot first; kill criteria in `product-experiments.md` |
| incumbents (Meta's shipped sEMG band, Apple built-in gestures) set expectations and own platforms | certain / high | differentiate on device-independence, transparency and safety; research-kit niche first |
| data scale gap vs incumbents | certain / high for generic models | personalization (RD2) and small, reliable vocabularies instead of generic large models |
| IP / FTO conflicts in wrist EMG input | unknown / high | FTO review before product spend |
| regulatory classification if health or accessibility claims are made | possible / high | claims policy; research-kit positioning |
