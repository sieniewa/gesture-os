# E1 hardware and acquisition requirements (M9)

Scope: a **research rig** for E1 (wrist sEMG + IMU), not a product. Evidence type per requirement:
- M = measured (this repository or a cited study);
- S = source document (datasheet/standard via secondary source);
- E = engineering estimate.

Requirements marked **verify** must be confirmed against the primary document before procurement.

## 1. Signals and channels
| id | requirement | value | rationale | type |
|---|---|---|---|---|
| H1 | Electrode arrangement | **two rings around the distal forearm/wrist, 8 electrodes per ring (16 monopolar), ring centre-to-centre 20 mm**, + 1 reference (bony site, e.g. ulnar styloid) + 1 bias/driven-right-leg electrode | M9 audit: monopolar/ring-CAR recordings were far more robust across days (≈ 71–75 %) than 6 bipolar pairs (≈ 53–56 %). Bipolar and CAR can be derived offline from monopolar data, but not the reverse. 20 mm matches GRABMyo ring spacing and the SENIAM bipolar spacing proposal | M (audit) + S |
| H2 | Recording mode | **monopolar vs common reference**, with the hardware able to also record true differential pairs for a comparison block | dry-electrode common-mode interference may make monopolar recording noisy; E1a must compare both | E |
| H3 | Channel count | ≥ 12 (GRABMyo-comparable), target 16 | audit used 12; more channels make shift-robust features possible | M + E |
| H4 | Sampling rate | **≥ 1 kHz per channel, target 2 kHz**, simultaneous sampling across channels | sEMG energy lies within ~20–450 Hz; GRABMyo 2048 Hz; the Kaifosh et al. wristband samples at 2 kHz | S |
| H5 | Resolution / noise | ≥ 16-bit effective after gain; input-referred noise ≤ ~2 µVrms in 20–450 Hz | small wrist sEMG amplitudes (tens of µV at rest-level contractions); ADS1299-class AFE: 1 µVpp (0.01–70 Hz) per datasheet | S (verify) + E |
| H6 | Input range / DC tolerance | tolerate electrode offsets of hundreds of mV without saturation (DC-coupled ΣΔ with programmable gain, or AC coupling with fast recovery) | dry electrodes: large, drifting half-cell and motion potentials | E |
| H7 | Input impedance / CMRR | input impedance ≫ dry-electrode impedance (≥ 1 GΩ class); CMRR ≥ 100 dB at 50/60 Hz | dry-contact impedance can be tens to hundreds of kΩ (course-project measurement ~185 kΩ dry vs ~3 kΩ wet); ADS1299: −110 dB typ. | S (verify) |
| H8 | Analog band | hardware anti-alias appropriate to the sample rate; software 20–450 Hz causal band-pass (implemented: `gesture_os/rt/pipeline.py`) | causal processing for real time | M |
| H9 | Electrodes | condition 1: single-use pre-gelled Ag/AgCl (reference quality, GRABMyo-comparable); condition 2: dry gold-plated or medical stainless steel on an elastic band | separates electrode effects from algorithm effects | M (audit finding 5) |

## 2. IMU
| id | requirement | value | rationale |
|---|---|---|---|
| H10 | Sensor | 6-axis (accelerometer + gyroscope), magnetometer optional | forearm orientation and motion context; motion-artefact and posture covariates; background-activity detection (walking, carrying) |
| H11 | Rate | ≥ 200 Hz (target 400 Hz), ±8 g, ±1000 °/s | gestures and artefacts are fast; ICM-42688-P class: accelerometer ODR up to 6.4 kHz (TDK) |
| H12 | Clocking | **sampled on the same device clock as the EMG** (same MCU timer), or hardware-synchronised by a recorded trigger line if on a separate device | sEMG–IMU fusion and artefact rejection need ≤ 1 ms alignment |
| H13 | Placement | rigidly on the band, axes documented in the band frame | consistent orientation features across sessions |

## 3. Transport, timing, host
| id | requirement | value | rationale |
|---|---|---|---|
| H14 | Throughput | 16 ch × 2 kSPS × 24 bit = 768 kbit/s (512 kbit/s at 16-bit), + IMU ≈ 40 kbit/s | BLE 2M PHY on nRF52840 measured at ~1.26–1.37 Mbit/s application throughput under good settings (Nordic) — margin exists but is not large; WiFi or isolated USB for bench |
| H15 | Sequence numbers + device timestamps | every block carries a sequence number and the device time of its first sample | gap detection, never silent interpolation (`RingBuffer.gaps`, recorder `.t.i64`) |
| H16 | Host clock mapping | device→host offset and drift estimated over ≥ 5 min of block pairs (lower envelope) | drift is not identifiable over seconds (test: 40 ppm needs minutes); `gesture_os/rt/streams.py:ClockSync` |
| H17 | Reference observation sync | visible + recorded sync event (LED flash or tap) at session start and end for the video reference | aligns R1 video labels to the EMG clock |
| H18 | End-to-end latency budget | acquisition + transport ≤ 50 ms, window/decision ≤ 150 ms, post-recognition dispatch ≤ 10 ms (software measured < 1 ms on this container) | approved A4/A5 ≤ 200 ms p95 and A6 ≤ 100 ms after detected clutch release |

## 4. Safety, power, mechanics (details: `safety-power.md`)
| id | requirement |
|---|---|
| H19 | Battery-powered acquisition electronics; **no galvanic path from mains to the participant** while worn (laptop on battery or data over radio / isolated USB) |
| H20 | Patient leakage current measured before first body contact for any non-certified device (Designs B/C); IEC 60601-1 Type BF limits as reported by secondary sources: 100 µA normal / 500 µA single fault (DC 10 µA) — **verify against the standard**; design target far below |
| H21 | Bias/DRL and lead-off excitation currents limited; no stimulation or current-injection features enabled |
| H22 | Skin-contact surface temperature ≤ 41 °C (conservative design limit; the standard's applied-part table must be verified) |
| H23 | Protected Li-ion cell, no charging while worn, fused supply |
| H24 | Biocompatible contact materials (Ag/AgCl gel single-use; gold-plated or medical stainless steel); cleaning between participants |
| H25 | Repositioning: the band carries an alignment mark referenced to an anatomical landmark (ulnar styloid / dorsal midline); the rotation and longitudinal offset are photographed and logged per donning |

## 5. Software readiness (implemented in M9)
- `gesture_os/rt/`: streams, clock sync, sources (replay/synthetic, device adapter interface), the `emg-session@2` recorder (M10; was `@1`), the causal pipeline, the interaction manager and the action dispatcher (disabled by default).
- `tools/m9_live_view.py`: live viewer.
- `tools/m9_rt_replay.py`: end-to-end replay.
- `gesture_os/sensing/gates.py`: acceptance-gate evaluator.
