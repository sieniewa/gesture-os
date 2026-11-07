# M2 summary: why does the thumb model produce an unnatural pinch?

Sources (all generated, reproducible):
- `docs/reports/m2-thumb-opposition.md`: main study, run 2, rubric revision 2 (`python/tools/thumb_study.py`, 21 min, 4 cores).
- `docs/reports/m2-thumb-opposition-run1-rubric1.md`: run 1, kept for the record.
- `docs/reports/m2-thumb-length-diagnostic.md`: thumb-length and thumb-extension diagnostics (`python/tools/thumb_length_diagnostic.py`).

> Kinematic study of illustrative models: legacy uncalibrated geometry, legacy visualization bounds, illustrative pad and
> capsule radii, a provisional rubric and a heuristic optimizer. Nothing here is anatomical validation.

## Method in one paragraph
For each variant and target finger, the solver searched thumb joints plus the target finger's MCP flex/abd, PIP and DIP within
visualization bounds (non-target fingers neutral, wrist off). It minimised squared, normalised violations of eight provisional
checks: pad contact (pad surfaces touching, not tip points coinciding), pads opposed, pads facing, no hook (DIP − PIP ≤ 10°,
total flexion ≤ 170°), no capsule self-intersection > 1 mm, ≥ 5 % margin from every bound, target-finger abduction ≤ 15°, and
thumb IP/tip palmar of the palm plane. Best of 3 seeds × 4 restarts; B and D parameters chosen by grid sweep.

## Findings
1. **The M1 Pinch preset is not a natural pinch, now measured:** tips coincide, but the pads are 146° from facing each other
   and the index is hooked.
2. **No variant (A–E) passes all checks for any finger** (0/20 in both runs). The verdict is robust to the rubric revision.
3. **The M1 axes (A) misorient the thumb pad:** pad opposition 59–116°. Adding MCP abduction alone (C) does not fix it (61–92°).
   Coupled CMC pronation alone (D, k_flex = 1.0) improves it to about 48° but not enough.
4. **Revised axis geometry is the main lever for pad orientation:** best B = metacarpal elevated 40° palmar, 60° fixed pronation
   offset, MCP/IP hinge tilted 60° toward palmar. B reaches 30–74°; combined with C + D (exploratory E) it reaches 15–31°, and
   pads face for middle and ring (13°).
5. **Residual failures are reach and range limits, not orientation:**
   - every one of the 20 solutions pins a joint within 5 % of a visualization bound;
   - in 13/20 the limiting joint is thumb **MCP or IP flexion at its 0° lower bound**: the optimizer wants thumb
     hyperextension, which the legacy bounds forbid;
   - target fingers need more than 15° abduction toward the thumb (18/20 in run 2) and, for B/D/E, 170°+ total flexion (no_hook).
6. **A longer thumb alone does not help** (diagnostic, ×1.15 and ×1.30): A gets worse (pad opposition about 100°) and E does not
   pass. This supports ChatGPT's caution that segment length is not the primary cause.
7. **Allowing thumb hyperextension helps partly** (diagnostic, IP −20°, MCP −10°, illustrative): E reaches pad opposition 6–35°
   with facing 10–18° for middle/ring/little. Solutions immediately use the hyperextension (IP −15 to −20°, often at the new bound),
   but no_hook (deep target-finger curl) persists.

## Interpretation (Claude's reading of the evidence, for review)
The unnatural pinch has **several compounding causes, not one**:
(a) the M1 thumb axis geometry (in-plane MCP/IP hinges, no pronation) points the thumb pad the wrong way. That is the dominant
cause, and it is fixable with axis orientation plus coupled pronation;
(b) the legacy visualization bounds forbid thumb MCP/IP hyperextension, which pulp pinch appears to need in this model;
(c) after (a) and (b), the remaining deep target-finger curl suggests the thumb CMC base position (legacy (33, 35, 3) mm, far
proximal) and/or the neutral-finger assumption limits reach. That was not tested in M2.
Rubric thresholds themselves (e.g. 170° total flexion, 15° abduction) are provisional; several E solutions miss by only 1–2°.

## Not done in M2 (would need decisions)
- CMC base-position sensitivity; relaxed (non-neutral) non-target fingers; literature-based thumb ROM incl. hyperextension.
- Stability under continuous movement beyond the first-order contact-sensitivity number (about 0.6–0.9 mm per degree for all variants).
- Validation against any measured data. None exists in the project yet.
