# Safety and power architecture for the E1 rig (M9)

**Status: proposal for review.** Nothing may contact a person until the chosen design has passed the review in §6.
This is engineering guidance for a passive-recording research rig, not a regulatory assessment. Standard limits quoted here
come from secondary sources and must be verified against the current editions before sign-off.

## 1. Hazards
| hazard | source | control |
|---|---|---|
| Electric shock / leakage current through the participant | mains-connected PC or charger galvanically linked to electrodes; insulation failure; bias/DRL fault | battery-only acquisition while worn; data via radio or isolated USB; laptop on battery; leakage measurement; current-limited bias |
| Unintended current injection | lead-off detection / impedance check excitation, misconfigured firmware | no stimulation features; lead-off excitation off during wear or at the lowest setting; firmware config logged in session metadata |
| Burns / heat | battery, regulators, radio | skin-contact surfaces ≤ 41 °C (conservative design limit; verify the standard's applied-part table); thermal check during a 60 min bench run |
| Battery fire | Li-ion damage, over-charge | protected cells (PCM), fuse/PTC, no charging while worn (interlock), charge outside the band, damaged cells discarded |
| Skin irritation / allergy / infection | electrode materials, gel, pressure, reuse | single-use gel electrodes; gold-plated or medical stainless steel dry contacts; cleaning/disinfection between participants; skin checks before/after; band pressure check |
| Mechanical | strap too tight, sharp edges | adjustable strap, rounded edges, maximum wear time per block with breaks |
| Unintended computer actions | false recognitions | action dispatcher disabled by default; only non-destructive allow-listed commands in E1b; activation + clutch + refractory; safe stop ≤ 100 ms (A6) |
| Data/privacy | recordings, video | pseudonymised IDs, recordings outside the repository, consent records, research vs product manifests |

## 2. Electrical architecture (all designs)
```
participant ── electrodes ── AFE + MCU + IMU (battery-powered, floating) ── radio (BLE / WiFi / proprietary) ── host PC
                                              └── (bench only) USB ── USB isolator ── host PC on battery
```
- **Body-side electronics are battery-powered and floating.** No mains-derived supply is connected while electrodes are on the skin.
- **Data paths cross an isolation barrier.** Radio counts as one, or a USB digital isolator. Component isolators (e.g.
  ADuM4160: 5 kVrms withstand per a distributor listing) are not a certified medical isolation system, which is why the
  host laptop is also used on battery during body contact.
- **Charging is impossible while worn.** The charge connector is inaccessible on the band, or an interlock disables the AFE.
- **Bias/DRL** uses series current limiting so a single fault cannot drive more than tens of µA into the body (component
  values verified in the review).
- **Leakage limits.** Secondary sources give IEC 60601-1 Type BF patient-leakage limits of 100 µA in normal condition and
  500 µA in single fault (DC 10 µA). Type CF, for cardiac contact, is 10 µA / 50 µA. Design target: measured patient leakage
  well below the CF figures in normal condition, verified with a leakage tester by a qualified person.

## 3. Design-specific evidence
| design | safety evidence required before first wear |
|---|---|
| A (certified research system) | vendor documentation (classification, declaration of conformity, instructions for use) reviewed; used strictly per instructions |
| B (open board) | battery-only operation; radio link only; leakage measurement of the assembled rig (board + leads + band); bias current-limit check; firmware configuration (no excitation) recorded |
| C (custom) | design review (schematic, layout creepage/clearance, bias limiting, battery protection); insulation and leakage testing; thermal test; firmware review; only then developer-only wear |

## 4. Power budget (engineering estimates, to be measured)
| block | estimate | notes |
|---|---|---|
| 16-ch AFE (2× ADS1299 class) | 10–20 mW | datasheet-class figure; verify at the chosen rate |
| MCU + BLE streaming ~0.8 Mbit/s | 15–40 mW | depends on connection interval and TX power |
| IMU at 400 Hz | 1–3 mW | |
| Total | ~30–65 mW | a 500 mAh, 3.7 V cell (1.85 Wh) would last roughly 28–60 h; a full 8 h study day plus margin is comfortable |
Measured values go into the session metadata (`device.power_mw`) during E1a.

## 5. Procedural rules (E1a/E1b/E1c)
1. Developer-only until E1a sign-off; participants only after consent, privacy review and any applicable ethics approval (E1c).
2. Exclusion (conservative): active implanted electronic devices, skin conditions or wounds at the wrist, known electrode/gel
   allergy.
3. Before each session:
   - laptop unplugged from mains;
   - acquisition on battery;
   - visual inspection of leads and band;
   - skin check.
4. Stop immediately on discomfort, heat, irritation or any equipment anomaly; log the event.
5. External actions are only enabled in E1b, only for allow-listed non-destructive commands, with a physical/keyboard stop.

## 6. Review and sign-off (decision needed)
A named, qualified reviewer (electrical safety, biomedical engineering) signs off on:
- the chosen design and its documentation;
- the leakage test report (B/C);
- the thermal check;
- the procedural rules.

The sign-off record is stored with the E1 protocol.
