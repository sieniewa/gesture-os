# Initial business strategy (M14, hypotheses)

**What this document is:**

- An initial strategy for owner discussion, not a market study.
- Every claim is labelled:
  - **[V]** validated finding with a source;
  - **[H]** business hypothesis to test;
  - **[S]** speculative moonshot.
- Gesture OS has **no validated product capability yet**: no physical measurement, no users. The technology being
  interesting is not evidence of a market.

Competitor facts were checked on public pages on 2026-12-06 (Sources at the end). Prices vary by seller and date.

## 1. Early-adopter hypotheses

| segment | why they might adopt | evidence | first test |
|---|---|---|---|
| researchers and developers building gesture/EMG interfaces | need an open, inspectable stack: raw data, timing evidence, gate evaluators, hand-model tools | [H] research boards sell today (PiEEG-16, OpenBCI) [V], but buyers of a *software stack* are unproven | interviews; interest in a documented research kit |
| knowledge workers with heavy shortcut use | fewer interruptions for auxiliary actions (Workflow A) | [H] | sensor-free pilot (`product-experiments.md` §4) |
| creative professionals | auxiliary adjustments without tool switching (Workflow B) | [H] dedicated controllers exist, so the need is real for some [V: product category exists] | pilot vs their current controller |
| accessibility users | alternative input when touch or keyboard is hard | [H] Apple ships hand-gesture AssistiveTouch on Apple Watch [V], showing platform-level interest | partner with accessibility specialists; needs separate safety and regulatory thinking |
| XR and smart-glasses users | input without cameras or controllers | [V] Meta ships an EMG wristband with its display glasses. [H] that a platform-independent option is wanted | watch the ecosystem; not a first target (large incumbent) |

## 2. Workflows that may genuinely benefit from motor input

- [H] Auxiliary, low-bandwidth, frequent actions that interrupt a primary task: navigation, accept/dismiss, small
  adjustments.
- [H] Hands-busy or away-from-device moments: presenting, cooking, lab work, standing at a whiteboard.
- [H] Situations where cameras are unavailable, undesirable or occluded.
- **Not first:** text entry, fine pointing and anything continuous. These depend on RD3 and C0, neither demonstrated.

## 3. Competitors and substitutes

| offering | what it is | relevance |
|---|---|---|
| Meta Neural Band (with Meta Ray-Ban Display) | sEMG wristband controlling display glasses. USD 799 bundle; US launch 30 Sep 2025 [V]. Backed by a *Nature* 2025 paper on generic sEMG decoding trained on thousands of participants [V] | the strongest proof that wrist sEMG input can ship, and a well-funded incumbent with a data advantage |
| Mudra Band / Mudra Link (Wearable Devices) | wrist "neural interface" bands. Apple Watch band reported at USD 349; Mudra Link reported between USD 199 and 499 across 2025 sources [V, price unsettled] | direct small-company competitor for cross-device gesture control |
| Doublepoint (WowMouse app, developer kit) | gesture control from smartwatch IMU sensors. Free app on Wear OS and Apple Watch; developer kit announced at USD 249 for Q2 2026 shipping [V] | software-first substitute on hardware people already own; developer-kit competitor |
| Tap Strap 2 / TapXR | finger-tap wearable keyboard and mouse. USD 99 / 199 on the maker's store [V] | an alternative motor-input approach; shows the learning-curve barrier |
| Apple Watch hand gestures | pinch/clench AssistiveTouch and double tap, built in [V] | free substitute on a mass platform; sets user expectations |
| keyboard shortcuts, mice, macro pads, foot pedals, voice | conventional input | the real baseline every pilot must beat |
| camera hand tracking (XR headsets, webcams) | optical tracking | strong where cameras see the hands; weak when occluded or off-camera |

## 4. Potential competitive advantages (all [H] until shown)

- **Rigor and transparency:**
  - versioned gates, statistics plans, raw timing evidence and default-deny interaction safety (C1, E1b gate);
  - this could matter to researchers, accessibility and enterprise buyers who need auditable behaviour.
- **Device-independence:** one semantic vocabulary across computers and phones, not tied to one company's glasses or watch
  (RD5).
- **Openness for developers:** documented data formats (`emg-session@2`), evaluators and hand-model tools.
- **Not an advantage:**
  - data scale. Incumbents train on thousands of participants [V]; we have none.
  - hardware. We have no hardware of our own; G1 uses a third-party research board.

## 5. Developer / research-kit opportunity ([H], nearest-term)

- **What:** a documented research kit. Verified acquisition configuration (after G1), our recorder, timing and gate tooling,
  and the hand-model lab, possibly bundled with a third-party board.
- **Minimum evidence before offering it:**
  - G1 VERIFIED configuration with published bench results;
  - an independent safety position for the worn configuration;
  - interest from at least a handful of labs (R1 conversations are a cheap first signal).
- **Constraints:**
  - licences (pieeg-core is AGPL; we never import it);
  - non-commercial datasets never in product assets;
  - the kit is not a medical device and must not be marketed as one.

## 6. Prosumer wearable opportunity ([H]/[S], later)

Needs G2–G4 evidence:

- false activations ≤ 1 per 8 h (RD1);
- ≤ 60 s re-donning recalibration (RD2);
- comfort and battery against the NF requirements;
- a workflow users prefer (product experiments).

Competing directly with Meta or Apple on consumer hardware is [S] without a partner.

## 7. Developer SDK and integrations ([H], G3)

Only after a stable semantic vocabulary and versioned interfaces (ADR-001 S1/S2/P1). Value depends on the installed base.
The first integration should be the single receiver built for G2, not a broad SDK.

## 8. Possible future OEM licensing ([S])

Licensing interaction-safety and personalization software to wearable makers. It requires demonstrated RD1/RD2 results
and defensible IP. Not actionable now.

## 9. Manufacturing, support and compliance risks

- **Regulatory:** biopotential wearables may fall under medical-device rules depending on claims and markets. Accessibility
  or health claims raise the bar. Electrical safety of body-worn electrodes needs an independent review (already required
  for H2). Radio certification is needed for any wireless product.
- **Manufacturing:** electrodes, skin contact, sweat, sizing and durability dominate cost and returns for EMG wearables [H].
- **Support:** calibration and fit problems become support load. RD2 directly reduces it.

## 10. Data licensing, privacy and IP

- **Data licences** (`spec/datasets.json`):
  - GRABMyo and Hyser permit commercial use with attribution.
  - emg2pose, emg2qwerty, the generic-neuromotor-interface data and putEMG are non-commercial; Ninapro is uncleared. These
    never feed product assets (`data_provenance.check_manifests`).
- **Privacy:**
  - biosignals are personal (and possibly health) data;
  - local-first processing (approved product decision);
  - pseudonymous recording metadata;
  - consent versions per session;
  - recordings never in the repository.
- **IP:**
  - there is a dense patent landscape around wrist EMG input (large incumbents) [H, freedom-to-operate not assessed];
  - an FTO review is needed before product engineering;
  - our own differentiators (safety gating, evaluation methods) need an IP strategy decision.

## Minimum evidence before committing to expensive product engineering

1. **G1:** a VERIFIED acquisition configuration with raw evidence. Otherwise there is nothing to build on.
2. **RD1 + RD2 signals on people** (after H2): a credible path to ≤ 1 unintended action per 8 h and ≤ 60 s recalibration.
3. **A workflow users prefer:** Workflow A or another wins against the shortcut or controller in a pre-registered pilot.
4. **Willingness to pay or adopt** for the chosen first offering (research kit or prosumer), from at least a small set of
   real prospective users.
5. **A freedom-to-operate review** and a regulatory classification opinion for the intended claims.

Until 1–3 exist, spending should stay at research-kit scale (the USD 1,600 planning figure for G1 bench equipment remains
unapproved).

## Sources

- Meta Ray-Ban Display / Neural Band: https://about.fb.com/news/2025/09/meta-ray-ban-display-ai-glasses-emg-wristband/ ;
  https://www.tomsguide.com/computing/smart-glasses/meta-ray-ban-display-glasses-features-neural-link-price-and-availability
- Kaifosh & Reardon, *Nature* 645, 702–711 (2025), doi:10.1038/s41586-025-09255-w:
  https://ideas.repec.org/a/nat/nature/v645y2025i8081d10.1038_s41586-025-09255-w.html
- Mudra: https://uploadvr.com/mudra-link-is-a-200-meta-neural-wristband-alternative-for-any-device ;
  https://mixed-news.com/en/mudra-link-499-emg-wristband-bluetooth-hid-xreal-rokid/ ;
  https://newatlas.com/wearables/mudra-band-gesture-control-wristband-apple
- Doublepoint: https://techcrunch.com/2025/01/09/doublepoint-launches-free-apple-watch-app-to-control-devices-with-hand-gestures ;
  https://gamesbeat.com/?p=311978
- Tap: https://shop.tapwithus.com/products/tapwithus-tap-strap-2-wearable-keyboard-mouse-air-gesture-controller ;
  https://www.tapwithus.com/product/tap-xr
- Apple Watch AssistiveTouch: https://support.apple.com/en-us/HT212760
- PiEEG-16 listing: https://www.elecrow.com/pieeg-16.html
