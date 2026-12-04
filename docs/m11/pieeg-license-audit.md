# M11 PiEEG software-licence audit and dependency provenance

**Engineering audit, not legal advice.** A qualified lawyer must review this before any distribution, product decision or
commercial use. Registry: `research/m11/software_licenses.json` (enforced by `python/tests/test_m11_licenses.py`).
Accessed 2026-12-04.

## Findings

| component | version | licence | evidence | role for us |
|---|---|---|---|---|
| **pieeg-core** | 0.5.1 (commit 0ff3003; PyPI wheel sha256 `df29eea1…68236`) | **AGPL-3.0-or-later**, with a commercial licence offered separately | `LICENSE`, `Cargo.toml`, `pyproject.toml`, wheel METADATA, `COMMERCIAL_LICENSE.md` | the native 2 kHz acquisition path of B1 |
| pieeg-server | 0.52.1 (commit b7db5e2) | MIT | `LICENSE`, classifier | reference only (its stock recorder is not used, `compatibility.md`) |
| PiEEG-16 SDK repo | commit c4f0498 | **no licence in the tree** | `license.txt` (MIT + hardware liability text) deleted in commit af6bc48, 2026-06-27 | reference only, never copied |
| pieeg-core Rust dependencies (29 crates) | from the wheel's CycloneDX SBOM | MIT / Apache-2.0 / Unicode-3.0 / Apache-2.0 WITH LLVM-exception | `pieeg_core-0.5.1.dist-info/sboms/pieeg-core.cyclonedx.json` | permissive; notices needed when binaries are conveyed |
| pieeg-server Python dependencies | websockets, scipy, rich, spidev, pylsl | BSD-3 / BSD-3 / MIT / MIT / MIT | PyPI metadata | not used by us |
| PiEEG-16 SDK dependency `gpiod` 1.5.4 | – | LGPL-2.1-or-later | PyPI | not used by us |

`COMMERCIAL_LICENSE.md`:
- "If you distribute, modify, or provide network access to software that includes PiEEG-core, you must comply with the AGPL."
- A commercial licence is needed "to use PiEEG-core in a closed-source product, an internal proprietary system, or a
  commercial SaaS offering without AGPL obligations".
- "Until a separate commercial agreement is signed, your use of PiEEG-core is governed solely by the AGPL-3.0-or-later
  license."

## AGPL obligations by use mode (pieeg-core)

| use mode | obligations (summary of AGPL-3.0 text) | our position |
|---|---|---|
| **separate process**: the capture program imports pieeg-core; Gesture OS only reads the files it writes | Running an unmodified copy privately is unrestricted (s2). Treat the capture program as a work based on pieeg-core (conservative reading for an in-process import). If it is conveyed, convey it under AGPL with Corresponding Source. A separate program that exchanges data files at arm's length is not thereby covered. | **Adopted for research.** `bench/pieeg_capture` is the only code that imports pieeg-core; output is `pieeg-native-capture@1` files |
| **modification** (e.g. enabling lead-off, other gains, kernel edge timestamps) | Allowed. Private use: no obligation. Conveying a modified version: s5 (change notices, whole work under AGPL) and s6 (source). Users interacting with it over a network: s13 (offer source). | Only if needed for bench tests; kept private; recorded in the device configuration |
| **redistribution** (Pi image, kit for collaborators, sharing the repository with the capture tool and a wheel) | Licence text, notices, Corresponding Source, no added restrictions (s4–s6, s10), patent terms (s11) | Not planned; needs owner decision + legal review |
| **incorporation into Gesture OS** (import/link in `gesture_os`, the browser app or a product binary) | The combination becomes a work based on pieeg-core: conveying it, or offering a modified combination over a network, requires the whole combination under AGPL. Incompatible with a proprietary product without a commercial licence. | **Prohibited by project policy** (test-enforced) |

The registry records "internal proprietary system" wording from the vendor's commercial-licence note. Whether purely internal
research use of an unmodified copy needs a commercial licence is a question for the lawyer and the vendor. The AGPL text
itself imposes no obligation on private, unmodified, unconveyed use.

## Project policy (enforced)

1. `python/gesture_os` and `web/src` never import or vendor `pieeg_core` (test scans the source).
2. AGPL code runs only in the separate capture process. The interface is files on disk.
3. Nothing AGPL is conveyed without an owner decision and legal review.
4. Code without a licence (the PiEEG-16 SDK) is read, never copied.
5. Every acquisition-path dependency is registered with version, source, licence and hash before use.

The capture tool's own licence is an **owner decision** (UNDECIDED). It is written so that it can be distributed under
AGPL-3.0-or-later if it is ever conveyed with pieeg-core.

## Options before any product decision

1. Commercial licence for pieeg-core (ask PiEEG for terms).
2. An independent ADS1299 driver written from the TI datasheet (clean room: no copying of AGPL or unlicensed code).
3. Different acquisition hardware with a permissive SDK.

Also ask PiEEG to clarify the licence of the PiEEG-16 SDK repository (licence file removed).
