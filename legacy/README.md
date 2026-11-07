# Legacy reference code

`legacy/v0.2/` will hold the original **Gesture OS Hand Lab v0.2** source, unmodified, as a read-only regression
reference (owner confirmed it was recovered; ZIP pending upload). It is **not** imported by the maintained code.

Planned use (M2/M1b):
1. Unpack the ZIP verbatim into `legacy/v0.2/` and record its SHA-256 below.
2. Add `python/tests/test_legacy_parity.py`: run legacy `forward_kinematics()` and compare with the current model through
   the documented conversion (origin shift 0.060 m, +Z dorsal → +Z palmar, thumb CMC axis relabelling, natural splay).
3. Keep the legacy desktop viewer here as archived code; it is no longer maintained.

## Resolved (M2b): legacy abduction sign
The owner confirmed from the v0.2 source that positive MCP abduction moves every long finger ulnar-ward. Model 0.5.0 stores
this legacy signed rotation canonically; see `gesture_os/conventions.py`. Original note kept below.

## Original question
Per the clarification, legacy finger FK is `R = Rz(natural_splay + MCP_abduction) @ Rx(-MCP_flexion)` in a +Z-dorsal frame.
If that is applied with the same sign for every finger, legacy **positive MCP abduction moves every finger ulnar-ward**
(toward −X). The current model defines positive abduction as *away from the middle finger* (index radial, ring/little
ulnar). If confirmed, legacy datasets need a per-finger abduction sign conversion; the approved q-numbering is unaffected.

| File | SHA-256 |
|---|---|
| (pending) | |
