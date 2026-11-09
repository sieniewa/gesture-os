# Dataset registry (human-readable view)

The machine-readable registry is `spec/datasets.json`. Policy (M4, approved):
- Prefer CC0, MIT and CC BY 4.0.
- Non-commercial datasets only for isolated academic research. Never use them to train, fit or distribute a future
  commercial model without permission and a documented provenance review.
- Research-only licences must not propagate silently into product-ready assets: every output lists the datasets it
  depends on.
- Raw dataset files are never committed. Only small, attributed, unmodified subsets go into `python/tests/data/` when the
  licence allows redistribution.

| dataset | licence | evidence | status | dependent outputs |
|---|---|---|---|---|
| RGB-HJK (doi:10.3390/data11060142; data doi:10.34740/kaggle/dsv/16123762) | CC BY 4.0 | R1 (MediaPipe estimates) | integrated (`rgbhjk-adapter@1`) | `web/samples/rgbhjk_summary.json`, `web/samples/rgbhjk_handlab.json`, `docs/reports/m4-rgbhjk.md`, `docs/examples/reference_session_rgbhjk_S01_R1.json` |
| BHaM (doi:10.34740/kaggle/ds/7895310) | CC BY 4.0 | R1 (R2 candidate) | 28-participant thumb study; recorded side adjudicated (M7, `bham-handside@1`; Filtered left arms are source-mirrored) | `docs/bham-audit.md`, `docs/reports/m7-bham-handside.md` |
| FreiHAND, InterHand2.6M, MANO, ARCTIC, GRAB | non-commercial / research-only | — | not used | — |
| ContactPose, DexYCB | MIT (data) / unverified | — | not used | — |

Attribution text, archive checksums, download dates and lineage: `spec/datasets.json`. Per-workbook SHA-256 of the
imported RGB-HJK files: `web/samples/rgbhjk_summary.json` → `file_sha256`.
