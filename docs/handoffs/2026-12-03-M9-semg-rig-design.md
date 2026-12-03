# Engineering handoff — M9: sEMG + IMU research-rig design and procurement readiness (2026-12-03)

Branch `m9-semg-rig-design` (stacked on `m8-sensing-feasibility`; M7/M8 PRs untouched). **Nothing purchased.** GOS-Hand-1
unchanged (0.5.0). sEMG is not declared the winner for 20-DOF tracking; the acoustic band remains the fallback and a ring
remains conditional. Index of deliverables: `docs/m9/README.md`.

**Implemented**
1. **Benchmark audit** (`tools/m9_grabmyo_audit.py`, `docs/reports/m9-grabmyo-audit.md`). M8 is reproduced exactly (|Δ| = 0)
   and preserved unchanged. Audited dataset facts:
   - monopolar recording;
   - wrist = two rings × 6 pre-gelled electrodes, 2 cm apart;
   - shaved/abraded skin, experimenter placement;
   - days 1/8/29; 7 runs per day.

   Evaluated:
   - montages (monopolar, ring-CAR, 6 longitudinal bipolar, causal bipolar);
   - leakage guard (no shared trials; transductive M8 steps removed in the causal variant);
   - day 8 vs day 29;
   - every choice of calibration trial and a calibration-budget curve;
   - confusion matrices, rest class, per-participant tables with bootstrap CIs.
2. **Acceptance gates** (`research/m9/acceptance_gates.json`, `gesture_os/sensing/gates.py`, `docs/m9/acceptance-gates.md`):
   - approved A1–A6 and provisional P1–P3/W1, machine-readable;
   - exact intervals (Clopper–Pearson, Poisson, order-statistic p95), per participant + pooled;
   - "demonstrated" only from interval bounds.
3. **Data provenance** (`spec/data_manifests/{product,research,checkpoints}.json`, `gesture_os/data_provenance.py`):
   - product = GRABMyo, Hyser, Gesture OS E1 recordings;
   - research-only = emg2pose, Kaifosh release, emg2qwerty, putEMG, Ninapro (not permitted yet);
   - the checker blocks non-commercial data and research-trained checkpoints from the product track.
4. **Real-time core** (`gesture_os/rt/`):
   - streams, `ClockSync` (offset/drift/transport delay);
   - replay/synthetic sources and the `DeviceAdapter` interface;
   - `emg-session@1` recorder (refuses repo paths, requires consent and environment metadata);
   - causal pipeline (equals offline filtering; block-size-independent windows);
   - InteractionManager (deliberate activation, confirmation, refractory, clutch, safe stop in the same update, timeout);
   - ActionDispatcher (**disabled by default**, allow-listed non-destructive commands only).

   Tools: `m9_live_view.py` (E1a viewer, headless snapshot mode) and `m9_rt_replay.py` (GRABMyo end-to-end replay).
5. **Hardware package** (`docs/m9/`):
   - requirements;
   - three designs (A research-grade off-the-shelf, B open ADS1299 battery-only, C custom) with a coverage table;
   - safety & power architecture;
   - sync spec;
   - E1a/b/c protocols;
   - real-time architecture;
   - risks/decision;
   - proposed BOM with sourced price indications (`research/m9/bom.json` → `docs/m9/bom.md`).

**Also fixed:** the recurring fixture-freshness flake from M8 (`normal_opposition_error_rad` acos noise ≤ 2.1e-8 rad between
CI runners). `tools/fixture_compare.py` now applies a 1e-7 tolerance to the two acos-derived angle fields only, the same
tolerance as the browser parity test. Fixture values are unchanged; all other floats keep 1e-9.

**Verified**
- New tests: `test_m9_gates_provenance.py` (6), `test_m9_realtime.py` (11), `test_m9_bom.py` (3).
- Full suites: Python 435 passed, browser 276 passed, fixtures and legacy fixtures fresh, typecheck and build OK.
- GitHub Actions: runs #70 (push) and #71 (pull_request) both succeeded.
- A fresh clone of the branch gives the same counts (435 / 276, fixtures fresh).

**Key findings**
- **Montage:** with the classical pipeline, 6 bipolar pairs (closest to a bipolar band) drop to ≈ 53–56 % across days,
  against ≈ 71–75 % for 12 monopolar/ring-CAR channels. Within-session: 89–91 % vs 94 %.
- **Calibration:** one trial per gesture recovers monopolar to ≈ 88 % but bipolar only to ≈ 72–78 %. Three trials (≈ 2 min)
  reach ≈ 90 %. P2 (≥ 90 %) and P3 (≤ 60 s) are at risk; W1 would trigger for bipolar.
- **Negative transfer:** for bipolar, adding day-1 data to recalibration is worse than test-day data alone (≈ 83 % vs ≈ 90 %
  with 3 trials). Recalibration must replace or weight stale data.
- **Rest class:** rest windows are called a gesture 3–17 % of the time. Seated rest says nothing about background activity.
- **Statistics:**
  - A1 needs ≥ 368 zero-miss attempts to demonstrate ≥ 99 % (two-sided 95 %);
  - A2 needs ≥ 29.5 event-free monitored hours to demonstrate ≤ 1 per 8 h. 8 h without failure proves nothing.
- **Replay** (software only):
  - < 0.25 ms compute per 10 ms block;
  - dispatch-side A4/A5/A6 latencies sub-millisecond;
  - a naive interaction layer yields ≈ 380–780 wrong-label commands per replayed hour. Interaction design is a first-class E1b workstream.
- **Requirements derived:**
  - 16 monopolar electrodes in two rings (20 mm) + REF + BIAS;
  - ≥ 1 kHz (target 2 kHz), ≥ 16-bit effective;
  - IMU ≥ 200 Hz on the same clock;
  - battery-only body-side electronics, isolated data path, leakage test before wear.
- **Cost bands** (known items; not quotes):
  - A ≈ 14–41 k USD, mostly estimates;
  - B ≈ 2.5–6.4 k USD, plus an **unverified high-rate streaming link**: the standard 16-ch link is 125 Hz;
  - C ≈ 0.9–6.2 k USD parts/fab, plus engineering time and safety testing.

**Recommendation:**
- Design B for E1a/E1b, conditional on a purchasable ≥ 1 kHz 16-ch streaming path;
- borrow or rent A for one calibration session;
- C as a post-E1a design package, with no build before review and E1a data.

**Limitations**
- Many component specs and all standard limits are from secondary sources or excerpts and are marked *verify*.
- Prices are indications, not quotes.
- The GRABMyo results are offline, wet-electrode and seated, so they are not dry-band evidence.
- The replay stream is spliced and has no background activity.

**Decision needed before procurement** (`docs/m9/risks-decision.md`)
1. Approve Design B with a budget ceiling, conditional on the streaming link.
2. Name the electrical-safety reviewer and approve the safety rules.
3. Choose the Design A policy (borrow/rent recommended).
4. Approve Design C as a design-only package after E1a.
5. Confirm the A5 statistic (p95 assumed) and per-participant + pooled A2 evaluation.
6. Approve the consent/privacy/ethics path for E1c.

**Questions for ChatGPT**
1. Given the audit (bipolar fragility, negative transfer), approve "record monopolar two-ring, derive montages in software" as the
   E1 acquisition principle?
2. Should P3 (≤ 60 s) stay fixed while E1b tests adaptive recalibration, or should a longer first-day calibration be allowed?
3. Approve the A5 interpretation (p95) and the A2 evidence rule (≥ 29.5 event-free monitored hours, per participant + pooled)?
4. Approve Design B and the budget ceiling, the reviewer, and the A/C policies above?

**Next milestone (proposed M10):**
- verify the B streaming link and quotes;
- run the safety review;
- E1a developer bench validation.
