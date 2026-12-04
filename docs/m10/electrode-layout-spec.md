# M10 monopolar reference and electrode-layout specification

**Principle (approved in M10):** record independent monopolar electrode signals against one common reference, plus a
separate bias/DRL electrode. Bipolar, CAR and other spatial montages are derived **in software**. Raw monopolar channels
and the reference metadata are always preserved. The reverse (monopolar from bipolar) is impossible.

Machine-readable layouts: `spec/emg_layouts/*.json` (schema `gesture-os/emg-layout@1`). Code: `gesture_os/rt/layout.py`.
Recording: `gesture_os/rt/recorder.py` (`emg-session@2`) validates the per-session placement record against the layout.

## 1. Layouts

| id | status | electrodes | rings | angular spacing | ring centre-to-centre | basis |
|---|---|---:|---|---|---:|---|
| `grabmyo-wrist12-v1` | **PRIMARY first montage** | 12 (W1–W12) | 2 × 6 | 60° (equal) | 20 mm | GRABMyo wrist layout (Pradhan et al. 2022, PMC9712490): 12 monopolar electrodes, two rings of six equally spaced, 2 cm ring centre-to-centre, bipolar pairs from corresponding electrodes |
| `two-ring16-exp-v1` | **EXPERIMENTAL extension** | 16 (E1–E16) | 2 × 8 | 45° (equal) | 20 mm | M9 H1; *not* a faithful GRABMyo replication; compared with the 12-channel layout, never pooled with GRABMyo |

What GRABMyo documents and what it leaves open:

| item | GRABMyo (paper text) | Gesture OS rule |
|---|---|---|
| electrode 1 of each ring | on the centre-line of the elbow crease (volar midline projection) | volar midline |
| index direction around the ring | not stated | **indices increase from the volar midline toward the ulnar border** (handedness-independent, like our joint angles) |
| ring axial position | wrist circumference measured 2 cm proximal to the ulnar styloid; ring positions not stated in text | measure and record both ring-centre distances from the ulnar styloid every session |
| reference / ground site | not stated in the text | **UNDECIDED**: electrically quiet bony site clear of the rings (candidates olecranon, lateral epicondyle; ulnar styloid only if clear of ring 2). Chosen in E1a on phantoms + reviewer; always recorded |
| bias / DRL | – | **UNDECIDED** separate site from the reference; current limiting reviewed (S4.1) |
| electrodes, skin | pre-gelled Ag/AgCl Ambu AM-N00S/E; shaved, alcohol, abraded | gel condition = GRABMyo-comparable; dry condition is a separate condition, **never assumed equivalent** |
| repositioning | no skin marks between sessions (deliberate variability) | same for re-donning tests; placement measured, not marked |
| amplifier conditions | EMGUSB2+, gain 500, 2048 Hz, hardware band-pass 10–500 Hz (conversion-script header) | record full band where possible; filtering in software |

## 2. Software derivations (`layout.derivation`, `LayoutMontage`)

| derivation | definition | channels (12 / 16) | notes |
|---|---|---:|---|
| monopolar | electrode − REF (as recorded) | 12 / 16 | the stored data |
| car_ring | electrode − mean(its ring) | 12 / 16 | equals the M9 `Montage("car")` |
| car_all | electrode − mean(all) | 12 / 16 | equals `common_average` |
| bipolar_longitudinal | ring_1[i] − ring_2[i] (W1−W7 … W6−W12) | 6 / 8 | GRABMyo bipolar pairs; 20 mm inter-electrode distance |
| bipolar_transverse | ring[i] − ring[i+1 mod n] | 12 / 16 | arc spacing = circumference / n (≈ 25–30 mm at 150–180 mm for 6; ≈ 19–23 mm for 8) |

All non-monopolar derivations have zero common-mode gain (tested). Equivalence with the M9 reference implementations is tested.

## 3. Per-session placement record (stored as `session.json → montage`)

Required: `layout_id`, `recorded_as` (= `monopolar`), `arm`, `electrode_type` (`gel_…` | `dry_…`), `skin_prep`,
`circumference_mm`, `ring_axial_from_ulnar_styloid_mm` (two measured values; spacing must be within ±5 mm of 20 mm),
`electrode1_landmark`, `index_direction`, `reference {site, electrode_type}`, `bias {site, electrode_type}` (different sites),
`donning_index`. Optional: `channel_order` (must equal the layout order), `impedance_kohm` (one value or null per electrode,
from lead-off/impedance checks), operator, notes, photos stored outside the repository.

## 4. What E1a must measure for this layout (not assumed)

- noise floor per electrode type (shorted inputs, then phantom) and with the band worn on a phantom limb;
- electrode–skin impedance/contact quality (lead-off currents per S4.3);
- placement repeatability: ring positions, rotation of electrode 1 relative to the volar midline across donnings;
- cross-session drift of amplitude/spectra on identical tasks (after safety approval, developer only).
