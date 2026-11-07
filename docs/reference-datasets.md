# Reference-dataset feasibility and licence comparison (M3b)

**Status:** desk research only. **Nothing has been downloaded.** Information below was verified on 2026-11-07 from the
sources listed per row. Several official pages (FreiHAND project site, MANO site, arXiv, InterHand2.6M project page) were
**not reachable from this cloud session's network policy**; facts that depend on them are marked *unverified* and must be
checked (licence text in particular) before any use. No dataset has been used for anything in this repository.

## 1. Summary table
| Dataset | Source checked | Annotation modalities | Landmarks / joints | Pad orientation or contact observable? | Reference accuracy (as stated) | Hand geometry | Licence (as stated) | Commercial use |
|---|---|---|---|---|---|---|---|---|
| **FreiHAND** | [GitHub lmb-freiburg/freihand](https://github.com/lmb-freiburg/freihand) | RGB images with keypoint and vertex coordinates from MANO fits (green-screen capture) | keypoints + MANO mesh (count not stated on page; *unverified*) | Pad orientation only via the fitted MANO mesh (a model output, not a measurement); **no contact annotation** | Only the MANO-version conversion error is given (mean 0.6 mm, max 6 mm); accuracy of the original fits not stated on the page | MANO shape params per sample | "research purposes only"; "Any commercial use is prohibited" | **No** |
| **InterHand2.6M** | [GitHub facebookresearch/InterHand2.6M](https://github.com/facebookresearch/InterHand2.6M) | Multi-camera video; 3D joint coordinates (30 fps); MANO fits via NeuralAnnot | joint count not stated on page (*unverified*) | Mesh-based only; **no contact annotation**; two-hand interaction | MANO fitting error "about 5 mm" | MANO shape | CC-BY-NC 4.0 | **No** |
| **Re:InterHand** | mentioned on the InterHand2.6M README ("more stable 3D GT"); its release page could not be retrieved | — | *unverified* | *unverified* | *unverified* | *unverified* | *unverified* | *unverified* |
| **MANO** (hand model used by most datasets) | web search of the official licence page ([MANO licence](https://mano.is.tue.mpg.de/license.html)) | parametric hand mesh model (not a dataset) | 16 joints + mesh (well known; not re-verified here) | provides surfaces, so pad orientation is *defined by the model*, not observed | — | shape space | non-commercial scientific research/education; bars training for commercial, military or surveillance purposes; commercial licence via ps-license@tue.mpg.de | **No** (separate licence) |
| **ARCTIC** | [GitHub zc-alexfan/arctic](https://github.com/zc-alexfan/arctic) | 54-camera Vicon motion capture; SMPL-X body, MANO hands, articulated objects; ~2.1 M images, 8 allocentric + 1 egocentric views | MANO | contact **not mentioned** on the page; bimanual object manipulation (thumb–finger self-contact not stated) | not stated on the page | MANO shape | "not available for commercial use" | **No** |
| **GRAB** | [GitHub otaheri/GRAB](https://github.com/otaheri/GRAB) | motion capture; SMPL-X with MANO hands; 10 participants | MANO | **object–body contact labels** per object vertex (computed from proximity + criteria); **no hand self-contact** | not stated on the page | SMPL-X/MANO shape | non-commercial scientific research licence; commercial via ps-licensing@tue.mpg.de | **No** |
| **ContactPose** | [GitHub facebookresearch/ContactPose](https://github.com/facebookresearch/ContactPose) | hand–object contact + hand/object pose, 2.9 M RGB-D grasp images, ≥ 35 participants; MANO fitting utilities | MANO | **hand–object contact maps** (measurement method not stated on the page; *unverified*); finger-to-finger contact not stated | not stated on the page | MANO | code MIT; "All other data: MIT"; 3D object models individually licensed | **Possibly** (MIT data), check each object-model licence |
| **DexYCB** | [GitHub NVlabs/dex-ycb-toolkit](https://github.com/NVlabs/dex-ycb-toolkit) | multi-camera RGB-D (RealSense) grasping; 21 hand joints 3D (camera frame, mm) + MANO PCA pose + shape; hand side per sample; 10 subjects, 1,000 sequences | **21 joints** + MANO | no contact annotation; pad orientation only via MANO | not stated on the page | MANO shape (10 params) | toolkit GPL-3.0; **dataset licence not stated on the page** (*unverified*) | *unverified* |

## 2. What these datasets can and cannot do for Gesture OS
- **None of the checked datasets provides measured thumb–finger (self-)contact.** Contact annotations that exist are hand–object
  (GRAB: computed from proximity; ContactPose: method to verify). Do not treat 3D landmarks as contact evidence.
- **Thumb pad orientation and CMC axial rotation** are available only through fitted MANO meshes, i.e. through *another model's
  assumptions*. Using them to validate our thumb model would be circular for exactly the parameters that matter (β, γ, coupling;
  see `docs/reports/m3b-identifiability.md`).
- Multi-camera / mocap-based datasets (InterHand2.6M, ARCTIC, GRAB, DexYCB) can support **R1** use (qualitative plausibility,
  agreement with external estimators) and possibly **R2-like geometry checks**, within their stated fitting error (e.g. ~5 mm for
  InterHand2.6M). That is comparable to the effects we need to resolve.
- **Licensing:** FreiHAND, InterHand2.6M, ARCTIC, GRAB and MANO are non-commercial. They may inform internal research only
  after the owner accepts the terms, and must not enter commercial products, models or datasets. ContactPose data is stated MIT
  but its object models carry their own licences; DexYCB's dataset licence must be read on its project site.

## 3. Recommendation
1. Do not download anything until the owner decides on licensing posture (research-only vs commercial path).
2. For **pilot R1 checks**, the most informative candidates are DexYCB (21 joints in metric camera coordinates, hand side,
   multi-camera) and InterHand2.6M (dense poses, stated ~5 mm fit error), subject to licence approval.
3. For **R2 validation of thumb opposition and contact**, public data appears insufficient: plan our own calibrated capture
   (`docs/pilot-protocol.md`).
4. Before use, re-verify every *unverified* cell from the official pages (needs those hosts allowed in the session network).
